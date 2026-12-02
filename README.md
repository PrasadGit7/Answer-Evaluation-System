# AI-Driven Answer Evaluation System

An offline answer-evaluation web application that helps teachers review typed or scanned student answer sheets. It combines natural language processing, OCR, keyword analysis, grammar checks, relevance analysis, and originality checks to produce scores and detailed feedback.

The project includes a Flask backend, a Bootstrap-based frontend, SQLite storage, and PDF report generation.

## Key Features

- Manual entry of questions and model/student answers
- PDF, DOCX, TXT, JPG, JPEG, and PNG file uploads
- Question-paper structure and attempted-question analysis
- Text extraction with OCR support for scanned documents
- Semantic similarity analysis
- Exact and partial keyword matching
- Grammar and writing-quality analysis
- Relevance and plagiarism/originality checks
- Component-wise marks and AI-generated feedback
- Interactive results dashboard with charts
- Evaluation history and PDF report export
- Local SQLite database

## How Evaluation Works

Each answer is assessed across six components:

| Component | Default Weight | Purpose |
|---|---:|---|
| Semantic similarity | 55% | Measures conceptual and meaning-based similarity to the model answer |
| Relevance | 20% | Checks whether the answer responds to the question |
| Keyword matching | 8% | Checks important concepts and terms |
| Grammar | 8% | Measures grammatical correctness |
| Writing quality | 4% | Evaluates readability and structure |
| Plagiarism penalty | 5% | Applies a penalty for high similarity |

The final score is calculated by the scoring engine and scaled to the maximum marks assigned to the question. Scoring weights, thresholds, and grade boundaries can be changed in `backend/config.py`.

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, Flask |
| Database | SQLite, SQLAlchemy, Flask-SQLAlchemy |
| NLP | NLTK, spaCy, scikit-learn, sentence-transformers, textstat |
| Grammar | LanguageTool |
| OCR and files | PyTesseract, EasyOCR, PyMuPDF, pdf2image, PyPDF2, python-docx, Pillow |
| Frontend | HTML, CSS, JavaScript, Bootstrap 5, Bootstrap Icons |
| Charts | Chart.js |
| PDF export | FPDF2 |

## Project Structure

```text
mega_project/
├── backend/
│   ├── app.py                    # Flask routes and API endpoints
│   ├── config.py                 # Scoring weights and configuration
│   ├── database.py               # SQLAlchemy models and database operations
│   ├── evaluation_engine.py      # Main evaluation pipeline
│   ├── file_processor.py         # PDF, DOCX, text, and image extraction
│   ├── ocr_processor.py          # Tesseract and EasyOCR integration
│   ├── question_paper_analyzer.py
│   ├── student_answer_analyzer.py
│   ├── semantic_similarity.py
│   ├── keyword_matcher.py
│   ├── grammar_checker.py
│   ├── writing_quality.py
│   ├── relevance_detector.py
│   ├── plagiarism_checker.py
│   ├── scoring_engine.py
│   ├── feedback_generator.py
│   └── pdf_exporter.py
├── frontend/
│   ├── templates/                # Flask HTML templates
│   └── static/
│       ├── css/style.css
│       ├── js/                   # Upload and dashboard behavior
│       └── vendor/               # Locally bundled icon assets
├── database/evaluator.db         # SQLite database
├── uploads/                      # Uploaded source files
├── exports/                      # Generated PDF reports
├── requirements.txt
├── run.py                        # Application entry point
└── test_scoring.py               # Scoring tests
```

## Requirements

- Python 3.10 or later recommended
- `pip`
- Internet access only for initial package/model downloads
- Java Runtime Environment for LanguageTool grammar checking
- Tesseract OCR for the most reliable local OCR of Windows, PDF, or image inputs

## Installation

Open PowerShell in the project directory and create a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If script execution is disabled in PowerShell, activate with:

```powershell
.venv\Scripts\activate.bat
```

### Download NLP Resources

Some NLP resources may download automatically when first used. You can install the main NLTK resources manually:

```powershell
python -c "import nltk; nltk.download('punkt_tab'); nltk.download('stopwords'); nltk.download('wordnet'); nltk.download('averaged_perceptron_tagger_eng')"
```

spaCy can continue without a separate model for many rule-based operations, depending on the evaluation path and installed dependencies.

