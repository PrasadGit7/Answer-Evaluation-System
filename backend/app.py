"""
Main Flask Application for the AI Answer Evaluation System.

This is the entry point of the application. It sets up:
- Flask app configuration
- Database initialization
- API routes for evaluation
- Template rendering for frontend pages
- File upload handling

API Endpoints:
- GET  /              → Landing page
- GET  /upload        → Upload page
- POST /api/evaluate  → Evaluate answers
- GET  /dashboard/<id> → View evaluation results
- GET  /history       → View all evaluations
- GET  /api/evaluation/<id> → Get evaluation data as JSON
- GET  /api/export-pdf/<id> → Export evaluation as PDF
- DELETE /api/evaluation/<id> → Delete an evaluation
"""

import os
import sys
import re
import json
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, send_file)
from werkzeug.utils import secure_filename

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.config import (UPLOAD_FOLDER, EXPORT_FOLDER, DATABASE_URI,
                             SECRET_KEY, MAX_CONTENT_LENGTH, ALLOWED_EXTENSIONS)
from backend.database import db, init_db, save_evaluation, get_evaluation, get_all_evaluations, delete_evaluation
from backend.evaluation_engine import EvaluationEngine
from backend.file_processor import FileProcessor
from backend.pdf_exporter import PDFExporter
from backend.question_paper_analyzer import QuestionPaperAnalyzer
from backend.student_answer_analyzer import StudentAnswerAnalyzer

# ============================================================
# APP INITIALIZATION
# ============================================================

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend', 'templates'),
    static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend', 'static')
)

