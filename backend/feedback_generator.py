"""
Feedback Generator Module for the AI Answer Evaluation System.

Generates AI-driven feedback for each student answer based on
evaluation metrics. Uses rule-based logic to create comprehensive,
helpful feedback without relying on external APIs.

Feedback categories:
1. Overall performance assessment
2. Content coverage feedback
3. Writing quality suggestions
4. Grammar improvement tips
5. Specific recommendations
"""


class FeedbackGenerator:
    """
    Generates detailed, constructive feedback for student answers
    based on their evaluation scores.
    """

    def generate_feedback(self, evaluation_result):
        """
        Generate comprehensive feedback for a single question.

        Args:
            evaluation_result: Dictionary containing all evaluation scores:
                - semantic_score: Semantic similarity score (0-100)
                - keyword_score: Keyword matching score (0-100)
                - grammar_score: Grammar score (0-100)
                - writing_quality_score: Writing quality score (0-100)
                - relevance_score: Relevance score (0-100)
                - plagiarism_score: Plagiarism percentage (0-100)
                - final_score: Final weighted score (0-100)
                - keyword_details: Dict with matched/missed keywords
                - grammar_details: Dict with error details
                - writing_details: Dict with writing quality metrics
                - relevance_details: Dict with relevance info

        Returns:
            Dictionary with structured feedback
        """
        semantic = evaluation_result.get('semantic_score', 0)
        keyword = evaluation_result.get('keyword_score', 0)
        grammar = evaluation_result.get('grammar_score', 0)
        writing = evaluation_result.get('writing_quality_score', 0)
        relevance = evaluation_result.get('relevance_score', 0)
        plagiarism = evaluation_result.get('plagiarism_score', 0)
        final = evaluation_result.get('final_score', 0)

        feedback_parts = []

        # 1. Overall assessment
        overall = self._overall_assessment(final)
        feedback_parts.append(overall)

        # 2. Content coverage feedback
        content_feedback = self._content_feedback(semantic, keyword, evaluation_result)
        feedback_parts.append(content_feedback)

        # 3. Relevance feedback
        relevance_feedback = self._relevance_feedback(relevance, evaluation_result)
        if relevance_feedback:
            feedback_parts.append(relevance_feedback)

        # 4. Writing quality feedback
        writing_feedback = self._writing_feedback(writing, evaluation_result)
        feedback_parts.append(writing_feedback)

        # 5. Grammar feedback
        grammar_feedback = self._grammar_feedback(grammar, evaluation_result)
        if grammar_feedback:
            feedback_parts.append(grammar_feedback)

        # 6. Plagiarism warning
        plagiarism_feedback = self._plagiarism_feedback(plagiarism)
        if plagiarism_feedback:
            feedback_parts.append(plagiarism_feedback)

        # 7. Recommendations
        recommendations = self._generate_recommendations(evaluation_result)

        # Combine all feedback
        full_feedback = ' '.join(feedback_parts)

        return {
            'overall_feedback': full_feedback,
            'overall_assessment': overall,
            'content_feedback': content_feedback,
            'writing_feedback': writing_feedback,
            'grammar_feedback': grammar_feedback if grammar_feedback else 'Good grammar.',
            'plagiarism_feedback': plagiarism_feedback if plagiarism_feedback else 'No plagiarism concerns.',
            'recommendations': recommendations,
            'strength_areas': self._identify_strengths(evaluation_result),
            'improvement_areas': self._identify_improvements(evaluation_result)
        }

    def _overall_assessment(self, final_score):
        """Generate overall assessment based on final score."""
        if final_score >= 90:
            return "Excellent work! Your answer demonstrates a thorough understanding of the topic."
        elif final_score >= 80:
            return "Very good answer. You have covered the topic well with minor areas for improvement."
        elif final_score >= 70:
            return "Good answer. You have a solid understanding but some key points could be elaborated further."
        elif final_score >= 60:
            return "Satisfactory answer. The main concepts are covered but the response needs more depth."
        elif final_score >= 50:
            return "Average answer. Several important points are missing and the explanation needs improvement."
        elif final_score >= 40:
            return "Below average. The answer lacks sufficient detail and misses several key concepts."
        elif final_score >= 25:
            return "Poor answer. Most of the expected content is missing. Please review the topic thoroughly."
        else:
            return "Very poor response. The answer does not adequately address the question. Significant improvement is needed."

    def _content_feedback(self, semantic_score, keyword_score, result):
        """Generate feedback about content coverage."""
        feedback = []

        if semantic_score >= 70:
            feedback.append("Your answer shows strong similarity to the expected response, indicating good content coverage.")
        elif semantic_score >= 50:
            feedback.append("Your answer covers some of the expected content but could include more relevant details.")
        else:
            feedback.append("Your answer differs significantly from the expected response. Consider including more relevant information.")

        # Keyword-specific feedback
        keyword_details = result.get('keyword_details', {})
        missed = keyword_details.get('missed', [])
        matched = keyword_details.get('matched', [])

        if missed:
            if len(missed) <= 3:
                feedback.append(f"Consider mentioning these key concepts: {', '.join(missed)}.")
            else:
                feedback.append(f"Several important keywords are missing, including: {', '.join(missed[:3])}, and others.")

        if matched:
            feedback.append(f"Good job including: {', '.join(matched[:3])}.")

        return ' '.join(feedback)

    def _relevance_feedback(self, relevance_score, result):
        """Generate feedback about answer relevance."""
        if relevance_score < 30:
            return "Warning: Your answer appears to be largely off-topic. Make sure you are addressing the specific question asked."
        elif relevance_score < 50:
            return "Parts of your answer seem to deviate from the topic. Try to stay more focused on the question."
        elif relevance_score < 70:
            return ""  # Acceptable relevance, no specific feedback needed
        return ""

    def _writing_feedback(self, writing_score, result):
        """Generate feedback about writing quality."""
        writing_details = result.get('writing_details', {})
        feedback = []

        if writing_score >= 80:
            feedback.append("Your writing quality is excellent, with good readability and vocabulary.")
        elif writing_score >= 60:
            feedback.append("Your writing is clear but could benefit from more varied vocabulary and better sentence structure.")
        elif writing_score >= 40:
            feedback.append("Work on improving your writing clarity. Use varied sentence lengths and richer vocabulary.")
        else:
            feedback.append("Significant improvement is needed in writing quality. Focus on clear, well-structured sentences.")

        # Specific writing metrics feedback
        vocab_diversity = writing_details.get('vocabulary_diversity', 0)
        if vocab_diversity and vocab_diversity < 0.4:
            feedback.append("Try to avoid repeating the same words. Use synonyms and varied expressions.")

        avg_sentence_len = writing_details.get('avg_sentence_length', 0)
        if avg_sentence_len and avg_sentence_len > 30:
            feedback.append("Your sentences are quite long. Consider breaking them into shorter, clearer sentences.")
        elif avg_sentence_len and avg_sentence_len < 8:
            feedback.append("Your sentences are very short. Try to elaborate your points more fully.")

        return ' '.join(feedback)

    def _grammar_feedback(self, grammar_score, result):
        """Generate feedback about grammar."""
        grammar_details = result.get('grammar_details', {})
        error_count = grammar_details.get('error_count', 0)

        if grammar_score >= 90:
            return ""  # Excellent grammar, no feedback needed
        elif grammar_score >= 70:
            return f"Minor grammar issues detected ({error_count} error(s)). Proofread your answers for small mistakes."
        elif grammar_score >= 50:
            return f"Several grammar mistakes found ({error_count} error(s)). Pay attention to sentence structure and punctuation."
        else:
            return f"Significant grammar issues ({error_count} error(s)). Consider reviewing grammar rules and proofreading carefully."

    def _plagiarism_feedback(self, plagiarism_score):
        """Generate feedback about plagiarism."""
        if plagiarism_score >= 85:
            return "⚠️ Warning: Your answer appears to be directly copied. Please write answers in your own words."
        elif plagiarism_score >= 70:
            return "Note: Parts of your answer closely match the source material. Try to paraphrase more."
        return ""

    def _generate_recommendations(self, result):
        """Generate specific improvement recommendations."""
        recommendations = []
        semantic = result.get('semantic_score', 0)
        keyword = result.get('keyword_score', 0)
        grammar = result.get('grammar_score', 0)
        writing = result.get('writing_quality_score', 0)

        if semantic < 60:
            recommendations.append("📖 Review the topic material and understand the key concepts before answering.")

        if keyword < 60:
            recommendations.append("🔑 Include important technical terms and keywords in your answers.")

        if grammar < 70:
            recommendations.append("✍️ Practice writing complete, grammatically correct sentences.")

        if writing < 60:
            recommendations.append("📝 Work on structuring your answers with clear introduction, body, and conclusion.")

        if result.get('relevance_score', 100) < 50:
            recommendations.append("🎯 Read the question carefully and ensure your answer directly addresses what is being asked.")

        if not recommendations:
            recommendations.append("🌟 Keep up the excellent work! Aim for consistency across all questions.")

        return recommendations

    def _identify_strengths(self, result):
        """Identify the strongest areas of the answer."""
        strengths = []
        scores = {
            'Content Knowledge': result.get('semantic_score', 0),
            'Keyword Usage': result.get('keyword_score', 0),
            'Grammar': result.get('grammar_score', 0),
            'Writing Quality': result.get('writing_quality_score', 0),
            'Relevance': result.get('relevance_score', 0)
        }

        for area, score in sorted(scores.items(), key=lambda x: x[1], reverse=True):
            if score >= 70:
                strengths.append(area)

        return strengths if strengths else ['None identified - room for improvement in all areas']

    def _identify_improvements(self, result):
        """Identify areas that need the most improvement."""
        improvements = []
        scores = {
            'Content Knowledge': result.get('semantic_score', 0),
            'Keyword Usage': result.get('keyword_score', 0),
            'Grammar': result.get('grammar_score', 0),
            'Writing Quality': result.get('writing_quality_score', 0),
            'Relevance': result.get('relevance_score', 0)
        }

        for area, score in sorted(scores.items(), key=lambda x: x[1]):
            if score < 60:
                improvements.append(area)

        return improvements if improvements else ['No major improvement areas - good job!']