### Install Tesseract on Windows

1. Install Tesseract OCR from the official Windows installer.
2. Ensure `tesseract.exe` is available on `PATH`, or configure its location in `backend/ocr_processor.py`.
3. Restart the terminal and verify:

```powershell
tesseract --version
```

Java is optional for basic fallback grammar scoring, but is required for full LanguageTool operation.

## Running the Application

From the project root:

```powershell
python run.py
```

Alternatively:

```powershell
python -m backend.app
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a browser.

The development server restarts automatically after code changes while Flask debug mode is enabled.

## Using the Application

### 1. Manual Evaluation

1. Open **Evaluate**.
2. Select **Manual Input**.
3. Enter the student name and subject.
4. Add the question text, model answer, student answer, keywords, and maximum marks.
5. Add more questions if needed.
6. Click **Run AI Evaluation**.
7. Open the generated dashboard to review marks, charts, and feedback.

### 2. File-Based Evaluation

1. Open **Evaluate**.
2. Select **File Upload**.
3. Upload a question paper, model answer sheet, and student answer sheet.
4. Review extracted text or question structure where available.
5. Enter keywords and total marks.
6. Click **Upload & Evaluate**.

Supported source formats: PDF, DOCX, TXT, JPG, JPEG, and PNG.

### 3. Review Results

The dashboard displays:

- Overall and question-level scores
- Marks per question
- Score distribution
- Writing analysis
- Component scores
- Detailed answer feedback
- Exportable PDF reports

### 4. Evaluation History

Open **History** to view, open, or delete previous evaluations. Database records are stored in `database/evaluator.db`.

## Main Web Routes

| Route | Method | Description |
|---|---|---|
| `/` | GET | Home page |
| `/upload` | GET | Evaluation form |
| `/dashboard/<evaluation_id>` | GET | Evaluation dashboard |
| `/history` | GET | Evaluation history |
| `/api/evaluate-manual` | POST | Evaluate manually entered answers |
| `/api/evaluate` | POST | Evaluate submitted text or files |
| `/api/evaluation/<evaluation_id>` | GET | Return one evaluation as JSON |
| `/api/evaluations` | GET | Return evaluation history |
| `/api/export-pdf/<evaluation_id>` | GET | Generate or download a PDF report |
| `/api/evaluation/<evaluation_id>` | DELETE | Delete an evaluation |
| `/api/analyze-paper` | POST | Analyze a question paper |
| `/api/analyze-answer` | POST | Extract text from a student answer |
| `/api/analyze-model` | POST | Extract text from a model answer |
| `/api/match-attempts` | POST | Match student sub-questions to attempts |

## Configuration

The following settings are in `backend/config.py`:

- `SCORING_WEIGHTS`
- `RELEVANCE_THRESHOLD`
- `CONCEPTUAL_MIN_FOR_LANGUAGE_CREDIT`
- `PLAGIARISM_THRESHOLD`
- `MAX_GRAMMAR_ERRORS`
- `MIN_ANSWER_LENGTH`
- `GRADE_BOUNDARIES`
- `MAX_CONTENT_LENGTH`
- `ALLOWED_EXTENSIONS`

The upload and export locations are also defined in this file.

## Testing

Run the available scoring tests from the project root:

```powershell
python test_scoring.py
```

For a quick smoke test, start the server and open the home, upload, and history pages.

## Troubleshooting

### Port 5000 is already in use

Stop the process using port 5000 or change the port and host in `run.py` and `backend/app.py`.

### PDF or image text is not extracted

- Confirm Tesseract is installed and on `PATH`.
- Confirm the source is readable and not too low resolution.
- Try a clearer scan or a higher-resolution image.
- Confirm `easyocr`, `PyMuPDF`, and `pdf2image` are installed.

### Grammar analysis is unavailable

Install a Java Runtime Environment and verify Java is on `PATH`:

```powershell
java -version
```

LanguageTool may require its server or model resources when it is first initialized.

### Missing Python package

Reactivate the virtual environment and reinstall dependencies:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Academic Use

This project is suitable for an academic final-year or mini-project submission. Automated scores should assist, rather than replace, human evaluation, especially for handwritten, subjective, or context-heavy answers.

## License

No explicit license has been included in this repository. Add a license file before distributing or publishing the project publicly.
