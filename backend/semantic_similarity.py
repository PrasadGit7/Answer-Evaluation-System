"""
Semantic Similarity Module for the AI Answer Evaluation System.

Uses a sentence-transformer model (all-MiniLM-L6-v2) for true conceptual
understanding.  The model converts sentences into dense embeddings that
capture **meaning**, so two sentences that say the same thing in completely
different words still get a high similarity score.

Scoring pipeline (for each question):
1. **Document-level embedding similarity** (overall meaning match)
2. **Sentence-level concept coverage** (how many model-answer concepts
   are present — even if worded differently — in the student answer)
3. **Word-overlap fallback** (lightweight lexical check for very short
   answers where embeddings can be noisy)

Combined formula:
    final = 0.55 × max(component scores) + 0.45 × avg(component scores)

This ensures:
- Students who paraphrase correctly are NOT penalized.
- True off-topic answers score very low (embeddings diverge).
- OCR artefacts / spelling errors have minimal impact because embedding
  models are robust to minor noise.

Libraries: sentence-transformers, scikit-learn, numpy
"""

from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity as sklearn_cosine
import numpy as np
import re

# ── Singleton model loader ──────────────────────────────────
# The transformer is ~80 MB in memory; we load it exactly once.
_model_instance = None


def _get_model():
    global _model_instance
    if _model_instance is None:
        # paraphrase-MiniLM-L6-v2 is specifically trained for paraphrase detection
        # — gives higher similarity for same-meaning-different-words text
        _model_instance = SentenceTransformer('paraphrase-MiniLM-L6-v2')
    return _model_instance


