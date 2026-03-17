"""
Grammar Checker Module for the AI Answer Evaluation System.

Analyzes grammar correctness of student answers.
Uses language_tool_python (wrapper for LanguageTool) when available,
falls back to rule-based checking otherwise.

Process:
1. Analyze text for grammar errors
2. Count and categorize errors
3. Calculate grammar score based on error density
"""

import re

# Try importing language_tool_python
try:
    import language_tool_python
    LANGUAGE_TOOL_AVAILABLE = True
except ImportError:
    LANGUAGE_TOOL_AVAILABLE = False


class GrammarChecker:
    """
    Checks grammar correctness and calculates grammar score.
    Uses LanguageTool when available, otherwise uses rule-based checking.
    """

    def __init__(self):
        """Initialize grammar checker."""
        self.tool = None
        if LANGUAGE_TOOL_AVAILABLE:
            try:
                # Initialize LanguageTool for English
                self.tool = language_tool_python.LanguageTool('en-US')
            except Exception:
                self.tool = None

    def check_grammar(self, text, max_marks=100):
        """
        Check grammar of the given text and return a grammar score.

        Args:
            text: Text to check
            max_marks: Maximum grammar score

        Returns:
            Dictionary containing:
            - score: Grammar score (0-100)
            - error_count: Number of errors found
            - errors: List of error details
            - error_density: Errors per 100 words
        """
        if not text or not text.strip():
            return {
                'score': 0,
                'error_count': 0,
                'errors': [],
                'error_density': 0,
                'suggestions': []
            }

        if self.tool:
            return self._check_with_language_tool(text, max_marks)
        else:
            return self._check_with_rules(text, max_marks)

    def _check_with_language_tool(self, text, max_marks):
        """
        Check grammar using LanguageTool library.

        Args:
            text: Input text
            max_marks: Maximum score

        Returns:
            Grammar analysis results
        """
        try:
            matches = self.tool.check(text)

            errors = []
            for match in matches:
                errors.append({
                    'message': match.message,
                    'context': match.context,
                    'offset': match.offset,
                    'length': match.errorLength,
                    'category': match.category,
                    'rule_id': match.ruleId,
                    'replacements': match.replacements[:3] if match.replacements else []
                })

            # Calculate word count
            word_count = len(text.split())
            error_count = len(errors)

            # Calculate error density (errors per 100 words)
            error_density = (error_count / max(word_count, 1)) * 100

            # Calculate score: start from max and deduct for errors
            # Each error reduces score proportionally
            if word_count > 0:
                # Deduct based on error density, not raw count
                deduction = min(error_density * 5, 100)  # 5 points per error per 100 words
                score = max(0, max_marks - deduction)
            else:
                score = 0

            return {
                'score': round(score, 2),
                'error_count': error_count,
                'errors': errors[:20],  # Limit to 20 errors for display
                'error_density': round(error_density, 2),
                'suggestions': [e['replacements'] for e in errors[:5]],
                'method': 'LanguageTool'
            }

        except Exception as e:
            return self._check_with_rules(text, max_marks)

    def _check_with_rules(self, text, max_marks):
        """
        Fallback rule-based grammar checking when LanguageTool is unavailable.
        Uses regex patterns to detect common grammar mistakes.

        Args:
            text: Input text
            max_marks: Maximum score

        Returns:
            Grammar analysis results
        """
        errors = []
        word_count = len(text.split())

        # Rule 1: Double spaces
        double_spaces = len(re.findall(r'  +', text))
        if double_spaces:
            errors.append({
                'message': f'Found {double_spaces} instance(s) of double/extra spaces',
                'category': 'Whitespace',
                'count': double_spaces
            })

        # Rule 2: Missing capitalization after period
        missing_caps = len(re.findall(r'\.\s+[a-z]', text))
        if missing_caps:
            errors.append({
                'message': f'Found {missing_caps} sentence(s) without capitalization',
                'category': 'Capitalization',
                'count': missing_caps
            })

        # Rule 3: Common grammar mistakes
        common_errors = [
            (r'\b(their|there|they\'re)\b', 'Potential their/there/they\'re confusion'),
            (r'\b(your|you\'re)\b', 'Potential your/you\'re confusion'),
            (r'\b(its|it\'s)\b', 'Potential its/it\'s confusion'),
            (r'\b(affect|effect)\b', 'Potential affect/effect confusion'),
            (r'\ba\s+[aeiou]', 'Possible "a" should be "an" before vowel'),
            (r'\ban\s+[bcdfghjklmnpqrstvwxyz]', 'Possible "an" should be "a" before consonant'),
        ]

        # Note: These are potential issues, not definitive errors
        # We count them lightly in scoring
        potential_issues = 0
        for pattern, message in common_errors:
            count = len(re.findall(pattern, text, re.IGNORECASE))
            if count > 0:
                potential_issues += 1

        # Rule 4: Missing period at end
        if text.strip() and text.strip()[-1] not in '.!?':
            errors.append({
                'message': 'Text does not end with proper punctuation',
                'category': 'Punctuation',
                'count': 1
            })

        # Rule 5: Repeated words
        repeated = len(re.findall(r'\b(\w+)\s+\1\b', text, re.IGNORECASE))
        if repeated:
            errors.append({
                'message': f'Found {repeated} repeated word(s)',
                'category': 'Repetition',
                'count': repeated
            })

        # Calculate total error count
        total_errors = sum(e.get('count', 1) for e in errors) + potential_issues
        error_density = (total_errors / max(word_count, 1)) * 100

        # Calculate score
        deduction = min(error_density * 8, 100)
        score = max(0, max_marks - deduction)

        return {
            'score': round(score, 2),
            'error_count': total_errors,
            'errors': errors,
            'error_density': round(error_density, 2),
            'suggestions': [],
            'method': 'Rule-based'
        }

    def close(self):
        """Clean up LanguageTool resources."""
        if self.tool:
            try:
                self.tool.close()
            except Exception:
                pass
