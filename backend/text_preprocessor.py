"""
Text Preprocessing Module for the AI Answer Evaluation System.

This module handles all text cleaning and preprocessing operations
before the text is passed to evaluation algorithms.

Preprocessing steps:
1. Convert to lowercase
2. Remove punctuation
3. Remove stopwords
4. Tokenization
5. Lemmatization
6. Sentence segmentation

Libraries used: NLTK, spaCy
"""

import re
import string
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize, sent_tokenize
from nltk.stem import WordNetLemmatizer

# Download required NLTK data (run once)
try:
    nltk.data.find('tokenizers/punkt_tab')
except LookupError:
    nltk.download('punkt_tab', quiet=True)

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords', quiet=True)

try:
    nltk.data.find('corpora/wordnet')
except LookupError:
    nltk.download('wordnet', quiet=True)

try:
    nltk.data.find('taggers/averaged_perceptron_tagger_eng')
except LookupError:
    nltk.download('averaged_perceptron_tagger_eng', quiet=True)


class TextPreprocessor:
    """
    Handles all text preprocessing operations.
    Provides methods for cleaning, tokenizing, and normalizing text.
    """

    def __init__(self):
        """Initialize the preprocessor with NLTK tools."""
        self.lemmatizer = WordNetLemmatizer()
        self.stop_words = set(stopwords.words('english'))
        # Keep some important words that might be stopwords
        self.keep_words = {'not', 'no', 'nor', 'neither', 'never', 'none'}
        self.stop_words -= self.keep_words

    def clean_text(self, text):
        """
        Basic text cleaning: remove extra whitespace, special characters, etc.

        Args:
            text: Raw text string

        Returns:
            Cleaned text string
        """
        if not text or not isinstance(text, str):
            return ""

        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s.,!?;:\'-]', '', text)

        # Remove leading/trailing whitespace
        text = text.strip()

        return text

    def to_lowercase(self, text):
        """Convert text to lowercase."""
        return text.lower() if text else ""

    def remove_punctuation(self, text):
        """Remove all punctuation from text."""
        if not text:
            return ""
        # Create translation table to remove punctuation
        translator = str.maketrans('', '', string.punctuation)
        return text.translate(translator)

    def tokenize(self, text):
        """
        Split text into individual word tokens.

        Args:
            text: Input text string

        Returns:
            List of word tokens
        """
        if not text:
            return []
        return word_tokenize(text)

    def segment_sentences(self, text):
        """
        Split text into sentences.

        Args:
            text: Input text string

        Returns:
            List of sentence strings
        """
        if not text:
            return []
        return sent_tokenize(text)

    def remove_stopwords(self, tokens):
        """
        Remove common stopwords from token list.

        Args:
            tokens: List of word tokens

        Returns:
            Filtered list of tokens without stopwords
        """
        if not tokens:
            return []
        return [token for token in tokens if token.lower() not in self.stop_words]

    def lemmatize(self, tokens):
        """
        Reduce words to their base/dictionary form (lemma).
        Example: 'running' -> 'run', 'better' -> 'good'

        Args:
            tokens: List of word tokens

        Returns:
            List of lemmatized tokens
        """
        if not tokens:
            return []
        return [self.lemmatizer.lemmatize(token) for token in tokens]

    def preprocess(self, text, remove_stops=True):
        """
        Full preprocessing pipeline.
        Applies all preprocessing steps in sequence.

        Args:
            text: Raw input text
            remove_stops: Whether to remove stopwords (default: True)

        Returns:
            Dictionary with processed text at various stages
        """
        if not text or not isinstance(text, str):
            return {
                'original': text or '',
                'cleaned': '',
                'lowercase': '',
                'tokens': [],
                'tokens_no_stopwords': [],
                'lemmatized_tokens': [],
                'sentences': [],
                'processed_text': ''
            }

        # Step 1: Clean the text
        cleaned = self.clean_text(text)

        # Step 2: Convert to lowercase
        lowercase = self.to_lowercase(cleaned)

        # Step 3: Segment into sentences (before removing punctuation)
        sentences = self.segment_sentences(cleaned)

        # Step 4: Remove punctuation
        no_punct = self.remove_punctuation(lowercase)

        # Step 5: Tokenize
        tokens = self.tokenize(no_punct)

        # Step 6: Remove stopwords
        if remove_stops:
            filtered_tokens = self.remove_stopwords(tokens)
        else:
            filtered_tokens = tokens

        # Step 7: Lemmatize
        lemmatized = self.lemmatize(filtered_tokens)

        # Reconstruct processed text from lemmatized tokens
        processed_text = ' '.join(lemmatized)

        return {
            'original': text,
            'cleaned': cleaned,
            'lowercase': lowercase,
            'tokens': tokens,
            'tokens_no_stopwords': filtered_tokens,
            'lemmatized_tokens': lemmatized,
            'sentences': sentences,
            'processed_text': processed_text
        }

    def get_word_count(self, text):
        """Count the number of words in text."""
        if not text:
            return 0
        tokens = self.tokenize(text)
        return len(tokens)

    def get_unique_words(self, text):
        """Get set of unique words in text (lowercased)."""
        if not text:
            return set()
        tokens = self.tokenize(self.to_lowercase(text))
        return set(tokens)

    def get_vocabulary_diversity(self, text):
        """
        Calculate vocabulary diversity (type-token ratio).
        Higher ratio = more diverse vocabulary.

        Returns:
            Float between 0 and 1
        """
        if not text:
            return 0.0
        tokens = self.tokenize(self.to_lowercase(text))
        if len(tokens) == 0:
            return 0.0
        unique = set(tokens)
        return len(unique) / len(tokens)
