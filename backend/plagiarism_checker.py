"""
Plagiarism Checker Module for the AI Answer Evaluation System.

Detects potential plagiarism by comparing student answers against
model answers and other student answers.

Methods used:
1. N-gram similarity - compares character and word n-grams
2. SequenceMatcher - uses difflib for sequence matching
3. Jaccard similarity - set-based overlap measure

A high similarity with the model answer is expected (it means correctness),
but identical copy is flagged as potential plagiarism.
"""

import re
from difflib import SequenceMatcher
from backend.text_preprocessor import TextPreprocessor


class PlagiarismChecker:
    """
    Detects plagiarism by comparing texts using multiple similarity measures.
    """

    def __init__(self, threshold=0.85):
        """
        Initialize plagiarism checker.

        Args:
            threshold: Similarity above this value is flagged as potential plagiarism
        """
        self.threshold = threshold
        self.preprocessor = TextPreprocessor()

    def check_plagiarism(self, student_answer, model_answer, other_answers=None, max_marks=100):
        """
        Check for plagiarism in a student answer.

        Checks against:
        1. Model answer (direct copy detection)
        2. Other student answers (if provided)

        Args:
            student_answer: The student's answer text
            model_answer: The model/expected answer
            other_answers: Optional list of other student answers to compare against
            max_marks: Maximum score (100 = no plagiarism)

        Returns:
            Dictionary with plagiarism analysis results
        """
        if not student_answer or not student_answer.strip():
            return {
                'score': 0,
                'plagiarism_percentage': 0,
                'is_plagiarized': False,
                'model_similarity': 0,
                'student_similarities': [],
                'method': 'none',
                'details': 'No answer provided'
            }

        # Check similarity with model answer
        model_similarity = self._compute_combined_similarity(student_answer, model_answer)

        # Check if it's a direct copy of the model answer
        is_direct_copy = model_similarity >= self.threshold

        # Check similarity with other student answers
        student_similarities = []
        is_copied_from_student = False

        if other_answers:
            for i, other_answer in enumerate(other_answers):
                if other_answer and other_answer.strip():
                    sim = self._compute_combined_similarity(student_answer, other_answer)
                    student_similarities.append({
                        'student_index': i + 1,
                        'similarity': round(sim, 4)
                    })
                    if sim >= self.threshold:
                        is_copied_from_student = True

        # Determine plagiarism status
        # High similarity with model answer means the student answered correctly — NOT plagiarism.
        # Only flag actual copying from other students as plagiarism.
        is_plagiarized = is_copied_from_student

        # Calculate plagiarism score
        if is_plagiarized:
            max_student_sim = max(s['similarity'] for s in student_similarities) if student_similarities else 0
            plagiarism_percentage = max_student_sim * 100
            score = max(0, (1 - max_student_sim) * max_marks)
        else:
            plagiarism_percentage = 0
            score = max_marks

        return {
            'score': round(score, 2),
            'plagiarism_percentage': round(plagiarism_percentage, 2),
            'is_plagiarized': is_plagiarized,
            'is_direct_copy': is_direct_copy,
            'is_copied_from_student': is_copied_from_student,
            'model_similarity': round(model_similarity, 4),
            'student_similarities': student_similarities,
            'threshold': self.threshold,
            'details': self._generate_details(is_plagiarized, is_direct_copy,
                                              is_copied_from_student, model_similarity)
        }

    def _compute_combined_similarity(self, text1, text2):
        """
        Compute combined similarity using multiple methods.

        Uses:
        1. SequenceMatcher (50% weight)
        2. Word-level Jaccard similarity (25% weight)
        3. Character n-gram similarity (25% weight)

        Args:
            text1: First text
            text2: Second text

        Returns:
            Combined similarity score (0 to 1)
        """
        if not text1 or not text2:
            return 0.0

        # Normalize texts
        text1_lower = text1.lower().strip()
        text2_lower = text2.lower().strip()

        # Method 1: SequenceMatcher
        sequence_sim = SequenceMatcher(None, text1_lower, text2_lower).ratio()

        # Method 2: Word-level Jaccard similarity
        words1 = set(text1_lower.split())
        words2 = set(text2_lower.split())
        if words1 or words2:
            jaccard_sim = len(words1 & words2) / len(words1 | words2)
        else:
            jaccard_sim = 0

        # Method 3: Character n-gram similarity (3-grams)
        ngram_sim = self._ngram_similarity(text1_lower, text2_lower, n=3)

        # Weighted combination
        combined = (0.50 * sequence_sim + 0.25 * jaccard_sim + 0.25 * ngram_sim)

        return max(0.0, min(1.0, combined))

    def _ngram_similarity(self, text1, text2, n=3):
        """
        Calculate n-gram similarity between two texts.

        Args:
            text1: First text
            text2: Second text
            n: Size of n-grams

        Returns:
            Similarity score (0 to 1)
        """
        if len(text1) < n or len(text2) < n:
            return 0.0

        # Generate character n-grams
        ngrams1 = set(text1[i:i+n] for i in range(len(text1) - n + 1))
        ngrams2 = set(text2[i:i+n] for i in range(len(text2) - n + 1))

        if not ngrams1 or not ngrams2:
            return 0.0

        # Jaccard similarity of n-gram sets
        intersection = ngrams1 & ngrams2
        union = ngrams1 | ngrams2

        return len(intersection) / len(union) if union else 0.0

    def _generate_details(self, is_plagiarized, is_direct_copy,
                           is_copied_from_student, model_similarity):
        """Generate human-readable plagiarism analysis details."""
        if not is_plagiarized:
            if model_similarity < 0.5:
                return 'The answer appears to be original with significantly different wording from the model answer.'
            else:
                return 'The answer shows similarity to the model answer but appears to be written in the student\'s own words.'
        else:
            details = []
            if is_direct_copy:
                details.append('Warning: The answer appears to be very closely copied from the model answer.')
            if is_copied_from_student:
                details.append('Warning: High similarity detected with another student\'s answer.')
            details.append('Consider verifying the originality of this response.')
            return ' '.join(details)
