#!/usr/bin/env bash
# Build script for Render deployment
set -o errexit

# Install system dependencies
apt-get update && apt-get install -y --no-install-recommends \
  tesseract-ocr \
  poppler-utils \
  libgl1-mesa-glx \
  libglib2.0-0 \
  default-jre-headless \
  && rm -rf /var/lib/apt/lists/*

# Upgrade pip and build tools
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

# Download NLTK data
python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab'); nltk.download('stopwords'); nltk.download('wordnet'); nltk.download('averaged_perceptron_tagger')"

# Download spaCy model
python -m spacy download en_core_web_sm

# Create necessary directories
mkdir -p uploads exports database
