"""
Writing Quality Analyzer Module for the AI Answer Evaluation System.

Evaluates the writing quality of student answers using readability metrics.

Metrics used:
1. Flesch Reading Ease - measures how easy the text is to read
2. Average Sentence Length - longer sentences can be harder to understand
3. Vocabulary Diversity - ratio of unique words to total words
4. Text Length Adequacy - whether the answer is sufficient in length

Library: textstat
"""

try:
    import textstat
    TEXTSTAT_AVAILABLE = True
except ImportError:
    TEXTSTAT_AVAILABLE = False

from backend.text_preprocessor import TextPreprocessor


class WritingQualityAnalyzer:
    """
    Analyzes writing quality using readability metrics and text statistics.
    Produces a composite writing quality score.
    """

    def __init__(self):
        """Initialize writing quality analyzer."""
        self.preprocessor = TextPreprocessor()

    def analyze(self, text, expected_length=None, max_marks=100):
        """
        Perform comprehensive writing quality analysis.

        Args:
            text: Student answer text
            expected_length: Expected answer length in words (optional)
            max_marks: Maximum writing quality score

        Returns:
            Dictionary containing all writing quality metrics and final score
        """
        if not text or not text.strip():
            return {
                'score': 0,
                'flesch_reading_ease': 0,
                'avg_sentence_length': 0,
                'vocabulary_diversity': 0,
                'word_count': 0,
                'sentence_count': 0,
                'readability_level': 'N/A',
                'length_adequacy': 0,
                'details': 'No text provided for analysis'
            }

        # Calculate individual metrics
        word_count = self.preprocessor.get_word_count(text)
        sentences = self.preprocessor.segment_sentences(text)
        sentence_count = len(sentences)
        vocab_diversity = self.preprocessor.get_vocabulary_diversity(text)

        # Flesch Reading Ease
        flesch_score = self._get_flesch_score(text)

        # Average sentence length
        avg_sentence_length = word_count / max(sentence_count, 1)

        # Readability level interpretation
        readability_level = self._interpret_readability(flesch_score)

        # Length adequacy score (0-100)
        length_adequacy = self._calculate_length_adequacy(word_count, expected_length)

        # Calculate composite writing quality score
        score = self._calculate_composite_score(
            flesch_score=flesch_score,
            vocab_diversity=vocab_diversity,
            avg_sentence_length=avg_sentence_length,
            word_count=word_count,
            length_adequacy=length_adequacy,
            max_marks=max_marks
        )

        return {
            'score': round(score, 2),
            'flesch_reading_ease': round(flesch_score, 2),
            'avg_sentence_length': round(avg_sentence_length, 2),
            'vocabulary_diversity': round(vocab_diversity, 4),
            'word_count': word_count,
            'sentence_count': sentence_count,
            'readability_level': readability_level,
            'length_adequacy': round(length_adequacy, 2),
            'details': self._generate_details(flesch_score, vocab_diversity, avg_sentence_length)
        }

    def _get_flesch_score(self, text):
        """
        Calculate Flesch Reading Ease score.

        Score interpretation:
        - 90-100: Very Easy (5th grade)
        - 80-89: Easy (6th grade)
        - 70-79: Fairly Easy (7th grade)
        - 60-69: Standard (8th-9th grade)
        - 50-59: Fairly Difficult (10th-12th grade)
        - 30-49: Difficult (College level)
        - 0-29: Very Difficult (Graduate level)

        Args:
            text: Input text

        Returns:
            Flesch Reading Ease score (0-100)
        """
        if TEXTSTAT_AVAILABLE:
            try:
                score = textstat.flesch_reading_ease(text)
                # Clamp between 0 and 100
                return max(0, min(100, score))
            except Exception:
                return 50.0  # Default to standard
        else:
            # Simple approximation if textstat is not available
            return self._approximate_flesch(text)

    def _approximate_flesch(self, text):
        """
        Approximate Flesch Reading Ease without textstat library.
        Formula: 206.835 - 1.015 * (total_words / total_sentences) - 84.6 * (total_syllables / total_words)
        """
        words = text.split()
        sentences = self.preprocessor.segment_sentences(text)
        total_words = len(words)
        total_sentences = max(len(sentences), 1)

        # Simple syllable estimation
        total_syllables = sum(self._count_syllables(word) for word in words)

        if total_words == 0:
            return 0

        score = 206.835 - 1.015 * (total_words / total_sentences) - 84.6 * (total_syllables / total_words)
        return max(0, min(100, score))

    def _count_syllables(self, word):
        """Estimate number of syllables in a word."""
        word = word.lower().strip()
        if len(word) <= 3:
            return 1

        # Count vowel groups
        syllables = 0
        vowels = 'aeiou'
        prev_vowel = False

        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_vowel:
                syllables += 1
            prev_vowel = is_vowel

        # Adjust for silent 'e'
        if word.endswith('e'):
            syllables -= 1

        return max(syllables, 1)

    def _interpret_readability(self, flesch_score):
        """Convert Flesch score to readability level."""
        if flesch_score >= 90:
            return 'Very Easy'
        elif flesch_score >= 80:
            return 'Easy'
        elif flesch_score >= 70:
            return 'Fairly Easy'
        elif flesch_score >= 60:
            return 'Standard'
        elif flesch_score >= 50:
            return 'Fairly Difficult'
        elif flesch_score >= 30:
            return 'Difficult'
        else:
            return 'Very Difficult'

    def _calculate_length_adequacy(self, word_count, expected_length=None):
        """
        Calculate how adequate the answer length is.

        Args:
            word_count: Actual word count
            expected_length: Expected word count (if provided)

        Returns:
            Length adequacy score (0-100)
        """
        if expected_length and expected_length > 0:
            ratio = word_count / expected_length
            if ratio >= 0.8 and ratio <= 1.5:
                return 100  # Within acceptable range
            elif ratio < 0.8:
                return (ratio / 0.8) * 100  # Too short
            else:
                return max(0, 100 - (ratio - 1.5) * 20)  # Too long
        else:
            # No expected length: score based on absolute word count
            if word_count < 5:
                return 10
            elif word_count < 20:
                return 50
            elif word_count < 50:
                return 70
            elif word_count < 200:
                return 90
            else:
                return 100

    def _calculate_composite_score(self, flesch_score, vocab_diversity,
                                    avg_sentence_length, word_count,
                                    length_adequacy, max_marks):
        """
        Calculate composite writing quality score from individual metrics.

        Weights:
        - Readability (Flesch): 30%
        - Vocabulary Diversity: 25%
        - Sentence Structure: 20%
        - Length Adequacy: 25%
        """
        # Normalize vocabulary diversity (0-1) to 0-100
        vocab_score = vocab_diversity * 100

        # Sentence length score: optimal is 15-20 words per sentence
        if avg_sentence_length < 5:
            sentence_score = 40  # Too short
        elif avg_sentence_length <= 25:
            sentence_score = 100  # Good range
        elif avg_sentence_length <= 35:
            sentence_score = 70  # Slightly long
        else:
            sentence_score = 40  # Very long sentences

        # Composite score with weights
        composite = (
            0.30 * flesch_score +
            0.25 * vocab_score +
            0.20 * sentence_score +
            0.25 * length_adequacy
        )

        # Scale to max marks
        return (composite / 100) * max_marks

    def _generate_details(self, flesch_score, vocab_diversity, avg_sentence_length):
        """Generate human-readable analysis details."""
        details = []

        if flesch_score >= 60:
            details.append('Text readability is good.')
        elif flesch_score >= 30:
            details.append('Text readability could be improved. Try using simpler words.')
        else:
            details.append('Text is very difficult to read. Simplify your language.')

        if vocab_diversity >= 0.6:
            details.append('Good vocabulary diversity.')
        elif vocab_diversity >= 0.4:
            details.append('Average vocabulary diversity. Try using more varied words.')
        else:
            details.append('Low vocabulary diversity. Too many repeated words.')

        if 10 <= avg_sentence_length <= 25:
            details.append('Good sentence length.')
        elif avg_sentence_length < 10:
            details.append('Sentences are too short. Elaborate more.')
        else:
            details.append('Sentences are too long. Break them into shorter sentences.')

        return ' '.join(details)