class SemanticSimilarity:
    """
    Computes semantic similarity using sentence-transformer embeddings.
    Emphasises conceptual understanding over keyword matching.
    """

    def __init__(self):
        self.model = _get_model()
        self.tfidf_vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 3),
            min_df=1,
            max_df=1.0,
            sublinear_tf=True,
            strip_accents='unicode',
            analyzer='word'
        )

    # ────────────────────────────────────────────────────────
    # PUBLIC API
    # ────────────────────────────────────────────────────────

    def compute_similarity(self, model_answer, student_answer):
        """
        Compute conceptual similarity between model and student answers.

        Returns dict with similarity_score (0-1), percentage, interpretation,
        and per-component breakdown (embedding / concept / word scores).
        """
        empty = self._check_empty(model_answer, student_answer)
        if empty:
            return empty

        try:
            # Component 1 — Embedding cosine similarity (deep meaning)
            emb_sim = self._embedding_similarity(model_answer, student_answer)

            # Component 2 — Sentence-level concept coverage via embeddings
            concept_sim = self._concept_coverage(model_answer, student_answer)

            # Component 3 — Lightweight word overlap (handles very short text)
            word_sim = self._word_overlap(model_answer, student_answer)

            # Hybrid: max-avg blend (strong signal pulls score up)
            max_score = max(emb_sim, concept_sim, word_sim)
            avg_score = (emb_sim + concept_sim + word_sim) / 3.0
            similarity = 0.55 * max_score + 0.45 * avg_score
            similarity = max(0.0, min(1.0, float(similarity)))

            return {
                'similarity_score': round(similarity, 4),
                'percentage': round(similarity * 100, 2),
                'interpretation': self._interpret_score(similarity),
                'embedding_score': round(emb_sim, 4),
                'concept_score': round(concept_sim, 4),
                'word_score': round(word_sim, 4),
                # Keep legacy keys for backward-compat with dashboard
                'bow_score': round(emb_sim, 4),
            }

        except Exception as e:
            return {
                'similarity_score': 0.0,
                'percentage': 0.0,
                'interpretation': f'Error computing similarity: {str(e)}'
            }

    def compute_batch_similarity(self, model_answer, student_answers):
        """Compute similarity for a list of student answers (batch)."""
        if not model_answer or not student_answers:
            return []
        return [self.compute_similarity(model_answer, sa) for sa in student_answers]

    def get_important_terms(self, model_answer, student_answer, top_n=10):
        """TF-IDF based term importance (for the dashboard display)."""
        try:
            tfidf_matrix = self.tfidf_vectorizer.fit_transform(
                [model_answer, student_answer])
            names = self.tfidf_vectorizer.get_feature_names_out()

            model_sc = tfidf_matrix[0].toarray()[0]
            student_sc = tfidf_matrix[1].toarray()[0]

            m_idx = np.argsort(model_sc)[-top_n:][::-1]
            s_idx = np.argsort(student_sc)[-top_n:][::-1]

            model_terms = [(names[i], round(model_sc[i], 4))
                           for i in m_idx if model_sc[i] > 0]
            student_terms = [(names[i], round(student_sc[i], 4))
                             for i in s_idx if student_sc[i] > 0]

            m_set = set(t[0] for t in model_terms)
            s_set = set(t[0] for t in student_terms)
            common = m_set & s_set

            return {
                'model_top_terms': model_terms,
                'student_top_terms': student_terms,
                'common_terms': list(common),
                'coverage': len(common) / max(len(m_set), 1)
            }
        except Exception:
            return {
                'model_top_terms': [],
                'student_top_terms': [],
                'common_terms': [],
                'coverage': 0
            }

    # ────────────────────────────────────────────────────────
    # COMPONENT 1 — Document-level embedding similarity
    # ────────────────────────────────────────────────────────

    def _embedding_similarity(self, text1, text2):
        """Cosine similarity of sentence-transformer embeddings, calibrated."""
        embs = self.model.encode([text1, text2], convert_to_numpy=True,
                                  normalize_embeddings=True)
        raw = float(np.dot(embs[0], embs[1]))
        return self._calibrate(max(0.0, min(1.0, raw)))

    # ────────────────────────────────────────────────────────
    # COMPONENT 2 — Sentence-level concept coverage
    # ────────────────────────────────────────────────────────

    def _concept_coverage(self, model_answer, student_answer):
        """
        For each sentence in the model answer, find the best-matching
        sentence in the student answer (via embeddings).  Average those
        best-match scores = concept coverage.

        This captures: "did the student cover this concept somewhere,
        even if they used totally different words?"
        """
        model_sents = self._split_sentences(model_answer)
        student_sents = self._split_sentences(student_answer)

        if not model_sents:
            return self._embedding_similarity(model_answer, student_answer)
        if not student_sents:
            return 0.0

        # Encode all sentences in one batch (fast)
        all_sents = model_sents + student_sents
        all_embs = self.model.encode(all_sents, convert_to_numpy=True,
                                      normalize_embeddings=True)
        m_embs = all_embs[:len(model_sents)]
        s_embs = all_embs[len(model_sents):]

        # For each model sentence find the best student sentence match
        sim_matrix = np.dot(m_embs, s_embs.T)          # shape (M, S)
        best_per_model = sim_matrix.max(axis=1)         # shape (M,)

        # Calibrate each best-match score, then average
        calibrated = np.array([self._calibrate(max(0.0, float(v)))
                               for v in best_per_model])
        return float(calibrated.mean())

    # ────────────────────────────────────────────────────────
    # COMPONENT 3 — Lightweight word overlap (fallback)
    # ────────────────────────────────────────────────────────

    def _word_overlap(self, model_answer, student_answer):
        """Content-word overlap with stem-aware matching."""
        model_words = set(re.findall(r'\b[a-z]{3,}\b', model_answer.lower()))
        student_words = set(re.findall(r'\b[a-z]{3,}\b', student_answer.lower()))

        if not model_words:
            return 0.0

        overlap = 0
        for mw in model_words:
            if mw in student_words:
                overlap += 1
            elif len(mw) >= 4 and any(
                sw.startswith(mw[:4]) or mw.startswith(sw[:4])
                for sw in student_words if len(sw) >= 4
            ):
                overlap += 0.7
        recall = overlap / len(model_words)

        if not student_words:
            return 0.0
        prec_overlap = 0
        for sw in student_words:
            if sw in model_words:
                prec_overlap += 1
            elif len(sw) >= 4 and any(
                mw.startswith(sw[:4]) or sw.startswith(mw[:4])
                for mw in model_words if len(mw) >= 4
            ):
                prec_overlap += 0.7
        precision = prec_overlap / len(student_words)

        if recall + precision == 0:
            return 0.0
        f = (2.5 * precision * recall) / (1.5 * precision + recall)
        return min(f, 1.0)

    # ────────────────────────────────────────────────────────
    # HELPERS
    # ────────────────────────────────────────────────────────

    @staticmethod
    def _calibrate(raw_score):
        """
        Map raw cosine similarity from [0, 1] to a calibrated [0, 1] range.

        Sentence-transformer models produce lower absolute similarity
        values than intuitively expected:
        - Exact match ≈ 1.0
        - Strong paraphrase ≈ 0.35-0.60
        - Weak relation ≈ 0.15-0.35
        - Unrelated ≈ 0.0-0.15

        We apply a sigmoid calibration centered at 0.28 so that:
        - Raw 0.42 → ~84% (good paraphrase)
        - Raw 0.15 → ~16% (off-topic)
        - Raw 1.0  → ~100%
        """
        import math
        k = 12       # steepness
        mid = 0.28   # inflection point
        calibrated = 1.0 / (1.0 + math.exp(-k * (raw_score - mid)))
        # Ensure 0.0 maps to ~0 and 1.0 maps to ~1
        floor = 1.0 / (1.0 + math.exp(-k * (0.0 - mid)))
        ceil = 1.0 / (1.0 + math.exp(-k * (1.0 - mid)))
        return max(0.0, min(1.0, (calibrated - floor) / (ceil - floor)))

    @staticmethod
    def _split_sentences(text):
        sents = re.split(r'[.!?]+', text)
        return [s.strip() for s in sents if s.strip() and len(s.strip()) > 10]

    @staticmethod
    def _check_empty(model_answer, student_answer):
        if not model_answer or not student_answer:
            return {'similarity_score': 0.0, 'percentage': 0.0,
                    'interpretation': 'No answer provided'}
        if not model_answer.strip() or not student_answer.strip():
            return {'similarity_score': 0.0, 'percentage': 0.0,
                    'interpretation': 'Empty answer'}
        return None

    @staticmethod
    def _interpret_score(score):
        if score >= 0.85:
            return 'Excellent - Very high conceptual similarity'
        if score >= 0.70:
            return 'Good - Strong conceptual understanding'
        if score >= 0.55:
            return 'Average - Moderate conceptual match'
        if score >= 0.40:
            return 'Below Average - Some relevant concepts present'
        if score >= 0.25:
            return 'Poor - Limited conceptual relevance'
        return 'Very Poor - Little to no relevant content'
