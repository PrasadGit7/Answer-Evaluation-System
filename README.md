Q1
 ├─ Total Subquestions: 3
 ├─ Attempt Required: 2
 ├─ Marks per Question: 6
 ├─ A  question text
 ├─ B  question text
 └─ C  question text# AI-Driven Answer Evaluation System

## 🎓 Overview

An AI-powered system that automatically evaluates student answer sheets using **Natural Language Processing (NLP)** and **Machine Learning algorithms** — all running locally without external AI APIs.

The system analyzes answers across **6 evaluation dimensions**:
- **Semantic Similarity** — TF-IDF vectorization + cosine similarity
- **Keyword Matching** — Exact, lemmatized, and partial matching
- **Grammar Analysis** — LanguageTool with rule-based fallback
- **Writing Quality** — Flesch readability, vocabulary diversity
- **Relevance Detection** — Question-answer topic alignment
- **Plagiarism Detection** — N-gram, SequenceMatcher, Jaccard similarity

---

## 🛠️ Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python, Flask |
| Database | SQLite + SQLAlchemy |
| NLP | NLTK, spaCy, scikit-learn, textstat |
| Grammar | language_tool_python |
| OCR | Tesseract (pytesseract) |
| Frontend | HTML, CSS, JavaScript, Bootstrap 5 |
| Charts | Chart.js |
| PDF Export | fpdf2 |

---

## 📁 Project Structure

```
mega_project/
├── backend/
│   ├── app.py                  # Main Flask application & API routes
│   ├── config.py               # Configuration & scoring weights
│   ├── database.py             # SQLAlchemy models & DB operations
│   ├── evaluation_engine.py    # Main orchestrator (full evaluation pipeline)
│   ├── text_preprocessor.py    # Text cleaning & preprocessing
│   ├── file_processor.py       # File upload & text extraction
│   ├── ocr_processor.py        # Tesseract OCR for images
│   ├── semantic_similarity.py  # TF-IDF + Cosine Similarity
│   ├── keyword_matcher.py      # Keyword matching system
│   ├── grammar_checker.py      # Grammar analysis
│   ├── writing_quality.py      # Writing quality metrics
│   ├── relevance_detector.py   # Answer relevance detection
│   ├── plagiarism_checker.py   # Plagiarism/similarity detection
│   ├── scoring_engine.py       # Final score computation
│   ├── feedback_generator.py   # AI-generated feedback
│   └── pdf_exporter.py         # PDF report generation
├── frontend/
│   ├── templates/
│   │   ├── base.html           # Base template
│   │   ├── index.html          # Landing page
│   │   ├── upload.html         # Upload interface
│   │   ├── dashboard.html      # Results dashboard
│   │   └── history.html        # Evaluation history
│   └── static/
│       ├── css/style.css       # Premium dark-mode CSS
│       └── js/
│           ├── upload.js       # Upload page logic
│           └── dashboard.js    # Dashboard charts & logic
├── uploads/                    # Uploaded files (auto-created)
├── exports/                    # Generated PDFs (auto-created)
├── database/                   # SQLite database (auto-created)
├── requirements.txt            # Python dependencies
└── README.md                   # This file
```

---

## 🚀 Setup & Installation

### Prerequisites
- **Python 3.8+** installed
- **pip** (Python package manager)
- **Java** (for LanguageTool grammar checking — optional)

### Step 1: Install Python Dependencies

```bash
cd mega_project
pip install -r requirements.txt
```

### Step 2: Download NLTK Data (auto-downloads on first run)

```bash
python -c "import nltk; nltk.download('punkt_tab'); nltk.download('stopwords'); nltk.download('wordnet'); nltk.download('averaged_perceptron_tagger_eng')"
```

### Step 3: (Optional) Install Tesseract OCR
Only needed if you want to process image/scanned answer sheets:
- **Windows**: Download from https://github.com/tesseract-ocr/tesseract/wiki
- **Linux**: `sudo apt install tesseract-ocr`
- **Mac**: `brew install tesseract`

### Step 4: Run the Application

```bash
python -m backend.app
```

The app will start at **http://127.0.0.1:5000**

---

## 📋 Usage Guide

### Manual Input Mode
1. Go to **http://127.0.0.1:5000/upload**
2. Enter student name and subject
3. For each question, provide:
   - Question text
   - Model (expected) answer
   - Student's answer
   - Keywords (optional, comma-separated)
   - Max marks
4. Click **"Run AI Evaluation"**
5. View results on the dashboard

### File Upload Mode
1. Switch to **"File Upload"** tab
2. Upload model answer file (PDF, DOCX, TXT, or image)
3. Upload student answer file
4. Click **"Upload & Evaluate"**

### Demo Mode
Click **"Load Demo Data"** to auto-fill sample Biology questions for quick testing.

---

## 📊 Scoring Formula

```
Final Score = 0.40 × Semantic Similarity
            + 0.20 × Keyword Match
            + 0.15 × Grammar Score
            + 0.10 × Writing Quality
            + 0.10 × Relevance Score
            + 0.05 × (1 - Plagiarism Score)
```

Weights are configurable in `backend/config.py`.

---

## 📈 Features

- ✅ **6 NLP Evaluation Modules** — comprehensive answer analysis
- ✅ **Multiple File Format Support** — PDF, DOCX, TXT, JPG, PNG
- ✅ **OCR Support** — Tesseract for handwritten/scanned papers
- ✅ **4 Interactive Charts** — Bar, Doughnut, Radar, Horizontal Bar
- ✅ **AI Feedback Generation** — constructive feedback without external APIs
- ✅ **PDF Export** — downloadable evaluation reports
- ✅ **Batch Evaluation** — evaluate multiple questions at once
- ✅ **Evaluation History** — view past evaluations
- ✅ **Premium Dark Mode UI** — glassmorphism design with animations
- ✅ **Demo Data** — one-click testing with sample questions
- ✅ **100% Offline** — no external API calls

---

## 🔧 Configuration

Edit `backend/config.py` to customize:
- Scoring weights
- Grade boundaries
- Relevance threshold
- Plagiarism threshold
- File size limits
- Grammar error tolerance

---

## 📜 License

This project is developed as a **final-year mega project** for academic purposes.
