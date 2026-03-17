"""
PDF Exporter Module for the AI Answer Evaluation System.

Generates downloadable PDF reports containing:
- Student information
- Question-wise marks breakdown
- Score analysis charts description
- Feedback for each question
- Overall performance summary

Uses fpdf2 library for PDF generation.
"""

import os
import unicodedata
from datetime import datetime

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False


class PDFExporter:
    """
    Exports evaluation results as formatted PDF reports.
    """

    def __init__(self, export_folder='exports'):
        """
        Initialize PDF exporter.

        Args:
            export_folder: Directory to save generated PDFs
        """
        self.export_folder = export_folder
        os.makedirs(export_folder, exist_ok=True)

    def _safe_text(self, value):
        """Convert text to a core-font-safe representation for fpdf2."""
        text = str(value) if value is not None else ''

        # Replace common smart punctuation with ASCII fallbacks.
        substitutions = {
            '\u2018': "'",
            '\u2019': "'",
            '\u201c': '"',
            '\u201d': '"',
            '\u2013': '-',
            '\u2014': '-',
            '\u2026': '...',
            '\xa0': ' ',
        }
        for src, dst in substitutions.items():
            text = text.replace(src, dst)

        # Normalize accents/compatibility chars and drop unsupported code points.
        text = unicodedata.normalize('NFKD', text)
        return text.encode('latin-1', 'replace').decode('latin-1')

    def generate_report(self, evaluation_data):
        """
        Generate a complete evaluation report as PDF.

        Args:
            evaluation_data: Dictionary containing:
                - student_name: Student's name
                - subject: Subject name
                - total_marks: Total marks obtained
                - max_marks: Maximum possible marks
                - percentage: Score percentage
                - grade: Letter grade
                - questions: List of question result dicts

        Returns:
            Path to the generated PDF file
        """
        if not FPDF_AVAILABLE:
            return None

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Add first page with header
        pdf.add_page()
        self._add_header(pdf, evaluation_data)
        self._add_student_info(pdf, evaluation_data)
        self._add_summary(pdf, evaluation_data)

        # Add question-wise results
        for question in evaluation_data.get('questions', []):
            self._add_question_result(pdf, question)

        # Add overall feedback
        self._add_overall_feedback(pdf, evaluation_data)

        # Add footer
        self._add_footer(pdf)

        # Save PDF
        filename = f"evaluation_{evaluation_data.get('student_name', 'student').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath = os.path.join(self.export_folder, filename)

        pdf.output(filepath)
        return filepath

    def _add_header(self, pdf, data):
        """Add report header with title."""
        # Title
        pdf.set_font('Helvetica', 'B', 20)
        pdf.set_text_color(41, 128, 185)  # Blue
        pdf.cell(0, 15, 'AI Answer Evaluation Report', ln=True, align='C')

        # Subtitle
        pdf.set_font('Helvetica', '', 12)
        pdf.set_text_color(127, 140, 141)  # Gray
        pdf.cell(0, 8, f'Generated on: {datetime.now().strftime("%B %d, %Y at %I:%M %p")}', ln=True, align='C')

        # Line separator
        pdf.set_draw_color(41, 128, 185)
        pdf.line(10, pdf.get_y() + 5, 200, pdf.get_y() + 5)
        pdf.ln(10)

    def _add_student_info(self, pdf, data):
        """Add student information section."""
        pdf.set_font('Helvetica', 'B', 14)
        pdf.set_text_color(44, 62, 80)
        pdf.cell(0, 10, 'Student Information', ln=True)

        pdf.set_font('Helvetica', '', 11)
        pdf.set_text_color(52, 73, 94)

        info_items = [
            ('Student Name', data.get('student_name', 'Anonymous')),
            ('Subject', data.get('subject', 'N/A')),
            ('Total Questions', str(len(data.get('questions', [])))),
        ]

        for label, value in info_items:
            pdf.set_font('Helvetica', 'B', 11)
            pdf.cell(50, 8, f'{label}:', 0, 0)
            pdf.set_font('Helvetica', '', 11)
            pdf.cell(0, 8, self._safe_text(value), ln=True)

        pdf.ln(5)

    def _add_summary(self, pdf, data):
        """Add score summary section."""
        pdf.set_font('Helvetica', 'B', 14)
        pdf.set_text_color(44, 62, 80)
        pdf.cell(0, 10, 'Score Summary', ln=True)

        # Score box
        total = data.get('total_marks', 0)
        max_marks = data.get('max_marks', 0)
        percentage = data.get('percentage', 0)
        grade = data.get('grade', 'F')

        # Determine color based on grade
        if percentage >= 80:
            r, g, b = 39, 174, 96  # Green
        elif percentage >= 60:
            r, g, b = 41, 128, 185  # Blue
        elif percentage >= 40:
            r, g, b = 243, 156, 18  # Yellow/Orange
        else:
            r, g, b = 231, 76, 60  # Red

        pdf.set_fill_color(r, g, b)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font('Helvetica', 'B', 16)
        pdf.cell(60, 15, self._safe_text(f'  Grade: {grade}'), 1, 0, 'L', True)
        pdf.cell(65, 15, self._safe_text(f'  Marks: {total}/{max_marks}'), 1, 0, 'L', True)
        pdf.cell(65, 15, self._safe_text(f'  Percentage: {percentage}%'), 1, 1, 'L', True)

        pdf.set_text_color(0, 0, 0)
        pdf.ln(10)

    def _add_question_result(self, pdf, question):
        """Add individual question result."""
        # Check if we need a new page
        if pdf.get_y() > 230:
            pdf.add_page()

        q_num = question.get('question_number', 0)
        obtained = question.get('obtained_marks', 0)
        max_marks = question.get('max_marks', 10)
        final_score = question.get('final_score', 0)

        # Question header
        pdf.set_font('Helvetica', 'B', 12)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(
            0,
            8,
            self._safe_text(f'Question {q_num}  |  Score: {obtained}/{max_marks} ({final_score}%)'),
            ln=True,
        )

        # Question text
        q_text = question.get('question_text', '')
        if q_text and q_text != f'Question {q_num}':
            pdf.set_font('Helvetica', 'I', 10)
            pdf.set_text_color(100, 100, 100)
            pdf.multi_cell(0, 5, self._safe_text(f'Q: {q_text[:200]}'))

        # Score breakdown
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(52, 73, 94)

        scores = [
            ('Semantic Similarity', question.get('semantic_score', 0)),
            ('Keyword Coverage', question.get('keyword_score', 0)),
            ('Grammar', question.get('grammar_score', 0)),
            ('Writing Quality', question.get('writing_quality_score', 0)),
            ('Relevance', question.get('relevance_score', 0)),
        ]

        score_text = '  |  '.join([f'{name}: {score}%' for name, score in scores])
        pdf.cell(0, 6, self._safe_text(score_text), ln=True)

        # Feedback
        feedback = question.get('feedback', '')
        if feedback:
            pdf.set_font('Helvetica', '', 9)
            pdf.set_text_color(44, 62, 80)
            # Truncate very long feedback
            if len(feedback) > 500:
                feedback = feedback[:500] + '...'
            pdf.multi_cell(0, 5, self._safe_text(f'Feedback: {feedback}'))

        # Separator line
        pdf.set_draw_color(200, 200, 200)
        pdf.line(10, pdf.get_y() + 3, 200, pdf.get_y() + 3)
        pdf.ln(6)

    def _add_overall_feedback(self, pdf, data):
        """Add overall performance feedback section."""
        if pdf.get_y() > 230:
            pdf.add_page()

        pdf.set_font('Helvetica', 'B', 14)
        pdf.set_text_color(44, 62, 80)
        pdf.cell(0, 10, 'Overall Performance Analysis', ln=True)

        percentage = data.get('percentage', 0)
        pdf.set_font('Helvetica', '', 11)
        pdf.set_text_color(52, 73, 94)

        if percentage >= 90:
            overall = "Outstanding performance! The student has demonstrated excellent understanding across all questions."
        elif percentage >= 75:
            overall = "Very good performance. The student shows strong grasp of the subject with minor areas for improvement."
        elif percentage >= 60:
            overall = "Good performance. The student understands core concepts but should work on depth and detail."
        elif percentage >= 40:
            overall = "Below average performance. The student needs to review and practice more on the subject material."
        else:
            overall = "Poor performance. Significant improvement is required. The student should seek additional help and resources."

        pdf.multi_cell(0, 6, self._safe_text(overall))
        pdf.ln(5)

    def _add_footer(self, pdf):
        """Add report footer."""
        pdf.set_y(-25)
        pdf.set_font('Helvetica', 'I', 8)
        pdf.set_text_color(150, 150, 150)
        pdf.cell(0, 5, 'This report was generated by the AI Answer Evaluation System.', 0, 1, 'C')
        pdf.cell(0, 5, 'Scores are computed using NLP algorithms and may need human review.', 0, 0, 'C')