# Configuration
app.config['SECRET_KEY'] = SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Create necessary directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(EXPORT_FOLDER, exist_ok=True)
os.makedirs(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database'), exist_ok=True)

# Initialize database
init_db(app)

# Initialize modules
file_processor = FileProcessor()
pdf_exporter = PDFExporter(EXPORT_FOLDER)
question_paper_analyzer = QuestionPaperAnalyzer()
student_answer_analyzer = StudentAnswerAnalyzer()

# Lazy-load evaluation engine (it loads NLP models, can be slow)
_evaluation_engine = None


def get_engine():
    """Lazy-load the evaluation engine."""
    global _evaluation_engine
    if _evaluation_engine is None:
        _evaluation_engine = EvaluationEngine()
    return _evaluation_engine


def allowed_file(filename):
    """Check if a file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ============================================================
# PAGE ROUTES (Frontend)
# ============================================================

@app.route('/')
def index():
    """Landing page."""
    return render_template('index.html')


@app.route('/upload')
def upload_page():
    """Upload page for submitting answers."""
    return render_template('upload.html')


@app.route('/dashboard/<int:evaluation_id>')
def dashboard(evaluation_id):
    """Dashboard page showing evaluation results."""
    evaluation = get_evaluation(evaluation_id)
    if not evaluation:
        return redirect(url_for('history'))
    return render_template('dashboard.html', evaluation_id=evaluation_id)


@app.route('/history')
def history():
    """History page showing all evaluations."""
    evaluations = get_all_evaluations()
    return render_template('history.html', evaluations=evaluations)


# ============================================================
# API ROUTES
# ============================================================

@app.route('/api/evaluate', methods=['POST'])
def evaluate():
    """
    Main evaluation API endpoint.

    Accepts either:
    1. JSON data with text answers directly
    2. File uploads (model answer file + student answer file)

    Request JSON format:
    {
        "student_name": "John Doe",
        "subject": "Biology",
        "questions": [
            {
                "question_number": 1,
                "question_text": "What is photosynthesis?",
                "model_answer": "Photosynthesis is...",
                "student_answer": "Photosynthesis is the process...",
                "keywords": ["sunlight", "chlorophyll", "glucose"],
                "max_marks": 10
            },
            ...
        ]
    }

    Returns:
        JSON response with evaluation results and evaluation ID
    """
    try:
        engine = get_engine()

        # Check if it's a file upload or JSON data
        if request.content_type and 'multipart/form-data' in request.content_type:
            # Handle file upload
            return _handle_file_upload(engine)
        else:
            # Handle JSON data
            return _handle_json_evaluation(engine)

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def _handle_json_evaluation(engine):
    """Handle evaluation from JSON data."""
    data = request.get_json()

    if not data:
        return jsonify({'success': False, 'error': 'No data provided'}), 400

    student_name = data.get('student_name', 'Anonymous')
    subject = data.get('subject', '')
    questions = data.get('questions', [])

    if not questions:
        return jsonify({'success': False, 'error': 'No questions provided'}), 400

    # Run evaluation
    result = engine.evaluate_all_questions(
        questions_data=questions,
        student_name=student_name,
        subject=subject
    )

    # Save to database
    evaluation = save_evaluation(result)

    return jsonify({
        'success': True,
        'evaluation_id': evaluation.id,
        'result': result
    })


def _handle_file_upload(engine):
    """Handle evaluation from file uploads."""
    student_name = request.form.get('student_name', 'Anonymous')
    subject = request.form.get('subject', '')

    # Get uploaded files
    model_file = request.files.get('model_answer_file')
    student_file = request.files.get('student_answer_file')

    # Get question text and keywords from form
    question_text = request.form.get('question_text', 'Uploaded Question')
    keywords_str = request.form.get('keywords', '')
    total_marks = float(request.form.get('total_marks', request.form.get('max_marks', 60)))

    # Get paper structure if available (JSON string from frontend)
    paper_structure_str = request.form.get('paper_structure', '')
    paper_structure = None
    if paper_structure_str:
        try:
            paper_structure = json.loads(paper_structure_str)
        except (json.JSONDecodeError, TypeError):
            paper_structure = None

    # Get exam structure if available (clean schema with per-question marks)
    exam_structure_str = request.form.get('exam_structure', '')
    exam_structure = None
    if exam_structure_str:
        try:
            exam_structure = json.loads(exam_structure_str)
        except (json.JSONDecodeError, TypeError):
            exam_structure = None

    # Parse keywords
    keywords = [k.strip() for k in keywords_str.split(',') if k.strip()] if keywords_str else []

    # Check if we have text input instead of files
    model_answer_text = request.form.get('model_answer', '')
    student_answer_text = request.form.get('student_answer', '')

    # Process model answer
    if model_file and model_file.filename and allowed_file(model_file.filename):
        filename = secure_filename(model_file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f'model_{filename}')
        model_file.save(filepath)
        model_result = file_processor.extract_text(filepath)
        if model_result['success']:
            model_answer_text = model_result['text']
        else:
            return jsonify({'success': False, 'error': f'Failed to extract model answer: {model_result["error"]}'}), 400

    if student_file and student_file.filename and allowed_file(student_file.filename):
        filename = secure_filename(student_file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f'student_{filename}')
        student_file.save(filepath)
        student_result = file_processor.extract_text(filepath)
        if student_result['success']:
            student_answer_text = student_result['text']
        else:
            return jsonify({'success': False, 'error': f'Failed to extract student answer: {student_result["error"]}'}), 400

    if not model_answer_text or not student_answer_text:
        return jsonify({'success': False, 'error': 'Both model answer and student answer are required'}), 400

    # Build questions data — use exam_structure for per-question marks & types
    questions_data = _parse_multiple_questions(
        question_text, model_answer_text, student_answer_text, keywords, total_marks,
        paper_structure=paper_structure, exam_structure=exam_structure
    )

    # Determine authoritative max marks from structure
    structure_total = None
    if exam_structure and exam_structure.get('total_marks'):
        structure_total = float(exam_structure['total_marks'])
    else:
        structure_total = total_marks

    # Run evaluation
    result = engine.evaluate_all_questions(
        questions_data=questions_data,
        student_name=student_name,
        subject=subject,
        paper_structure=paper_structure,
        total_marks_override=structure_total
    )

    # Save to database
    evaluation = save_evaluation(result)

    return jsonify({
        'success': True,
        'evaluation_id': evaluation.id,
        'result': result
    })


def _split_text_by_q_markers(text, q_numbers):
    """
    Split text into blocks by main Q-number markers (Q1, Q.1, Q 1, etc.).
    Returns dict {q_num: text_block}.
    """
    if not text or not q_numbers:
        return {}

    # Build combined alternation for expected Q numbers
    q_alts = '|'.join(str(n) for n in sorted(q_numbers))
    pattern = rf'(?:^|\n)\s*Q\.?\s*({q_alts})\s*[.):\-]?\s*'

    matches = list(re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE))

    if not matches:
        return {}

    blocks = {}
    for i, m in enumerate(matches):
        q_num = int(m.group(1))
        block_start = m.end()
        block_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        blocks[q_num] = text[block_start:block_end].strip()

    return blocks


def _extract_subitems(text, expected_count):
    """
    Extract individual sub-items from a text block (for MCQs or sub-questions).
    Tries numbered (1. / 1)) then lettered (A. / A)) patterns.
    Returns dict {0-based-index: text}.
    """
    if not text:
        return {}

    items = {}

    # Try numbered: 1) text  2) text ... or 1. text  2. text ...
    pattern = r'(?:^|\n)\s*(\d+)\s*[.):\-]\s*'
    matches = list(re.finditer(pattern, text, re.MULTILINE))

    if len(matches) >= 2:
        for i, m in enumerate(matches):
            num = int(m.group(1))
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            items[num - 1] = text[start:end].strip()
        return items

    # Try lettered: A) text  B) text ... or a. text  b. text ...
    pattern = r'(?:^|\n)\s*([A-Za-z])\s*[.):\-]\s*'
    matches = list(re.finditer(pattern, text, re.MULTILINE))

    if len(matches) >= 2:
        for i, m in enumerate(matches):
            letter = m.group(1).upper()
            idx = ord(letter) - ord('A')
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            items[idx] = text[start:end].strip()
        return items

    # Fallback: split by lines and assign by position
    lines = [l.strip() for l in text.strip().split('\n') if l.strip()]
    for i, line in enumerate(lines[:expected_count]):
        cleaned = re.sub(r'^\s*(?:\d+|[A-Za-z])\s*[.):\-]\s*', '', line).strip()
        items[i] = cleaned or line

    return items


def _split_by_labels(text, labels):
    """Split a text block by sub-question labels (A, B, C or 1, 2, 3)."""
    if not labels or not text:
        return {0: text or ''}

    positions = []
    for i, label in enumerate(labels):
        if not label:
            continue
        escaped = re.escape(str(label))
        pattern = rf'(?:^|\n)\s*{escaped}\s*[.):\-]\s*'
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if m:
            positions.append((m.start(), m.end(), i))

    if not positions:
        return {0: text}

    positions.sort(key=lambda x: x[0])

    items = {}
    for j, (start, end, idx) in enumerate(positions):
        block_start = end
        block_end = positions[j + 1][0] if j + 1 < len(positions) else len(text)
        items[idx] = text[block_start:block_end].strip()

    return items


def _parse_with_exam_structure(model_text, student_text, keywords, exam_structure):
    """
    Parse and pair model/student answers guided by exam_structure.
    MCQs (objective) come first in sequence, then descriptive questions.
    Returns list of question dicts or None on failure.
    """
    es_questions = exam_structure.get('questions', [])
    if not es_questions:
        return None

    # Extract Q numbers from structure
    q_numbers = []
    for eq in es_questions:
        m = re.search(r'\d+', eq.get('question_number', ''))
        if m:
            q_numbers.append(int(m.group()))

    if not q_numbers:
        return None

    # Split texts by main Q markers
    model_blocks = _split_text_by_q_markers(model_text, q_numbers)
    student_blocks = _split_text_by_q_markers(student_text, q_numbers)

    # Need at least some blocks to proceed
    if not model_blocks and not student_blocks:
        return None

    result_mcq = []
    result_desc = []

    for eq in es_questions:
        qn = eq.get('question_number', '')          # e.g. "Q1"
        m = re.search(r'\d+', qn)
        if not m:
            continue
        q_num = int(m.group())
        q_type = eq.get('question_type', 'descriptive')
        subs = eq.get('subquestions', [])

        model_block = model_blocks.get(q_num, '')
        student_block = student_blocks.get(q_num, '')

        if q_type == 'objective':
            # MCQ: split into individual sub-items and pair by position
            n_subs = len(subs) or eq.get('total_subquestions', 0)
            model_items = _extract_subitems(model_block, n_subs)
            student_items = _extract_subitems(student_block, n_subs)

            for idx in range(n_subs):
                sub = subs[idx] if idx < len(subs) else {}
                result_mcq.append({
                    'question_number': f"{q_num}.{idx + 1}",
                    'question_text': sub.get('question_text', f'MCQ {idx + 1}'),
                    'model_answer': model_items.get(idx, ''),
                    'student_answer': student_items.get(idx, ''),
                    'keywords': [],
                    'max_marks': sub.get('marks', eq.get('marks_per_subquestion', 1)),
                    'question_type': 'objective',
                    'parent_question': qn,
                    'attempt_required': None
                })
        else:
            # Descriptive question
            total_q_marks = eq.get('total_marks') or 12
            attempt_req = eq.get('attempt_required')

            if len(subs) > 1:
                # Multiple sub-questions: split and pair by labels
                sub_labels = [s.get('subquestion_label', '') for s in subs]
                model_sub_items = _split_by_labels(model_block, sub_labels)
                student_sub_items = _split_by_labels(student_block, sub_labels)

                marks_per = eq.get('marks_per_subquestion') or (total_q_marks / max(len(subs), 1))

                for idx, sub in enumerate(subs):
                    sub_label = sub.get('subquestion_label', chr(65 + idx))
                    result_desc.append({
                        'question_number': f"{q_num}.{sub_label}",
                        'question_text': sub.get('question_text', f'Q{q_num} {sub_label}'),
                        'model_answer': model_sub_items.get(idx, ''),
                        'student_answer': student_sub_items.get(idx, ''),
                        'keywords': keywords,
                        'max_marks': sub.get('marks') or marks_per,
                        'question_type': 'descriptive',
                        'parent_question': qn,
                        'attempt_required': attempt_req
                    })
            else:
                # Single answer for this question
                q_text = subs[0].get('question_text', f'Question {q_num}') if subs else f'Question {q_num}'
                result_desc.append({
                    'question_number': q_num,
                    'question_text': q_text,
                    'model_answer': model_block,
                    'student_answer': student_block,
                    'keywords': keywords,
                    'max_marks': total_q_marks,
                    'question_type': 'descriptive',
                    'parent_question': qn,
                    'attempt_required': attempt_req
                })

    # MCQs first, then descriptive
    combined = result_mcq + result_desc
    return combined if combined else None


def _parse_multiple_questions(question_text, model_answer, student_answer,
                               keywords, total_marks, paper_structure=None,
                               exam_structure=None):
    """
    Try to parse multiple questions from the provided texts.
    When exam_structure is available, use it for per-question marks and types.
    MCQs are placed first, then descriptive questions.
    Falls back to paper_structure, then to flat marks.
    """
    # ── Structure-guided parsing (preferred when exam_structure exists) ──
    if exam_structure and exam_structure.get('questions'):
        structured = _parse_with_exam_structure(
            model_answer, student_answer, keywords, exam_structure
        )
        if structured:
            return structured

    # ── Fallback: regex-based parsing ────────────────────────────
    # Build a lookup from exam_structure for per-question info
    exam_q_lookup = {}
    if exam_structure and exam_structure.get('questions'):
        for eq in exam_structure['questions']:
            qnum = eq.get('question_number', '')  # e.g. "Q1"
            exam_q_lookup[qnum] = eq

    # Try to split by question markers
    model_qa = file_processor.parse_questions_and_answers(model_answer)
    student_qa = file_processor.parse_questions_and_answers(student_answer)

    # If both have multiple questions, pair them
    if len(model_qa) > 1 and len(student_qa) > 1:
        questions = []
        for i in range(min(len(model_qa), len(student_qa))):
            q_num = model_qa[i].get('question_number', i + 1)
            q_label = f'Q{q_num}'

            # Defaults
            q_marks = 10
            q_text = model_qa[i].get('question_text', f'Question {q_num}')
            q_type = 'descriptive'
            parent_q = ''
            attempt_req = None

            # Use exam_structure for precise marks and type
            if q_label in exam_q_lookup:
                eq = exam_q_lookup[q_label]
                q_type = eq.get('question_type', 'descriptive')
                q_marks = eq.get('marks_per_subquestion') or eq.get('total_marks') or q_marks
                attempt_req = eq.get('attempt_required')
                parent_q = q_label
                # Get question text from subquestions if available
                subs = eq.get('subquestions', [])
                if subs:
                    for s in subs:
                        if s.get('question_text'):
                            q_text = s['question_text']
                            break
            elif paper_structure and q_label in paper_structure:
                struct = paper_structure[q_label]
                if struct.get('marks_per_question'):
                    q_marks = struct['marks_per_question']
                attempt_req = struct.get('attempt_required')
                parent_q = q_label
                sub_qs = struct.get('questions', {})
                if isinstance(sub_qs, dict):
                    sub_keys = list(sub_qs.keys())
                    if sub_keys:
                        first_key = sub_keys[0]
                        if sub_qs.get(first_key):
                            q_text = sub_qs[first_key]
                elif isinstance(sub_qs, list) and sub_qs:
                    idx = min(i, len(sub_qs) - 1)
                    q_text = sub_qs[idx].get('question', q_text) if isinstance(sub_qs[idx], dict) else q_text

            questions.append({
                'question_number': q_num,
                'question_text': q_text,
                'model_answer': model_qa[i].get('answer_text', ''),
                'student_answer': student_qa[i].get('answer_text', ''),
                'keywords': keywords,
                'max_marks': q_marks,
                'question_type': q_type,
                'parent_question': parent_q,
                'attempt_required': attempt_req
            })
        return questions

    # Single question
    return [{
        'question_number': 1,
        'question_text': question_text,
        'model_answer': model_answer,
        'student_answer': student_answer,
        'keywords': keywords,
        'max_marks': total_marks,
        'question_type': 'descriptive',
        'parent_question': '',
        'attempt_required': None
    }]


@app.route('/api/evaluate-manual', methods=['POST'])
def evaluate_manual():
    """
    Evaluate manually entered questions (form-based input with multiple Q&As).

    Accepts form data with numbered questions:
    question_text_1, model_answer_1, student_answer_1, keywords_1, max_marks_1, etc.
    """
    try:
        engine = get_engine()

        student_name = request.form.get('student_name', 'Anonymous')
        subject = request.form.get('subject', '')
        num_questions = int(request.form.get('num_questions', 1))

        questions_data = []
        for i in range(1, num_questions + 1):
            q_text = request.form.get(f'question_text_{i}', f'Question {i}')
            model_ans = request.form.get(f'model_answer_{i}', '')
            student_ans = request.form.get(f'student_answer_{i}', '')
            kw_str = request.form.get(f'keywords_{i}', '')
            max_m = float(request.form.get(f'max_marks_{i}', 10))

            keywords = [k.strip() for k in kw_str.split(',') if k.strip()] if kw_str else []

            if model_ans and student_ans:
                questions_data.append({
                    'question_number': i,
                    'question_text': q_text,
                    'model_answer': model_ans,
                    'student_answer': student_ans,
                    'keywords': keywords,
                    'max_marks': max_m
                })

        if not questions_data:
            return jsonify({'success': False, 'error': 'No valid questions provided'}), 400

        # Run evaluation
        result = engine.evaluate_all_questions(
            questions_data=questions_data,
            student_name=student_name,
            subject=subject
        )

        # Save to database
        evaluation = save_evaluation(result)

        return jsonify({
            'success': True,
            'evaluation_id': evaluation.id,
            'result': result
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/evaluation/<int:evaluation_id>')
def get_evaluation_api(evaluation_id):
    """Get evaluation results as JSON."""
    evaluation = get_evaluation(evaluation_id)
    if not evaluation:
        return jsonify({'success': False, 'error': 'Evaluation not found'}), 404

    return jsonify({
        'success': True,
        'evaluation': evaluation.to_dict()
    })


@app.route('/api/evaluations')
def get_all_evaluations_api():
    """Get all evaluations as JSON."""
    evaluations = get_all_evaluations()
    return jsonify({
        'success': True,
        'evaluations': [e.to_dict() for e in evaluations]
    })


@app.route('/api/export-pdf/<int:evaluation_id>')
def export_pdf(evaluation_id):
    """Export evaluation as PDF and download it."""
    evaluation = get_evaluation(evaluation_id)
    if not evaluation:
        return jsonify({'success': False, 'error': 'Evaluation not found'}), 404

    evaluation_data = evaluation.to_dict()

    # Generate PDF
    pdf_path = pdf_exporter.generate_report(evaluation_data)

    if pdf_path and os.path.exists(pdf_path):
        return send_file(pdf_path, as_attachment=True,
                        download_name=os.path.basename(pdf_path))
    else:
        return jsonify({'success': False, 'error': 'Failed to generate PDF'}), 500


@app.route('/api/evaluation/<int:evaluation_id>', methods=['DELETE'])
def delete_evaluation_api(evaluation_id):
    """Delete an evaluation."""
    success = delete_evaluation(evaluation_id)
    if success:
        return jsonify({'success': True, 'message': 'Evaluation deleted'})
    else:
        return jsonify({'success': False, 'error': 'Evaluation not found'}), 404


# ============================================================
# ERROR HANDLERS
# ============================================================

@app.route('/api/analyze-paper', methods=['POST'])
def analyze_paper():
    """
    Analyze a question paper and return structured data.
    Accepts a file upload (PDF, DOCX, TXT, JPG, PNG).
    """
    try:
        paper_file = request.files.get('question_paper_file')
        if not paper_file or not paper_file.filename:
            return jsonify({'success': False, 'error': 'No question paper file uploaded'}), 400

        if not allowed_file(paper_file.filename):
            return jsonify({'success': False, 'error': 'Unsupported file format'}), 400

        filename = secure_filename(paper_file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f'paper_{filename}')
        paper_file.save(filepath)

        result = question_paper_analyzer.analyze(filepath)

        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/analyze-answer', methods=['POST'])
def analyze_answer():
    """
    Analyze a student answer file and return structured extracted text.
    Accepts a file upload (PDF, DOCX, TXT, JPG, PNG).
    """
    try:
        answer_file = request.files.get('student_answer_file')
        if not answer_file or not answer_file.filename:
            return jsonify({'success': False, 'error': 'No student answer file uploaded'}), 400

        if not allowed_file(answer_file.filename):
            return jsonify({'success': False, 'error': 'Unsupported file format'}), 400

        filename = secure_filename(answer_file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f'answer_{filename}')
        answer_file.save(filepath)

        result = student_answer_analyzer.analyze(filepath)

        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/analyze-model', methods=['POST'])
def analyze_model():
    """
    Analyze a model answer file and return structured extracted text.
    Uses the same analyzer as the student answer for consistent extraction.
    """
    try:
        model_file = request.files.get('model_answer_file')
        if not model_file or not model_file.filename:
            return jsonify({'success': False, 'error': 'No model answer file uploaded'}), 400

        if not allowed_file(model_file.filename):
            return jsonify({'success': False, 'error': 'Unsupported file format'}), 400

        filename = secure_filename(model_file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f'model_{filename}')
        model_file.save(filepath)

        result = student_answer_analyzer.analyze(filepath)

        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/match-attempts', methods=['POST'])
def match_attempts():
    """
    Match student attempted questions against the question paper structure.
    Returns which questions the student attempted, mapped to the paper structure,
    with question text, marks, and attempt rules.
    """
    try:
        paper_structure_str = request.form.get('paper_structure', '')
        answer_structure_str = request.form.get('answer_structure', '')

        if not paper_structure_str or not answer_structure_str:
            return jsonify({'success': False, 'error': 'Both paper structure and answer structure are required'}), 400

        paper_structure = json.loads(paper_structure_str)
        answer_structure = json.loads(answer_structure_str)

        matched = _match_student_attempts(paper_structure, answer_structure)

        return jsonify({'success': True, 'matched': matched})

    except (json.JSONDecodeError, TypeError) as e:
        return jsonify({'success': False, 'error': f'Invalid JSON: {str(e)}'}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _match_student_attempts(paper_structure, answer_structure):
    """
    Match student attempted questions to the paper structure.
    For each question the student attempted (e.g. Q1 A, Q1 B, Q2 A),
    look up the question text and marks from the paper structure.
    """
    import re

    matched_questions = []
    total_marks = 0

    for ans_key, ans_data in answer_structure.items():
        # ans_key is like "Q1", "Q2" etc.
        answers = ans_data.get('answers', {})
        q_num_match = re.match(r'Q\.?\s*(\d+)', ans_key, re.IGNORECASE)
        q_num = q_num_match.group(1) if q_num_match else ans_key.replace('Q', '')
        paper_key = f'Q{q_num}'

        paper_q = paper_structure.get(paper_key, {})
        paper_questions = paper_q.get('questions', {})
        attempt_required = paper_q.get('attempt_required', len(answers))
        marks_per_q = paper_q.get('marks_per_question')
        attempt_rule = paper_q.get('attempt_rule', '')
        q_type = paper_q.get('type', 'subjective')

        sub_attempts = []
        for sub_key, sub_text in answers.items():
            # sub_key is like "A", "B", "C"
            if isinstance(paper_questions, dict):
                question_text = paper_questions.get(sub_key, f'{paper_key} {sub_key}')
            elif isinstance(paper_questions, list):
                # Objective-type: try to find matching question by index
                try:
                    idx = ord(sub_key.upper()) - ord('A')
                    question_text = paper_questions[idx].get('question', f'{paper_key} {sub_key}') if idx < len(paper_questions) and isinstance(paper_questions[idx], dict) else f'{paper_key} {sub_key}'
                except (ValueError, IndexError):
                    question_text = f'{paper_key} {sub_key}'
            else:
                question_text = f'{paper_key} {sub_key}'
            has_content = bool(sub_text and sub_text.strip() and len(sub_text.strip()) > 5)

            sub_attempts.append({
                'sub_label': sub_key,
                'question_text': question_text,
                'attempted': has_content,
                'answer_preview': sub_text[:150] + '...' if len(sub_text) > 150 else sub_text,
                'marks': marks_per_q
            })

        attempted_count = sum(1 for s in sub_attempts if s['attempted'])

        q_marks = marks_per_q * min(attempted_count, attempt_required) if marks_per_q else 0
        total_marks += q_marks

        matched_questions.append({
            'question_key': paper_key,
            'type': q_type,
            'total_subquestions': paper_q.get('total_subquestions', len(answers)),
            'attempt_required': attempt_required,
            'attempted_count': attempted_count,
            'marks_per_question': marks_per_q,
            'max_marks_for_question': q_marks,
            'attempt_rule': attempt_rule,
            'compulsory': paper_q.get('compulsory', True),
            'sub_attempts': sub_attempts
        })

    return {
        'questions': matched_questions,
        'total_attempted': sum(q['attempted_count'] for q in matched_questions),
        'total_marks_possible': total_marks
    }


@app.errorhandler(413)
def too_large(e):
    return jsonify({'success': False, 'error': 'File is too large. Maximum size is 100MB.'}), 413


@app.errorhandler(404)
def not_found(e):
    return render_template('index.html'), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({'success': False, 'error': 'Internal server error'}), 500


# ============================================================
# MAIN ENTRY POINT
# ============================================================

if __name__ == '__main__':
    print("\n" + "="*60)
    print("   AI Answer Evaluation System")
    print("   Starting server at http://127.0.0.1:5000")
    print("="*60 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)
