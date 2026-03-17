"""
Configuration settings for the AI Answer Evaluation System.
Contains all configurable parameters including scoring weights,
thresholds, and application settings.
"""

import os

# ============================================================
# APPLICATION SETTINGS
# ============================================================

# Base directory of the project
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Upload folder for storing uploaded files
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')

# Export folder for generated PDF reports
EXPORT_FOLDER = os.path.join(BASE_DIR, 'exports')

# Database URI (SQLite)
DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'database', 'evaluator.db')

# Secret key for Flask sessions
SECRET_KEY = os.environ.get('SECRET_KEY', 'ai-answer-evaluator-secret-key-2024')

# Maximum file upload size (100 MB) - supports large scanned PDFs (~50 pages)
MAX_CONTENT_LENGTH = 100 * 1024 * 1024

# Allowed file extensions
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt', 'jpg', 'jpeg', 'png'}

# ============================================================
# SCORING WEIGHTS
# ============================================================
# These weights determine how much each evaluation component
# contributes to the final score. They must sum to 1.0.

SCORING_WEIGHTS = {
    'semantic_similarity': 0.55,   # Conceptual understanding & semantic meaning
    'keyword_matching': 0.08,      # Low priority; keywords alone should not dominate score
    'grammar': 0.08,               # Grammar correctness
    'writing_quality': 0.04,       # Readability and writing quality
    'relevance': 0.20,             # Strong focus on answering the actual question
    'plagiarism_penalty': 0.05     # Penalty for potential plagiarism
}

# ============================================================
# EVALUATION THRESHOLDS
# ============================================================

# Relevance: if similarity between question and answer is below this,
# the answer is considered partially irrelevant
RELEVANCE_THRESHOLD = 0.3

# If conceptual score (semantic similarity) is below this percentage,
# grammar/writing/originality do not contribute to marks.
CONCEPTUAL_MIN_FOR_LANGUAGE_CREDIT = 30

# Plagiarism: if similarity between student answers is above this,
# it's flagged as potentially plagiarized
PLAGIARISM_THRESHOLD = 0.85

# Grammar: maximum grammar errors before significant mark deduction
MAX_GRAMMAR_ERRORS = 10

# Minimum answer length (in words) to be considered valid
MIN_ANSWER_LENGTH = 5

# ============================================================
# GRADE BOUNDARIES
# ============================================================

GRADE_BOUNDARIES = {
    'A+': 90,
    'A': 80,
    'B+': 70,
    'B': 60,
    'C+': 50,
    'C': 40,
    'D': 33,
    'F': 0
}

# ============================================================
# READABILITY SCORE MAPPING
# ============================================================
# Maps Flesch Reading Ease scores to quality levels

READABILITY_LEVELS = {
    (90, 100): 'Very Easy',
    (80, 89): 'Easy',
    (70, 79): 'Fairly Easy',
    (60, 69): 'Standard',
    (50, 59): 'Fairly Difficult',
    (30, 49): 'Difficult',
    (0, 29): 'Very Difficult'
}
