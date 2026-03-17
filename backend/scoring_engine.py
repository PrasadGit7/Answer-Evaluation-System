"""
Scoring Engine Module for the AI Answer Evaluation System.

Combines all individual evaluation scores into a final score using
configurable weights. Determines grades based on percentage boundaries.

Scoring Formula:
    Final Score = w1 * semantic_score
                + w2 * keyword_score
                + w3 * grammar_score
                + w4 * writing_quality_score
                + w5 * relevance_score
                + w6 * (1 - plagiarism_penalty)

All weights are configurable via config.py
"""

from backend.config import (
    SCORING_WEIGHTS,
    GRADE_BOUNDARIES,
    CONCEPTUAL_MIN_FOR_LANGUAGE_CREDIT,
)


class ScoringEngine:
    """
    Calculates final scores by combining individual evaluation metrics
    with configurable weights.
    """

    def __init__(self, weights=None):
        """
        Initialize scoring engine with evaluation weights.

        Args:
            weights: Dictionary of scoring weights (optional, defaults to config)
        """
        self.weights = weights or SCORING_WEIGHTS
        self.grade_boundaries = GRADE_BOUNDARIES

    def calculate_final_score(self, scores, max_marks=10):
        """
        Calculate the final score for a single question.

        Args:
            scores: Dictionary containing individual evaluation scores (0-100 scale)
                - semantic_similarity: Semantic similarity score
                - keyword_matching: Keyword matching score
                - grammar: Grammar score
                - writing_quality: Writing quality score
                - relevance: Relevance score
                - plagiarism_penalty: Plagiarism score (higher = more plagiarized)
            max_marks: Maximum marks for the question

        Returns:
            Dictionary with final score details
        """
        # Extract individual scores (default to 0 if not provided)
        semantic = scores.get('semantic_similarity', 0)
        keyword = scores.get('keyword_matching', 0)
        grammar = scores.get('grammar', 0)
        writing = scores.get('writing_quality', 0)
        relevance = scores.get('relevance', 0)
        plagiarism = scores.get('plagiarism_penalty', 0)
        concept_priority_factor = scores.get('concept_priority_factor', 1.0)

        # Ensure all scores are in 0-100 range
        semantic = max(0, min(100, semantic))
        keyword = max(0, min(100, keyword))
        grammar = max(0, min(100, grammar))
        writing = max(0, min(100, writing))
        relevance = max(0, min(100, relevance))
        plagiarism = max(0, min(100, plagiarism))
        concept_priority_factor = max(0.35, min(1.0, concept_priority_factor))

        # Rule: when conceptual correctness is too low, language quality and
        # originality should not increase marks for an almost-wrong answer.
        allow_language_credit = semantic >= CONCEPTUAL_MIN_FOR_LANGUAGE_CREDIT
        grammar_for_scoring = grammar if allow_language_credit else 0
        writing_for_scoring = writing if allow_language_credit else 0
        originality_for_scoring = (100 - plagiarism) if allow_language_credit else 0

        # Calculate weighted final score (0-100 scale)
        final_percentage = (
            self.weights['semantic_similarity'] * semantic +
            self.weights['keyword_matching'] * keyword +
            self.weights['grammar'] * grammar_for_scoring +
            self.weights['writing_quality'] * writing_for_scoring +
            self.weights['relevance'] * relevance +
            self.weights['plagiarism_penalty'] * originality_for_scoring
        )

        # Apply concept-priority gate so off-topic answers do not score high
        # from surface keyword overlap alone.
        final_percentage = final_percentage * concept_priority_factor

        # Clamp to 0-100
        final_percentage = max(0, min(100, final_percentage))

        # Convert percentage to actual marks
        obtained_marks = (final_percentage / 100) * max_marks

        # Determine grade
        grade = self.get_grade(final_percentage)

        return {
            'final_percentage': round(final_percentage, 2),
            'obtained_marks': round(obtained_marks, 2),
            'max_marks': max_marks,
            'grade': grade,
            'breakdown': {
                'semantic_similarity': {
                    'score': round(semantic, 2),
                    'weight': self.weights['semantic_similarity'],
                    'weighted_score': round(self.weights['semantic_similarity'] * semantic, 2)
                },
                'keyword_matching': {
                    'score': round(keyword, 2),
                    'weight': self.weights['keyword_matching'],
                    'weighted_score': round(self.weights['keyword_matching'] * keyword, 2)
                },
                'grammar': {
                    'score': round(grammar, 2),
                    'score_used': round(grammar_for_scoring, 2),
                    'weight': self.weights['grammar'],
                    'weighted_score': round(self.weights['grammar'] * grammar_for_scoring, 2)
                },
                'writing_quality': {
                    'score': round(writing, 2),
                    'score_used': round(writing_for_scoring, 2),
                    'weight': self.weights['writing_quality'],
                    'weighted_score': round(self.weights['writing_quality'] * writing_for_scoring, 2)
                },
                'relevance': {
                    'score': round(relevance, 2),
                    'weight': self.weights['relevance'],
                    'weighted_score': round(self.weights['relevance'] * relevance, 2)
                },
                'plagiarism': {
                    'score': round(plagiarism, 2),
                    'originality_used': round(originality_for_scoring, 2),
                    'weight': self.weights['plagiarism_penalty'],
                    'weighted_score': round(self.weights['plagiarism_penalty'] * originality_for_scoring, 2)
                },
                'concept_priority': {
                    'factor': round(concept_priority_factor, 2),
                    'applied_to_total': True
                },
                'conceptual_gate': {
                    'threshold': CONCEPTUAL_MIN_FOR_LANGUAGE_CREDIT,
                    'semantic_score': round(semantic, 2),
                    'language_quality_credit_applied': allow_language_credit
                }
            }
        }

    def calculate_total(self, question_results):
        """
        Calculate total marks and overall statistics from all question results.

        Args:
            question_results: List of question result dictionaries

        Returns:
            Dictionary with total marks, percentage, grade, and statistics
        """
        if not question_results:
            return {
                'total_marks': 0,
                'max_marks': 0,
                'percentage': 0,
                'grade': 'F',
                'question_count': 0,
                'avg_score': 0,
                'highest_score': 0,
                'lowest_score': 0
            }

        total_obtained = sum(q.get('obtained_marks', 0) for q in question_results)
        total_max = sum(q.get('max_marks', 10) for q in question_results)
        percentages = [q.get('final_percentage', 0) for q in question_results]

        percentage = (total_obtained / max(total_max, 1)) * 100
        grade = self.get_grade(percentage)

        return {
            'total_marks': round(total_obtained, 2),
            'max_marks': total_max,
            'percentage': round(percentage, 2),
            'grade': grade,
            'question_count': len(question_results),
            'avg_score': round(sum(percentages) / max(len(percentages), 1), 2),
            'highest_score': round(max(percentages), 2) if percentages else 0,
            'lowest_score': round(min(percentages), 2) if percentages else 0
        }

    def get_grade(self, percentage):
        """
        Determine grade based on percentage.

        Args:
            percentage: Score as percentage (0-100)

        Returns:
            Grade string (e.g., 'A+', 'B', 'F')
        """
        for grade, min_pct in sorted(self.grade_boundaries.items(),
                                      key=lambda x: x[1], reverse=True):
            if percentage >= min_pct:
                return grade
        return 'F'
