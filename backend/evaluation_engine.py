"""
Evaluation Engine Module for the AI Answer Evaluation System.

This is the main orchestrator that runs the complete evaluation pipeline.
It coordinates all individual modules (semantic similarity, keyword matching,
grammar checking, etc.) and produces a unified evaluation result.

Pipeline:
1. Extract text from uploads (file_processor)
2. Preprocess text (text_preprocessor)
3. Run semantic similarity analysis (conceptual understanding)
4. Run keyword matching
5. Run grammar check
6. Analyze writing quality
7. Check relevance
8. Check plagiarism
9. Apply attempt rules (best-N selection)
10. Calculate final scores (scoring_engine)
11. Generate feedback
"""

import re
from backend.text_preprocessor import TextPreprocessor
from backend.semantic_similarity import SemanticSimilarity
from backend.keyword_matcher import KeywordMatcher
from backend.grammar_checker import GrammarChecker
from backend.writing_quality import WritingQualityAnalyzer
from backend.relevance_detector import RelevanceDetector
from backend.plagiarism_checker import PlagiarismChecker
from backend.scoring_engine import ScoringEngine
from backend.feedback_generator import FeedbackGenerator
from backend.config import MIN_ANSWER_LENGTH, SCORING_WEIGHTS


class EvaluationEngine:
    """
    Main evaluation engine that orchestrates the entire NLP evaluation pipeline.
    Takes question-answer pairs and produces comprehensive evaluation results.
    """

    def __init__(self):
        """Initialize all evaluation sub-modules."""
        self.preprocessor = TextPreprocessor()
        self.similarity = SemanticSimilarity()
        self.keyword_matcher = KeywordMatcher()
        self.grammar_checker = GrammarChecker()
        self.writing_analyzer = WritingQualityAnalyzer()
        self.relevance_detector = RelevanceDetector()
        self.plagiarism_checker = PlagiarismChecker()
        self.scoring_engine = ScoringEngine()
        self.feedback_generator = FeedbackGenerator()

    def evaluate_single_question(self, question_text, model_answer, student_answer,
                                  keywords=None, max_marks=10, question_type='descriptive'):
        """
        Evaluate a single question-answer pair through the full pipeline.

        Args:
            question_text: The question text
            model_answer: Expected/correct answer
            student_answer: Student's answer to evaluate
            keywords: List of expected keywords (optional)
            max_marks: Maximum marks for this question
            question_type: 'objective' for MCQ (simple match) or 'descriptive' (full pipeline)

        Returns:
            Dictionary with complete evaluation results
        """
        result = {
            'question_text': question_text,
            'model_answer': model_answer,
            'student_answer': student_answer,
            'keywords': keywords or [],
            'max_marks': max_marks,
            'question_type': question_type
        }

        # Check if student answer is empty or too short
        if not student_answer or not student_answer.strip():
            result.update({
                'semantic_score': 0,
                'keyword_score': 0,
                'grammar_score': 0,
                'writing_quality_score': 0,
                'relevance_score': 0,
                'plagiarism_score': 0,
                'final_score': 0,
                'obtained_marks': 0,
                'grade': 'F',
                'feedback': 'No answer was provided.',
                'detailed_metrics': {}
            })
            return result

        # ============================
        # MCQ / OBJECTIVE QUESTIONS — simple match scoring
        # ============================
        if question_type == 'objective':
            return self._evaluate_mcq(result, model_answer, student_answer, max_marks)

        # ============================
        # DESCRIPTIVE QUESTIONS — full evaluation pipeline
        # ============================
        word_count = self.preprocessor.get_word_count(student_answer)
        if word_count < MIN_ANSWER_LENGTH:
            result.update({
                'semantic_score': 0,
                'keyword_score': 0,
                'grammar_score': 0,
                'writing_quality_score': 0,
                'relevance_score': 0,
                'plagiarism_score': 0,
                'final_score': 0,
                'obtained_marks': 0,
                'grade': 'F',
                'feedback': f'Answer is too short ({word_count} words). Minimum {MIN_ANSWER_LENGTH} words required.',
                'detailed_metrics': {'word_count': word_count}
            })
            return result

        # ============================
        # STEP 1: Preprocess text
        # ============================
        model_processed = self.preprocessor.preprocess(model_answer)
        student_processed = self.preprocessor.preprocess(student_answer)

        # ============================
        # STEP 2: Semantic Similarity
        # ============================
        # Use original text for TF-IDF — it handles its own weighting;
        # pre-removing stopwords/lemmatizing hurts accuracy.
        semantic_result = self.similarity.compute_similarity(
            model_answer,
            student_answer
        )
        semantic_score_raw = semantic_result['percentage']

        # Also get important terms analysis
        terms_analysis = self.similarity.get_important_terms(
            model_answer, student_answer
        )

        # ============================
        # STEP 3: Keyword Matching
        # ============================
        if keywords:
            keyword_result = self.keyword_matcher.match_keywords(
                student_answer, keywords
            )
        else:
            # Auto-suggest keywords if none provided
            auto_keywords = self.keyword_matcher.suggest_keywords(model_answer, top_n=8)
            keyword_result = self.keyword_matcher.match_keywords(
                student_answer, auto_keywords
            )
            keywords = auto_keywords

        keyword_score_raw = keyword_result['percentage']

        # ============================
        # STEP 4: Grammar Check
        # ============================
        # Score relative to model answer: if student grammar matches model, give full marks
        student_grammar_result = self.grammar_checker.check_grammar(student_answer)
        model_grammar_result = self.grammar_checker.check_grammar(model_answer)
        if model_grammar_result['score'] > 0:
            grammar_score = min(100, (student_grammar_result['score'] / model_grammar_result['score']) * 100)
        else:
            grammar_score = student_grammar_result['score']
        grammar_result = student_grammar_result

        # ============================
        # STEP 5: Writing Quality
        # ============================
        # Score relative to model answer: if student writing quality matches model, give full marks
        student_writing_result = self.writing_analyzer.analyze(student_answer)
        model_writing_result = self.writing_analyzer.analyze(model_answer)
        if model_writing_result['score'] > 0:
            writing_score = min(100, (student_writing_result['score'] / model_writing_result['score']) * 100)
        else:
            writing_score = student_writing_result['score']
        writing_result = student_writing_result

        # ============================
        # STEP 6: Relevance Detection
        # ============================
        relevance_result = self.relevance_detector.check_relevance(
            question_text, student_answer, model_answer
        )
        relevance_score_raw = relevance_result['score']

        # ============================
        # STEP 6.5: Concept-priority adjustment
        # ============================
        concept_adjustment = self._compute_concept_priority_adjustment(
            semantic_score_raw,
            keyword_score_raw,
            relevance_result
        )

        semantic_score = semantic_score_raw
        relevance_score = relevance_score_raw
        keyword_score = concept_adjustment['keyword_score_adjusted']

        # ============================
        # STEP 7: Plagiarism Check
        # ============================
        plagiarism_result = self.plagiarism_checker.check_plagiarism(
            student_answer, model_answer
        )
        plagiarism_score = plagiarism_result['plagiarism_percentage']

        # ============================
        # STEP 8: Calculate Final Score
        # ============================
        scores = {
            'semantic_similarity': semantic_score,
            'keyword_matching': keyword_score,
            'grammar': grammar_score,
            'writing_quality': writing_score,
            'relevance': relevance_score,
            'plagiarism_penalty': plagiarism_score,
            'concept_priority_factor': concept_adjustment['concept_priority_factor']
        }

        final_result = self.scoring_engine.calculate_final_score(scores, max_marks)

        # ============================
        # STEP 9: Generate Feedback
        # ============================
        feedback_input = {
            'semantic_score': semantic_score,
            'keyword_score': keyword_score,
            'grammar_score': grammar_score,
            'writing_quality_score': writing_score,
            'relevance_score': relevance_score,
            'plagiarism_score': plagiarism_score,
            'final_score': final_result['final_percentage'],
            'concept_priority_factor': concept_adjustment['concept_priority_factor'],
            'keyword_details': keyword_result,
            'grammar_details': grammar_result,
            'writing_details': writing_result,
            'relevance_details': relevance_result
        }

        feedback = self.feedback_generator.generate_feedback(feedback_input)

        # ============================
        # STEP 10: Compile Results
        # ============================
        result.update({
            'semantic_score': round(semantic_score, 2),
            'keyword_score': round(keyword_score, 2),
            'grammar_score': round(grammar_score, 2),
            'writing_quality_score': round(writing_score, 2),
            'relevance_score': round(relevance_score, 2),
            'plagiarism_score': round(plagiarism_score, 2),
            'final_score': final_result['final_percentage'],
            'obtained_marks': final_result['obtained_marks'],
            'grade': final_result['grade'],
            'feedback': feedback['overall_feedback'],
            'keywords': keywords,
            'detailed_metrics': {
                'semantic': semantic_result,
                'keyword': keyword_result,
                'grammar': grammar_result,
                'writing': writing_result,
                'relevance': relevance_result,
                'plagiarism': plagiarism_result,
                'scoring': final_result,
                'concept_priority': {
                    'semantic_raw': round(semantic_score_raw, 2),
                    'keyword_raw': round(keyword_score_raw, 2),
                    'relevance_raw': round(relevance_score_raw, 2),
                    'keyword_adjusted': round(keyword_score, 2),
                    'concept_signal': round(concept_adjustment['concept_signal'], 2),
                    'intent_coverage': round(concept_adjustment['intent_coverage'], 2),
                    'intent_min': round(concept_adjustment['intent_min'], 2),
                    'priority_factor': round(concept_adjustment['concept_priority_factor'], 2)
                },
                'terms_analysis': terms_analysis,
                'feedback': feedback,
                'preprocessing': {
                    'model_word_count': len(model_processed['tokens']),
                    'student_word_count': len(student_processed['tokens']),
                    'model_sentence_count': len(model_processed['sentences']),
                    'student_sentence_count': len(student_processed['sentences'])
                }
            }
        })

        return result

    def _compute_concept_priority_adjustment(self, semantic_score, keyword_score, relevance_result):
        """
        Prioritize conceptual correctness and question-intent coverage over
        surface keyword overlap.

        Returns adjustment values used by scoring.
        """
        relevance_score = relevance_result.get('score', 0)
        intent_coverage = relevance_result.get('intent_coverage', relevance_score / 100.0) * 100
        intent_min = relevance_result.get('intent_min_score', relevance_score / 100.0) * 100

        # Core conceptual signal weighted toward meaning + question alignment.
        concept_signal = (
            0.45 * semantic_score +
            0.35 * relevance_score +
            0.20 * intent_coverage
        )

        # Cap keyword contribution when conceptual alignment is weak.
        keyword_cap = max(20, concept_signal + 15)
        if intent_min < 15:
            keyword_cap = min(keyword_cap, 40)
        elif intent_min < 20:
            keyword_cap = min(keyword_cap, 45)
        elif intent_min < 35:
            keyword_cap = min(keyword_cap, 60)

        keyword_score_adjusted = min(keyword_score, keyword_cap)

        # Final concept-priority factor to prevent high score for off-topic answers.
        if intent_min < 12:
            concept_priority_factor = 0.45
        elif intent_min < 15:
            concept_priority_factor = 0.50
        elif intent_min < 20:
            concept_priority_factor = 0.60
        elif concept_signal < 45:
            concept_priority_factor = 0.72
        elif concept_signal < 60:
            concept_priority_factor = 0.88
        else:
            concept_priority_factor = 1.0

        return {
            'keyword_score_adjusted': max(0, min(100, keyword_score_adjusted)),
            'concept_priority_factor': max(0.35, min(1.0, concept_priority_factor)),
            'concept_signal': max(0, min(100, concept_signal)),
            'intent_coverage': max(0, min(100, intent_coverage)),
            'intent_min': max(0, min(100, intent_min)),
        }

    def _evaluate_mcq(self, result, model_answer, student_answer, max_marks):
        """
        Evaluate an MCQ question with simple correct/wrong matching.
        No semantic, keyword, grammar, writing, or relevance criteria.
        Correct answer = full marks, wrong = 0.
        """
        # Normalize both answers for comparison
        model_clean = re.sub(r'[^a-zA-Z0-9\s]', '', model_answer.strip().lower())
        student_clean = re.sub(r'[^a-zA-Z0-9\s]', '', student_answer.strip().lower())

        # Check for exact option letter match (a, b, c, d)
        model_option = self._extract_mcq_option(model_answer)
        student_option = self._extract_mcq_option(student_answer)

        is_correct = False
        if model_option and student_option:
            is_correct = model_option == student_option
        else:
            # Fallback: compare full text
            is_correct = model_clean == student_clean or student_clean in model_clean or model_clean in student_clean

        obtained = max_marks if is_correct else 0
        pct = 100.0 if is_correct else 0.0
        grade = self.scoring_engine.get_grade(pct)

        result.update({
            'semantic_score': pct,
            'keyword_score': pct,
            'grammar_score': pct,
            'writing_quality_score': pct,
            'relevance_score': pct,
            'plagiarism_score': 0,
            'final_score': pct,
            'obtained_marks': obtained,
            'grade': grade,
            'feedback': 'Correct answer.' if is_correct else 'Incorrect answer.',
            'detailed_metrics': {
                'mcq': True,
                'is_correct': is_correct,
                'model_option': model_option,
                'student_option': student_option
            }
        })
        return result

    def _extract_mcq_option(self, text):
        """Extract the MCQ option letter (a/b/c/d) from answer text."""
        text = text.strip().lower()
        # Direct option letter: "a", "b", "c", "d"
        if text in ('a', 'b', 'c', 'd'):
            return text
        # Option with format: "(a)", "a)", "a."
        m = re.match(r'^\(?([a-d])\)?[.)\s]', text)
        if m:
            return m.group(1)
        # Option text starting with letter: "a. some text"
        m = re.match(r'^([a-d])\.\s', text)
        if m:
            return m.group(1)
        return None

    def evaluate_all_questions(self, questions_data, student_name='Anonymous',
                               subject='', paper_structure=None,
                               total_marks_override=None):
        """
        Evaluate all questions for a single student.
        Supports attempt-rule enforcement: if the student attempted more
        sub-questions than required, only the highest-scoring ones count.

        Args:
            questions_data: List of dictionaries, each containing:
                - question_number: Question number
                - question_text: The question
                - model_answer: Expected answer
                - student_answer: Student's answer
                - keywords: List of keywords (optional)
                - max_marks: Maximum marks (default: 10)
                - parent_question: (optional) e.g. "Q1" for grouping
                - attempt_required: (optional) how many sub-Qs count
            student_name: Student's name
            subject: Subject name
            paper_structure: (optional) parsed question paper structure dict
            total_marks_override: (optional) authoritative total marks from
                exam structure, used as the denominator instead of the sum
                of individual max_marks

        Returns:
            Complete evaluation result dictionary
        """
        # Evaluate every attempted sub-question
        all_results = []
        for q_data in questions_data:
            q_result = self.evaluate_single_question(
                question_text=q_data.get('question_text', ''),
                model_answer=q_data.get('model_answer', ''),
                student_answer=q_data.get('student_answer', ''),
                keywords=q_data.get('keywords', []),
                max_marks=q_data.get('max_marks', 10),
                question_type=q_data.get('question_type', 'descriptive')
            )
            q_result['question_number'] = q_data.get('question_number', 0)
            q_result['parent_question'] = q_data.get('parent_question', '')
            q_result['attempt_required'] = q_data.get('attempt_required', None)
            all_results.append(q_result)

        # -----------------------------------------------------------
        # ATTEMPT RULE ENFORCEMENT
        # Group by parent_question and apply best-N selection
        # -----------------------------------------------------------
        question_results = self._apply_attempt_rules(all_results, paper_structure)

        # Calculate totals
        totals = self.scoring_engine.calculate_total(question_results)

        # Override max_marks with structure total if provided
        if total_marks_override is not None:
            totals['max_marks'] = total_marks_override
            totals['percentage'] = round(
                (totals['total_marks'] / max(total_marks_override, 1)) * 100, 2
            )
            totals['grade'] = self.scoring_engine.get_grade(totals['percentage'])

        return {
            'student_name': student_name,
            'subject': subject,
            'total_marks': totals['total_marks'],
            'max_marks': totals['max_marks'],
            'percentage': totals['percentage'],
            'grade': totals['grade'],
            'question_count': totals['question_count'],
            'avg_score': totals['avg_score'],
            'highest_score': totals['highest_score'],
            'lowest_score': totals['lowest_score'],
            'questions': question_results,
            'all_attempted': all_results  # includes extras for transparency
        }

    def _apply_attempt_rules(self, all_results, paper_structure=None):
        """
        Apply attempt rules: if a parent question has attempt_required < total
        attempted, keep only the best N sub-questions.
        """
        if not paper_structure:
            return all_results

        # Group results by parent_question
        groups = {}
        ungrouped = []
        for r in all_results:
            parent = r.get('parent_question', '')
            if parent:
                groups.setdefault(parent, []).append(r)
            else:
                ungrouped.append(r)

        final = []
        for parent_key, results in groups.items():
            # Look up attempt_required from paper_structure
            q_struct = paper_structure.get(parent_key, {})
            attempt_required = q_struct.get('attempt_required', len(results))

            if attempt_required and attempt_required < len(results):
                # Sort by final_score descending, pick best N
                sorted_results = sorted(results, key=lambda r: r.get('final_score', 0), reverse=True)
                selected = sorted_results[:attempt_required]
                extras = sorted_results[attempt_required:]
                for r in selected:
                    r['selected'] = True
                for r in extras:
                    r['selected'] = False
                    r['excluded_reason'] = f'Extra attempt — only best {attempt_required} counted'
                final.extend(selected)
            else:
                for r in results:
                    r['selected'] = True
                final.extend(results)

        # Add ungrouped results
        for r in ungrouped:
            r['selected'] = True
        final.extend(ungrouped)

        return final

    def evaluate_batch(self, students_data, subject=''):
        """
        Evaluate multiple students (batch evaluation).

        Args:
            students_data: List of dictionaries, each containing:
                - student_name: Student's name
                - questions: List of question data dicts
            subject: Subject name

        Returns:
            List of evaluation results, one per student
        """
        batch_results = []

        for student_data in students_data:
            result = self.evaluate_all_questions(
                questions_data=student_data.get('questions', []),
                student_name=student_data.get('student_name', 'Anonymous'),
                subject=subject
            )
            batch_results.append(result)

        return batch_results

    def cleanup(self):
        """Clean up resources (e.g., LanguageTool)."""
        try:
            self.grammar_checker.close()
        except Exception:
            pass
