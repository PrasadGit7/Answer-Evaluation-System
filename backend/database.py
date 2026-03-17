"""
Database models and operations for the AI Answer Evaluation System.
Uses SQLAlchemy ORM with SQLite database.
Stores evaluation records, questions, and results.
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

# Initialize SQLAlchemy instance
db = SQLAlchemy()


class Evaluation(db.Model):
    """
    Represents a single evaluation session.
    One evaluation can contain multiple questions.
    """
    __tablename__ = 'evaluations'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_name = db.Column(db.String(200), nullable=False, default='Anonymous')
    subject = db.Column(db.String(200), nullable=True)
    total_marks = db.Column(db.Float, nullable=True)
    max_marks = db.Column(db.Float, nullable=True)
    percentage = db.Column(db.Float, nullable=True)
    grade = db.Column(db.String(5), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pending')  # pending, completed, error

    # Relationship: one evaluation has many question results
    questions = db.relationship('QuestionResult', backref='evaluation',
                                lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        """Convert evaluation to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'student_name': self.student_name,
            'subject': self.subject,
            'total_marks': self.total_marks,
            'max_marks': self.max_marks,
            'percentage': round(self.percentage, 2) if self.percentage else 0,
            'grade': self.grade,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'status': self.status,
            'questions': [q.to_dict() for q in self.questions]
        }


class QuestionResult(db.Model):
    """
    Stores the evaluation result for a single question.
    Contains all individual scores and the final computed score.
    """
    __tablename__ = 'question_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey('evaluations.id'), nullable=False)
    question_number = db.Column(db.Integer, nullable=False)
    question_text = db.Column(db.Text, nullable=True)
    model_answer = db.Column(db.Text, nullable=True)
    student_answer = db.Column(db.Text, nullable=True)
    keywords = db.Column(db.Text, nullable=True)  # JSON string of keywords

    # Individual scores (0-100 scale)
    semantic_score = db.Column(db.Float, default=0)
    keyword_score = db.Column(db.Float, default=0)
    grammar_score = db.Column(db.Float, default=0)
    writing_quality_score = db.Column(db.Float, default=0)
    relevance_score = db.Column(db.Float, default=0)
    plagiarism_score = db.Column(db.Float, default=0)

    # Final computed score
    final_score = db.Column(db.Float, default=0)
    max_marks = db.Column(db.Float, default=10)
    obtained_marks = db.Column(db.Float, default=0)

    # Question type: 'descriptive' or 'objective'
    question_type = db.Column(db.String(20), default='descriptive')

    # Feedback
    feedback = db.Column(db.Text, nullable=True)

    # Detailed metrics stored as JSON
    detailed_metrics = db.Column(db.Text, nullable=True)

    def to_dict(self):
        """Convert question result to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'question_number': self.question_number,
            'question_text': self.question_text,
            'model_answer': self.model_answer,
            'student_answer': self.student_answer,
            'keywords': json.loads(self.keywords) if self.keywords else [],
            'semantic_score': round(self.semantic_score, 2),
            'keyword_score': round(self.keyword_score, 2),
            'grammar_score': round(self.grammar_score, 2),
            'writing_quality_score': round(self.writing_quality_score, 2),
            'relevance_score': round(self.relevance_score, 2),
            'plagiarism_score': round(self.plagiarism_score, 2),
            'final_score': round(self.final_score, 2),
            'max_marks': self.max_marks,
            'obtained_marks': round(self.obtained_marks, 2),
            'question_type': self.question_type or 'descriptive',
            'feedback': self.feedback,
            'detailed_metrics': json.loads(self.detailed_metrics) if self.detailed_metrics else {}
        }


def init_db(app):
    """
    Initialize the database with the Flask app.
    Creates all tables if they don't exist.
    """
    db.init_app(app)
    with app.app_context():
        db.create_all()
    return db


def save_evaluation(evaluation_data):
    """
    Save a complete evaluation with all question results to the database.

    Args:
        evaluation_data: dict containing evaluation info and question results

    Returns:
        The created Evaluation object
    """
    # Create the evaluation record
    evaluation = Evaluation(
        student_name=evaluation_data.get('student_name', 'Anonymous'),
        subject=evaluation_data.get('subject', ''),
        total_marks=evaluation_data.get('total_marks', 0),
        max_marks=evaluation_data.get('max_marks', 0),
        percentage=evaluation_data.get('percentage', 0),
        grade=evaluation_data.get('grade', 'F'),
        status='completed'
    )
    db.session.add(evaluation)
    db.session.flush()  # Get the evaluation ID

    # Save each question result
    for q_data in evaluation_data.get('questions', []):
        question = QuestionResult(
            evaluation_id=evaluation.id,
            question_number=q_data.get('question_number', 0),
            question_text=q_data.get('question_text', ''),
            model_answer=q_data.get('model_answer', ''),
            student_answer=q_data.get('student_answer', ''),
            keywords=json.dumps(q_data.get('keywords', [])),
            semantic_score=q_data.get('semantic_score', 0),
            keyword_score=q_data.get('keyword_score', 0),
            grammar_score=q_data.get('grammar_score', 0),
            writing_quality_score=q_data.get('writing_quality_score', 0),
            relevance_score=q_data.get('relevance_score', 0),
            plagiarism_score=q_data.get('plagiarism_score', 0),
            final_score=q_data.get('final_score', 0),
            max_marks=q_data.get('max_marks', 10),
            obtained_marks=q_data.get('obtained_marks', 0),
            question_type=q_data.get('question_type', 'descriptive'),
            feedback=q_data.get('feedback', ''),
            detailed_metrics=json.dumps(q_data.get('detailed_metrics', {}))
        )
        db.session.add(question)

    db.session.commit()
    return evaluation


def get_evaluation(evaluation_id):
    """Retrieve a single evaluation by ID."""
    return Evaluation.query.get(evaluation_id)


def get_all_evaluations():
    """Retrieve all evaluations, ordered by most recent first."""
    return Evaluation.query.order_by(Evaluation.created_at.desc()).all()


def delete_evaluation(evaluation_id):
    """Delete an evaluation and all its question results."""
    evaluation = Evaluation.query.get(evaluation_id)
    if evaluation:
        db.session.delete(evaluation)
        db.session.commit()
        return True
    return False
