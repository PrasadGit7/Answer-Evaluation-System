"""
Keyword Matcher Module for the AI Answer Evaluation System.

Matches keywords defined by the teacher against student answers.
Supports exact matching, partial matching, lemmatized matching, and
**semantic matching** via sentence-transformer embeddings so that
synonyms / paraphrases of a keyword still receive credit.

Algorithm:
1. Exact text match (weight 1.0)
2. Lemmatized match (weight 0.9)
3. Semantic embedding match — keyword meaning ≈ student text (weight 0.8)
4. Partial / substring match (weight 0.7)
5. Missed
"""

import re
import numpy as np
from backend.text_preprocessor import TextPreprocessor
from backend.semantic_similarity import _get_model


class KeywordMatcher:
    """
    Matches expected keywords in student answers.
    Supports exact, partial, and fuzzy matching.
    """

    def __init__(self):
        """Initialize keyword matcher with text preprocessor and embedding model."""
        self.preprocessor = TextPreprocessor()
        self.model = _get_model()
        self._semantic_threshold = 0.40  # minimum cosine sim to count as semantic match

    def match_keywords(self, student_answer, keywords, max_marks=100):
        """
        Match keywords in a student answer and calculate the score.

        Args:
            student_answer: The student's answer text
            keywords: List of expected keywords
            max_marks: Maximum marks for keyword matching

        Returns:
            Dictionary containing:
            - matched: List of matched keywords
            - missed: List of missed keywords
            - partial_matches: Keywords found partially
            - score: Calculated score (0-100)
            - percentage: Match percentage
        """
        if not student_answer or not keywords:
            return {
                'matched': [],
                'missed': keywords if keywords else [],
                'partial_matches': [],
                'score': 0,
                'percentage': 0,
                'details': 'No answer or no keywords provided'
            }

        # Preprocess the student answer
        answer_lower = student_answer.lower().strip()
        answer_processed = self.preprocessor.preprocess(student_answer)
        answer_tokens = set(answer_processed['lemmatized_tokens'])
        answer_text_processed = answer_processed['processed_text']

        matched = []
        missed = []
        partial_matches = []

        for keyword in keywords:
            keyword = keyword.strip()
            if not keyword:
                continue

            keyword_lower = keyword.lower()
            keyword_processed = self.preprocessor.preprocess(keyword)
            keyword_lemmatized = ' '.join(keyword_processed['lemmatized_tokens'])

            # Check 1: Exact match (case-insensitive)
            if keyword_lower in answer_lower:
                matched.append({
                    'keyword': keyword,
                    'match_type': 'exact',
                    'weight': 1.0
                })
            # Check 2: Lemmatized match
            elif keyword_lemmatized in answer_text_processed:
                matched.append({
                    'keyword': keyword,
                    'match_type': 'lemmatized',
                    'weight': 0.9
                })
            # Check 3: Semantic embedding match (synonym / paraphrase)
            elif self._check_semantic_match(keyword, answer_lower):
                matched.append({
                    'keyword': keyword,
                    'match_type': 'semantic',
                    'weight': 0.8
                })
            # Check 4: Partial/word-level match (for multi-word keywords)
            elif self._check_partial_match(keyword_lower, answer_lower, answer_tokens):
                partial_matches.append({
                    'keyword': keyword,
                    'match_type': 'partial',
                    'weight': 0.7
                })
            else:
                missed.append(keyword)

        # Calculate score
        total_keywords = len(keywords)
        if total_keywords == 0:
            score = 0
            percentage = 0
        else:
            # Full matches get full weight, partial matches get half weight
            weighted_matches = sum(m['weight'] for m in matched) + sum(p['weight'] for p in partial_matches)
            percentage = (weighted_matches / total_keywords) * 100
            score = (percentage / 100) * max_marks

        return {
            'matched': [m['keyword'] for m in matched],
            'matched_details': matched,
            'missed': missed,
            'partial_matches': [p['keyword'] for p in partial_matches],
            'partial_match_details': partial_matches,
            'score': round(min(score, max_marks), 2),
            'percentage': round(min(percentage, 100), 2),
            'total_keywords': total_keywords,
            'matched_count': len(matched),
            'partial_count': len(partial_matches),
            'missed_count': len(missed)
        }

    def _check_partial_match(self, keyword, answer, answer_tokens):
        """
        Check if keyword is partially present in the answer.
        For multi-word keywords, check if most words are present.
        """
        keyword_words = keyword.split()

        if len(keyword_words) == 1:
            return keyword in answer

        found_count = sum(1 for word in keyword_words if word in answer)
        return found_count >= len(keyword_words) * 0.6

    def _check_semantic_match(self, keyword, answer_text):
        """
        Check if the keyword's *meaning* is present in the answer using
        sentence-transformer embeddings.  Splits the answer into sentence
        chunks and checks each against the keyword.

        Returns True if any chunk is semantically close enough.
        """
        try:
            # Split answer into sentence-sized chunks for better precision
            sents = re.split(r'[.!?;\n]+', answer_text)
            sents = [s.strip() for s in sents if len(s.strip()) > 5]
            if not sents:
                return False

            # Encode keyword + all sentences in one batch
            texts = [keyword] + sents
            embs = self.model.encode(texts, convert_to_numpy=True,
                                      normalize_embeddings=True)
            kw_emb = embs[0]
            sent_embs = embs[1:]

            # Check if any sentence is semantically close to the keyword
            sims = np.dot(sent_embs, kw_emb)
            return float(sims.max()) >= self._semantic_threshold
        except Exception:
            return False

    def suggest_keywords(self, model_answer, top_n=10):
        """
        Automatically suggest keywords from the model answer.
        Uses TF-IDF-like importance scoring to identify key terms.

        Args:
            model_answer: The model/expected answer text
            top_n: Number of keywords to suggest

        Returns:
            List of suggested keywords
        """
        if not model_answer:
            return []

        # Preprocess the model answer
        processed = self.preprocessor.preprocess(model_answer)
        tokens = processed['tokens_no_stopwords']

        # Count term frequencies
        term_freq = {}
        for token in tokens:
            token_lower = token.lower()
            if len(token_lower) > 2:  # Skip very short words
                term_freq[token_lower] = term_freq.get(token_lower, 0) + 1

        # Sort by frequency and return top terms
        sorted_terms = sorted(term_freq.items(), key=lambda x: x[1], reverse=True)
        return [term for term, freq in sorted_terms[:top_n]]
