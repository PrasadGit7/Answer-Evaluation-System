"""
Relevance Detector Module for the AI Answer Evaluation System.

Determines whether a student's answer is relevant to the question asked.
Uses sentence-transformer embeddings for deep semantic relevance checking,
with a TF-IDF fallback for robustness.

Algorithm:
1. Embedding similarity between question and student answer
2. Embedding similarity between model answer and student answer (if available)
3. Combine into a relevance score
"""

from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from backend.text_preprocessor import TextPreprocessor
import numpy as np
import re

# Reuse the same singleton model as semantic_similarity
from backend.semantic_similarity import _get_model


class RelevanceDetector:
    """
    Detects whether a student answer is relevant to the given question.
    Uses TF-IDF vectorization and cosine similarity for comparison.
    """

    def __init__(self, threshold=0.3):
        """
        Initialize relevance detector.

        Args:
            threshold: Minimum similarity score for an answer to be considered
                      relevant to the question (default: 0.3)
        """
        self.threshold = threshold
        self.preprocessor = TextPreprocessor()
        self.model = _get_model()
        self.vectorizer = TfidfVectorizer(
            max_features=3000,
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True
        )

    def check_relevance(self, question_text, student_answer, model_answer=None, max_marks=100):
        """
        Check whether the student answer is relevant to the question.

        This is done in two steps:
        1. Direct comparison: Question vs Student Answer
        2. Indirect comparison: Model Answer vs Student Answer (if model answer provided)

        Args:
            question_text: The question text
            student_answer: The student's answer
            model_answer: Optional model answer for additional context
            max_marks: Maximum relevance score

        Returns:
            Dictionary containing:
            - score: Relevance score (0-100)
            - is_relevant: Boolean indicating relevance
            - relevance_level: String description of relevance
            - question_similarity: Similarity between question and answer
            - details: Additional analysis details
        """
        if not question_text or not student_answer:
            return {
                'score': 0,
                'is_relevant': False,
                'relevance_level': 'No answer provided',
                'question_similarity': 0,
                'details': 'Question or answer is empty'
            }

        if not question_text.strip() or not student_answer.strip():
            return {
                'score': 0,
                'is_relevant': False,
                'relevance_level': 'Empty content',
                'question_similarity': 0,
                'details': 'Question or answer is empty'
            }

        # Step 1: Compute question-answer similarity
        question_similarity = self._compute_similarity(question_text, student_answer)

        # Step 2: If model answer is available, compute answer-model similarity
        model_similarity = 0
        if model_answer and model_answer.strip():
            model_similarity = self._compute_similarity(model_answer, student_answer)

        # Step 2.5: Check question-intent coverage (e.g., "define" + "list features")
        intent_scores = self._compute_intent_scores(question_text, student_answer)
        intent_coverage = float(np.mean(intent_scores)) if intent_scores else question_similarity
        intent_min = float(np.min(intent_scores)) if intent_scores else question_similarity

        # Step 3: Compute combined relevance score
        # When question text is a generic placeholder (e.g. from file uploads),
        # rely entirely on model-answer similarity instead of penalizing.
        generic_questions = {'uploaded question', 'question', ''}
        is_generic = question_text.strip().lower() in generic_questions

        if model_answer and is_generic:
            base_similarity = model_similarity
        elif model_answer:
            # Prioritize direct question alignment over model-only overlap.
            base_similarity = 0.6 * question_similarity + 0.4 * model_similarity
        else:
            base_similarity = question_similarity

        # Blend with intent coverage so answers must satisfy what is asked.
        combined_similarity = 0.7 * base_similarity + 0.3 * intent_coverage

        # Strongly penalize answers that miss one or more required intents.
        if intent_min < 0.12:
            combined_similarity *= 0.60
        elif intent_min < 0.20:
            combined_similarity *= 0.78

        combined_similarity = max(0.0, min(1.0, float(combined_similarity)))

        # Step 4: Determine relevance level
        is_relevant = combined_similarity >= self.threshold
        relevance_level = self._get_relevance_level(combined_similarity)

        # Step 5: Calculate score
        score = combined_similarity * max_marks

        return {
            'score': round(min(score, max_marks), 2),
            'is_relevant': is_relevant,
            'relevance_level': relevance_level,
            'question_similarity': round(question_similarity, 4),
            'model_similarity': round(model_similarity, 4) if model_answer else None,
            'combined_similarity': round(combined_similarity, 4),
            'intent_coverage': round(intent_coverage, 4),
            'intent_min_score': round(intent_min, 4),
            'intent_count': len(intent_scores),
            'threshold': self.threshold,
            'details': self._generate_details(combined_similarity, is_relevant)
        }

    def _compute_intent_scores(self, question_text, student_answer):
        """
        Break a multi-part question into intent clauses and score each clause
        against the student answer.
        """
        if not question_text:
            return []

        lowered = question_text.lower().strip()
        lowered = re.sub(r'^q\s*\d+[\).:\-]*\s*', '', lowered)
        lowered = re.sub(r'\s+', ' ', lowered)

        # Split by common multi-part connectors.
        parts = re.split(r'\s*(?:,|;|\band\b|\&|\bplus\b)\s*', lowered)
        clauses = []
        for part in parts:
            part = part.strip(' .:?!-')
            if len(part.split()) >= 3:
                clauses.append(part)

        # Fallback to full question when no clear multi-part clause is found.
        if not clauses:
            clauses = [lowered]

        student_chunks = [
            chunk.strip() for chunk in re.split(r'[.!?;\n]+', student_answer)
            if len(chunk.strip().split()) >= 4
        ]
        if not student_chunks:
            student_chunks = [student_answer]

        scores = []
        for clause in clauses:
            semantic_scores = [self._compute_similarity(clause, chunk) for chunk in student_chunks]
            semantic_best = max(semantic_scores) if semantic_scores else self._compute_similarity(clause, student_answer)
            lexical = self._clause_lexical_overlap(clause, student_answer)

            # Mostly semantic, with a lexical anchor for direct concept mentions.
            combined = 0.85 * semantic_best + 0.15 * lexical
            scores.append(max(0.0, min(1.0, float(combined))))

        return scores

    @staticmethod
    def _clause_lexical_overlap(clause, student_answer):
        """Compute lightweight lexical overlap for intent clause anchoring."""
        directive_words = {
            'define', 'identify', 'explain', 'describe', 'discuss', 'list',
            'state', 'mention', 'elaborate', 'compare', 'differentiate', 'outline'
        }
        stop_words = {
            'the', 'and', 'for', 'with', 'that', 'this', 'from', 'into', 'over',
            'what', 'which', 'when', 'where', 'why', 'how', 'are', 'was', 'were',
            'its', 'their', 'your', 'our', 'can', 'may', 'should', 'could', 'would'
        }

        clause_tokens = [
            tok for tok in re.findall(r'\b[a-z]{3,}\b', clause.lower())
            if tok not in directive_words and tok not in stop_words
        ]
        if not clause_tokens:
            return 0.0

        student_tokens = set(re.findall(r'\b[a-z]{3,}\b', student_answer.lower()))
        unique_clause = set(clause_tokens)
        overlap_count = sum(1 for tok in unique_clause if tok in student_tokens)
        return overlap_count / max(len(unique_clause), 1)

    def _compute_similarity(self, text1, text2):
        """
        Compute similarity using embedding cosine + TF-IDF fallback.
        Embedding captures meaning; TF-IDF catches surface overlap.
        """
        try:
            # Primary: sentence-transformer embedding similarity
            embs = self.model.encode([text1, text2], convert_to_numpy=True,
                                      normalize_embeddings=True)
            emb_sim = float(np.dot(embs[0], embs[1]))
            emb_sim = max(0.0, min(1.0, emb_sim))

            # Secondary: TF-IDF cosine similarity
            vectorizer = TfidfVectorizer(
                max_features=3000, ngram_range=(1, 2),
                min_df=1, sublinear_tf=True
            )
            tfidf_matrix = vectorizer.fit_transform([text1, text2])
            tfidf_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            tfidf_sim = max(0.0, min(1.0, float(tfidf_sim)))

            # Blend: 70% embedding (conceptual), 30% TF-IDF (surface)
            return 0.70 * emb_sim + 0.30 * tfidf_sim
        except Exception:
            return 0.0

    def _get_relevance_level(self, similarity):
        """Classify relevance into levels based on similarity score."""
        if similarity >= 0.7:
            return 'Highly Relevant'
        elif similarity >= 0.5:
            return 'Relevant'
        elif similarity >= self.threshold:
            return 'Partially Relevant'
        elif similarity >= 0.15:
            return 'Marginally Relevant'
        else:
            return 'Irrelevant'

    def _generate_details(self, similarity, is_relevant):
        """Generate human-readable relevance details."""
        if is_relevant:
            if similarity >= 0.7:
                return 'The answer is highly relevant to the question and covers the main topic effectively.'
            elif similarity >= 0.5:
                return 'The answer is relevant and addresses the question, but could be more focused.'
            else:
                return 'The answer is somewhat relevant but may contain off-topic content.'
        else:
            if similarity >= 0.15:
                return 'The answer has limited relevance to the question. Consider staying more on topic.'
            else:
                return 'The answer appears to be largely irrelevant to the question asked.'
