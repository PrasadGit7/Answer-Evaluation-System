"""
Question Paper Structure Analyzer Module for the AI Answer Evaluation System.

Analyzes uploaded question paper PDFs or images and extracts structured data:
- Main question numbers
- Sub-questions (A, B, C / a, b, c / i, ii, iii, etc.)
- Attempt rules (Solve Any Two, Answer All, etc.)
- Marks allocation
- Full question text

Supports various university exam paper formats with heuristic fallbacks.
Handles messy OCR output, different numbering styles, and inconsistent formatting.
"""

import re
from backend.file_processor import FileProcessor


class QuestionPaperAnalyzer:
    """
    Analyzes question papers and converts them into structured JSON data
    for the AI answer evaluation system.
    """

    # Number words mapping
    NUMBER_WORDS = {
        'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
        'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
        '1': 1, '2': 2, '3': 3, '4': 4, '5': 5,
        '6': 6, '7': 7, '8': 8, '9': 9, '10': 10,
    }

    ROMAN_NUMBER_WORDS = {
        'i': 1,
        'ii': 2,
        'iii': 3,
        'iv': 4,
        'v': 5,
        'vi': 6,
        'vii': 7,
        'viii': 8,
        'ix': 9,
        'x': 10,
    }

    def __init__(self):
        self.file_processor = FileProcessor()

    def analyze(self, file_path):
        """
        Main entry point: analyze a question paper file.

        Args:
            file_path: Path to the uploaded question paper (PDF, image, DOCX, TXT)

        Returns:
            dict with 'success', 'structure' (the raw parsed dict),
            'exam_structure' (the clean schema), and 'raw_text'
        """
        # Step 1: Extract text
        extraction = self.file_processor.extract_text(file_path)
        if not extraction['success']:
            return {
                'success': False,
                'error': extraction.get('error', 'Failed to extract text from file'),
                'structure': {},
                'exam_structure': {},
                'raw_text': ''
            }

        raw_text = extraction['text']

        if not raw_text or len(raw_text.strip()) < 10:
            return {
                'success': False,
                'error': 'Could not extract meaningful text from the file. If scanned, ensure OCR is available.',
                'structure': {},
                'exam_structure': {},
                'raw_text': raw_text
            }

        # Step 2-8: Parse the structure
        structure = self._parse_paper_structure(raw_text)

        # Step 9: Build clean exam schema
        exam_structure = self._build_exam_schema(structure)

        return {
            'success': True,
            'structure': structure,
            'exam_structure': exam_structure,
            'raw_text': raw_text
        }

    # ================================================================
    # MAIN PARSING PIPELINE
    # ================================================================

    def _parse_paper_structure(self, text):
        """
        Parse the full question paper text into structured data.
        """
        text = self._clean_text(text)

        # Try to detect header/instructions block and separate it
        text, global_instructions = self._separate_header(text)

        # Detect global attempt rules from header
        global_attempt = self._detect_attempt_rules(global_instructions)

        # Detect total marks from header
        total_marks = self._detect_total_marks(global_instructions)

        # Detect which questions the global attempt rule applies to
        global_attempt_questions = self._detect_global_attempt_range(global_instructions)

        # Split into main question blocks
        question_blocks = self._split_into_questions(text)

        if not question_blocks:
            question_blocks = self._fallback_question_split(text)

        if not question_blocks:
            question_blocks = [{'number': 1, 'raw': text}]

        # Filter out instruction-only blocks before parsing
        real_blocks = [b for b in question_blocks if not self._is_instruction_block(b['raw'])]
        if not real_blocks:
            real_blocks = question_blocks

        # Keep original question numbers from the paper (do NOT re-number)

        # Parse each block
        structure = {}
        for block in real_blocks:
            q_key = f"Q{block['number']}"

            # Determine if the block contains objective/MCQ questions
            if self._is_objective_block(block['raw']):
                q_data = self._parse_objective_block(block['raw'])
            else:
                q_data = self._parse_question_block(block['raw'])

                # Apply global attempt rules ONLY if this question is in the specified range
                # and the block has no local attempt rule of its own
                if (q_data['attempt_rule'] is None
                        and global_attempt['attempt_required'] is not None
                        and self._is_in_attempt_range(block['number'], global_attempt_questions)):
                    q_data['attempt_required'] = min(global_attempt['attempt_required'], q_data['total_subquestions'])
                    q_data['compulsory'] = q_data['attempt_required'] >= q_data['total_subquestions']

            structure[q_key] = q_data

        # Store metadata
        structure['_meta'] = {
            'total_marks': total_marks,
            'global_attempt_rule': global_attempt.get('rule_text'),
            'global_attempt_required': global_attempt.get('attempt_required'),
            'global_attempt_questions': global_attempt_questions,
        }

        return structure

    def _detect_total_marks(self, text):
        """Extract total marks from header text (e.g. 'Max Marks: 60')."""
        patterns = [
            r'(?:Max(?:imum)?\.?\s*)?[Mm]arks?\s*[:\-=]\s*(\d+)',
            r'[Tt]otal\s*[Mm]arks?\s*[:\-=]\s*(\d+)',
            r'(\d+)\s*[Mm]arks?\s*$',
        ]
        for p in patterns:
            m = re.search(p, text, re.MULTILINE)
            if m:
                val = int(m.group(1))
                if 10 <= val <= 500:
                    return val
        return None

    def _detect_global_attempt_range(self, text):
        """
        Detect which questions the global attempt rule applies to.
        E.g. 'attempt any four from Question No. 2 to Question No. 6' -> [2,3,4,5,6]
        """
        patterns = [
            r'(?:attempt|solve|answer)\s+any\s+\w+\s+(?:questions?\s+)?(?:from\s+)?(?:Q(?:uestion)?\.?\s*(?:No\.?\s*)?)(\d+)\s*(?:to|[-–])\s*(?:Q(?:uestion)?\.?\s*(?:No\.?\s*)?)(\d+)',
        ]
        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                start, end = int(m.group(1)), int(m.group(2))
                return list(range(start, end + 1))
        return []

    def _is_in_attempt_range(self, q_number, attempt_questions):
        """Check if a question number falls within the global attempt range."""
        if not attempt_questions:
            return False
        return q_number in attempt_questions

    # ================================================================
    # EXAM SCHEMA BUILDER
    # ================================================================

    def _build_exam_schema(self, structure):
        """
        Transform the internal parsed structure into the clean exam schema format.

        Output schema:
        {
            "total_marks": ...,
            "attempt_rules": {
                "compulsory_questions": ["Q1"],
                "attempt_required_from_section": "4",
                "attempt_from_questions": ["Q2","Q3","Q4","Q5","Q6"]
            },
            "questions": [
                {
                    "question_number": "Q1",
                    "question_type": "objective" | "descriptive",
                    "total_subquestions": 3,
                    "attempt_required": 2,
                    "total_marks": 12,
                    "marks_per_subquestion": 6,
                    "subquestions": [
                        {"subquestion_label": "A", "marks": 6, "question_text": "..."}
                    ]
                }
            ]
        }
        """
        meta = structure.get('_meta', {})

        # Build attempt_rules
        compulsory_qs = []
        optional_qs = []

        question_keys = sorted(
            [k for k in structure if k.startswith('Q') and k != '_meta'],
            key=lambda k: int(re.sub(r'\D', '', k) or 0)
        )

        for qk in question_keys:
            q = structure[qk]
            is_compulsory = q.get('compulsory', True)
            # For objective blocks that are always compulsory
            if q.get('type') == 'objective':
                is_compulsory = q.get('compulsory', True)
            if is_compulsory and qk not in [f'Q{n}' for n in (meta.get('global_attempt_questions') or [])]:
                compulsory_qs.append(qk)
            else:
                optional_qs.append(qk)

        attempt_rules = {
            'compulsory_questions': compulsory_qs,
            'attempt_required_from_section': str(meta.get('global_attempt_required', '')) if meta.get('global_attempt_required') else '',
            'attempt_from_questions': [f'Q{n}' for n in (meta.get('global_attempt_questions') or [])]
        }

        # Build questions list
        questions = []
        for qk in question_keys:
            q = structure[qk]
            q_type = q.get('type', 'subjective')

            if q_type == 'objective':
                # Objective/MCQ block
                mcq_list = q.get('questions', [])
                total_q = q.get('total_questions', len(mcq_list) if isinstance(mcq_list, list) else 0)
                per_mark = q.get('marks_per_question', 1)
                total_marks = q.get('total_marks') or (per_mark * total_q if per_mark and total_q else None)

                subquestions = []
                if isinstance(mcq_list, list):
                    for mcq in mcq_list:
                        subquestions.append({
                            'subquestion_label': str(mcq.get('question_number', '')),
                            'marks': per_mark,
                            'question_text': mcq.get('question', '')
                        })

                questions.append({
                    'question_number': qk,
                    'question_type': 'objective',
                    'total_subquestions': total_q,
                    'attempt_required': total_q,
                    'total_marks': total_marks,
                    'marks_per_subquestion': per_mark,
                    'subquestions': subquestions
                })
            else:
                # Subjective/descriptive block
                sub_qs_dict = q.get('questions', {})
                attempt_req = q.get('attempt_required', 1)
                sub_marks = q.get('marks_per_question')
                total_marks = q.get('total_marks')
                total_sub = q.get('total_subquestions', 1)

                subquestions = []
                if isinstance(sub_qs_dict, dict):
                    for label, text in sub_qs_dict.items():
                        subquestions.append({
                            'subquestion_label': label,
                            'marks': sub_marks,
                            'question_text': text
                        })

                questions.append({
                    'question_number': qk,
                    'question_type': 'descriptive',
                    'total_subquestions': total_sub,
                    'attempt_required': attempt_req,
                    'total_marks': total_marks,
                    'marks_per_subquestion': sub_marks,
                    'subquestions': subquestions
                })

        return {
            'total_marks': meta.get('total_marks'),
            'attempt_rules': attempt_rules,
            'questions': questions
        }

    # ================================================================
    # TEXT CLEANING
    # ================================================================

    def _clean_text(self, text):
        """Clean and normalize extracted text for parsing."""
        # Normalize various dash characters to standard hyphen
        text = re.sub(r'[–—−]', '-', text)
        # Normalize whitespace (tabs, multiple spaces) but keep newlines
        text = re.sub(r'[^\S\n]+', ' ', text)
        # Remove excessive blank lines
        text = re.sub(r'\n{3,}', '\n\n', text)
        # Fix OCR artifacts: common misreads
        text = re.sub(r'[|]', 'l', text)  # pipe → l
        # Fix OCR-split number words such as "t wo" -> "two"
        text = self._normalize_ocr_number_words(text)
        return text.strip()

    def _normalize_ocr_number_words(self, text):
        """Normalize number words split by OCR noise (e.g. 't wo' -> 'two')."""
        normalized = text
        alpha_words = [w for w in self.NUMBER_WORDS.keys() if w.isalpha()]

        for word in alpha_words:
            # Build a tolerant pattern like: t\s*w\s*o
            letter_pattern = r'\s*'.join(re.escape(ch) for ch in word)
            pattern = rf'\b{letter_pattern}\b'
            normalized = re.sub(pattern, word, normalized, flags=re.IGNORECASE)

        return normalized

    def _parse_attempt_count(self, token):
        """Parse 'any <token>' into an integer attempt count."""
        if token is None:
            return None

        cleaned = re.sub(r'[^A-Za-z0-9]+', '', token).lower()
        if not cleaned:
            return None

        if cleaned in self.NUMBER_WORDS:
            return self.NUMBER_WORDS[cleaned]

        if cleaned in self.ROMAN_NUMBER_WORDS:
            return self.ROMAN_NUMBER_WORDS[cleaned]

        if cleaned.isdigit():
            value = int(cleaned)
            if 1 <= value <= 50:
                return value

        return None

    # Phrases that indicate a line is an instruction, not a question
    INSTRUCTION_PHRASES = [
        r'all\s+(the\s+)?questions\s+are\s+compulsory',
        r'questions?\s+are\s+compulsory',
        r'compulsory',
        r'use\s+of\s+.*calculator',
        r'non[\-\s]?programmable',
        r'assume\s+suitable\s+data',
        r'mention\s+it\s+clearly',
        r'level\s+of\s+question',
        r'expected\s+answer',
        r'\bOBE\b',
        r'course\s+outcome',
        r'\bCO\s*\d*\b',
        r'total\s+marks',
        r'maximum\s+marks',
        r'time\s*[:\-]\s*\d',
        r'duration\s*[:\-]',
        r'instructions?\s*(to|for)\s+(the\s+)?(candidates?|students?|examinees?)',
        r'read\s+(the\s+)?following\s+instructions',
        r'note\s*[:\-]',
        r'figures?\s+to\s+the\s+right',
        r'marks\s+are\s+(given|indicated|shown|mentioned)',
        r'\bsyllabus\b',
        r'\bmodule\b.*\bmarks\b',
        r'attempt\s+any|solve\s+any|answer\s+any',
        r'neat\s+(and\s+clean\s+)?diagrams?',
        r'draw\s+neat',
        r'graph\s+paper',
        r'answer\s+book',
        r'answer\s+sheet',
        r'\(Level\/CO\)',
        r'\bMarks\s*$',
    ]

    def _is_instruction_text(self, text):
        """Check if text is an exam instruction rather than an actual question."""
        lower = text.lower().strip()
        if not lower or len(lower) < 5:
            return True
        for phrase in self.INSTRUCTION_PHRASES:
            if re.search(phrase, text, re.IGNORECASE):
                return True
        return False

    def _is_instruction_block(self, block_raw):
        """
        Determine if an entire question block is really just instructions.
        A block is instructional if ALL its meaningful lines match instruction phrases.
        """
        lines = [l.strip() for l in block_raw.split('\n') if l.strip()]
        if not lines:
            return True

        # If only 1-2 short lines that are all instruction-like
        if len(lines) <= 3:
            instruction_count = sum(1 for l in lines if self._is_instruction_text(l))
            if instruction_count == len(lines):
                return True

        # Check the combined text too
        combined = ' '.join(lines)
        if len(combined) < 150 and self._is_instruction_text(combined):
            return True

        return False

    def _separate_header(self, text):
        """
        Separate the header/instruction block from the questions.
        Headers typically contain university name, subject, time, total marks, instructions.
        The body starts at the first strong question marker (Q. / Q1 / Question 1).
        """
        lines = text.split('\n')
        header_lines = []
        body_start = 0

        # First pass: look for a strong Q-prefix question marker (e.g. Q. 1, Q1., Q.1)
        for i, line in enumerate(lines):
            stripped = line.strip()
            if re.match(r'^\s*Q\.?\s*\d+', stripped, re.IGNORECASE):
                body_start = i
                break
            header_lines.append(stripped)
        else:
            # No Q-prefix found — fall back to looking for any question start
            header_lines = []
            for i, line in enumerate(lines):
                stripped = line.strip()
                if self._is_question_start(stripped) and not self._is_instruction_text(stripped):
                    body_start = i
                    break
                header_lines.append(stripped)
            else:
                cutoff = min(15, len(lines) // 5)
                header_lines = [l.strip() for l in lines[:cutoff]]
                body_start = cutoff

        header_text = '\n'.join(header_lines)
        body_text = '\n'.join(lines[body_start:])

        return body_text, header_text

    def _is_question_start(self, line):
        """Check if a line looks like the start of a main question."""
        patterns = [
            r'^\s*Q\.?\s*\d+',
            r'^\s*[Qq]uestion\s*\d+',
            r'^\s*\d+\s*[.)]\s+\S',
            r'^\s*\d+\s*[-:]\s+\S',
        ]
        return any(re.match(p, line, re.IGNORECASE) for p in patterns)

    # ================================================================
    # QUESTION SPLITTING
    # ================================================================

    def _split_into_questions(self, text):
        """
        Split text into main question blocks using multiple strategies.
        Prioritizes Q-prefix patterns to avoid splitting on MCQ sub-items.
        """
        # Strategy 1: Q.1 / Q1. / Q. 1 / Q1) / Q 1: (strongest signal)
        blocks = self._split_by_pattern(
            text,
            r'(?:^|\n)\s*Q\.?\s*(\d+)\s*[.):\-]?\s*',
            require_q_prefix=True
        )
        if blocks:
            return blocks

        # Strategy 2: Question 1 / QUESTION 1
        blocks = self._split_by_pattern(
            text,
            r'(?:^|\n)\s*[Qq][Uu][Ee][Ss][Tt][Ii][Oo][Nn]\s*[#:.\-\s]*(\d+)\s*[.):\-]?\s*'
        )
        if blocks:
            return blocks

        # Strategy 3: Number at start of line followed by text: 1. / 1) / 1:
        blocks = self._split_by_pattern(
            text,
            r'(?:^|\n)\s*(\d+)\s*[.)]\s+'
        )
        if blocks:
            return blocks

        # Strategy 4: Bold/caps number patterns often from OCR
        blocks = self._split_by_pattern(
            text,
            r'(?:^|\n)\s*(\d+)\s*[-:]\s+'
        )
        if blocks:
            return blocks

        return []

    def _split_by_pattern(self, text, pattern, require_q_prefix=False):
        """
        Split text by a regex pattern that captures question numbers.
        Returns list of {'number': int, 'raw': str} or empty list.
        """
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if len(matches) < 1:
            return []

        # Filter: question numbers should be reasonable (1-50) and mostly sequential
        valid = []
        for m in matches:
            try:
                num = int(m.group(1))
                if 1 <= num <= 50:
                    valid.append({'match': m, 'number': num})
            except (ValueError, IndexError):
                continue

        if not valid:
            return []

        # Check for reasonable sequentiality
        numbers = [v['number'] for v in valid]
        if not self._is_reasonable_sequence(numbers):
            return []

        # Deduplicate: keep first occurrence of each number
        seen = {}
        deduped = []
        for v in valid:
            if v['number'] not in seen:
                seen[v['number']] = True
                deduped.append(v)

        # Extract text blocks
        blocks = []
        for i, v in enumerate(deduped):
            start = v['match'].end()
            end = deduped[i + 1]['match'].start() if i + 1 < len(deduped) else len(text)
            raw = text[start:end].strip()
            if raw:
                blocks.append({'number': v['number'], 'raw': raw})

        return blocks if len(blocks) >= 1 else []

    def _is_reasonable_sequence(self, numbers):
        """Check if numbers form a reasonable question sequence."""
        if not numbers:
            return False
        # Must start with 1 or contain mostly sequential numbers
        if numbers[0] > 5:
            return False
        # Check that numbers are generally increasing
        increasing = sum(1 for i in range(1, len(numbers)) if numbers[i] > numbers[i - 1])
        return increasing >= len(numbers) * 0.5 or len(numbers) <= 2

    def _fallback_question_split(self, text):
        """
        Aggressive fallback: scan every line for question-like patterns.
        """
        lines = text.split('\n')
        question_starts = []

        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                continue
            # Check for any pattern that looks like a question number
            m = re.match(r'^\s*(?:Q\.?\s*)?(\d+)\s*[.):\-]\s*', stripped, re.IGNORECASE)
            if m:
                num = int(m.group(1))
                if 1 <= num <= 50:
                    question_starts.append({'line_idx': i, 'number': num, 'offset': m.end()})

        if not question_starts:
            return []

        # Deduplicate
        seen = {}
        deduped = []
        for qs in question_starts:
            if qs['number'] not in seen:
                seen[qs['number']] = True
                deduped.append(qs)

        # Build blocks
        blocks = []
        for i, qs in enumerate(deduped):
            start_line = qs['line_idx']
            end_line = deduped[i + 1]['line_idx'] if i + 1 < len(deduped) else len(lines)
            # First line: skip the question number prefix
            first = lines[start_line][qs['offset']:].strip()
            rest = '\n'.join(lines[start_line + 1:end_line]).strip()
            raw = (first + '\n' + rest).strip() if first else rest
            if raw:
                blocks.append({'number': qs['number'], 'raw': raw})

        return blocks if blocks else []

    # ================================================================
    # QUESTION BLOCK PARSING
    # ================================================================

    def _parse_question_block(self, block_text):
        """
        Parse a single question block for sub-questions, attempt rules, marks.
        """
        # Detect attempt rules within this block
        attempt_info = self._detect_attempt_rules(block_text)

        # Detect total marks for this question
        marks = self._detect_marks(block_text)

        # Detect per-sub-question marks from Bloom annotations
        sub_marks = self._detect_sub_marks(block_text)

        # Detect sub-questions
        sub_questions = self._detect_sub_questions(block_text)

        total_sub = len(sub_questions) if sub_questions else 1

        # Determine attempt_required
        if attempt_info['attempt_required'] is not None:
            attempt_required = min(attempt_info['attempt_required'], total_sub)
        else:
            attempt_required = total_sub  # all required by default

        compulsory = attempt_required >= total_sub

        # If total marks not detected but sub_marks is, calculate total
        if marks is None and sub_marks is not None:
            marks = sub_marks * attempt_required

        result = {
            'type': 'subjective',
            'total_subquestions': total_sub,
            'attempt_required': attempt_required,
            'compulsory': compulsory,
            'marks_per_question': sub_marks,
            'total_marks': marks,
            'attempt_rule': attempt_info.get('rule_text'),
            'questions': {}
        }

        if sub_questions:
            for sq in sub_questions:
                result['questions'][sq['label']] = sq['text']
        else:
            # No sub-questions: the entire block is a single question
            clean = self._clean_question_text(block_text)
            if clean:
                result['questions']['A'] = clean
                result['total_subquestions'] = 1
                result['attempt_required'] = 1
                result['compulsory'] = True

        return result

    # ================================================================
    # OBJECTIVE / MCQ DETECTION & PARSING
    # ================================================================

    def _is_objective_block(self, text):
        """
        Determine if a question block contains objective/MCQ questions.
        Uses keyword detection and option-pattern counting.
        """
        # Check for MCQ keywords
        mcq_keywords = [
            r'(?:multiple\s+choice|MCQ|objective)',
            r'(?:choose|select|tick|mark|circle)\s+(?:the\s+)?(?:correct|right|appropriate|best)',
            r'correct\s+(?:option|answer|alternative)',
        ]
        has_keyword = any(re.search(p, text, re.IGNORECASE) for p in mcq_keywords)

        # Count balanced option sets (a/b/c/d) using different formats
        option_style_patterns = [
            (r'\([aA]\)', r'\([bB]\)', r'\([cC]\)', r'\([dD]\)'),
            (r'(?:^|\s)[aA]\)', r'(?:^|\s)[bB]\)', r'(?:^|\s)[cC]\)', r'(?:^|\s)[dD]\)'),
            (r'(?:^|\n)\s*[aA]\.\s', r'(?:^|\n)\s*[bB]\.\s', r'(?:^|\n)\s*[cC]\.\s', r'(?:^|\n)\s*[dD]\.\s'),
            # Inline option format: "text a. option b. option c. option d. option"
            (r'(?:^|\s)[aA]\.\s', r'(?:^|\s)[bB]\.\s', r'(?:^|\s)[cC]\.\s', r'(?:^|\s)[dD]\.\s'),
        ]

        max_d_count = 0
        for a_pat, b_pat, c_pat, d_pat in option_style_patterns:
            a_n = len(re.findall(a_pat, text, re.MULTILINE))
            b_n = len(re.findall(b_pat, text, re.MULTILINE))
            c_n = len(re.findall(c_pat, text, re.MULTILINE))
            d_n = len(re.findall(d_pat, text, re.MULTILINE))

            # Balanced a/b/c/d counts appearing 2+ times → MCQ
            if min(a_n, b_n, c_n, d_n) >= 2:
                return True
            max_d_count = max(max_d_count, d_n)

        # Keyword + at least one set of options
        if has_keyword and max_d_count >= 1:
            return True

        # Keyword "objective" alone is a strong signal
        if has_keyword:
            # Check for any option-like patterns (even partial)
            any_opts = len(re.findall(r'(?:^|\s)[a-dA-D][.)]\s', text, re.MULTILINE))
            if any_opts >= 4:
                return True

        # Many individual option markers (8+ means at least 2 questions)
        total_opts = len(re.findall(r'(?:\([a-dA-D]\)|(?:^|\s)[a-dA-D][.)]\s)', text, re.MULTILINE))
        if total_opts >= 8:
            return True

        return False

    def _parse_objective_block(self, text):
        """
        Parse a question block containing objective/MCQ questions.
        Returns structure with type='objective' and list of MCQ questions.
        """
        attempt_info = self._detect_attempt_rules(text)
        section_marks = self._detect_marks(text)

        # Determine compulsory status
        compulsory = True
        if attempt_info['attempt_required'] is not None:
            compulsory = False  # "solve any N" → not all compulsory
        if attempt_info.get('rule_text') and re.search(r'compulsory|all', attempt_info['rule_text'], re.IGNORECASE):
            compulsory = True

        # Extract individual MCQ questions
        mcq_questions = self._extract_mcq_questions(text)
        total_questions = len(mcq_questions)

        # Re-check compulsory if we know both attempt count and total
        if attempt_info['attempt_required'] is not None and total_questions > 0:
            compulsory = attempt_info['attempt_required'] >= total_questions

        # Compute per-question marks
        per_q_marks = section_marks
        if per_q_marks is None:
            per_q_marks = 1
        elif total_questions > 1 and per_q_marks >= total_questions:
            # Likely total marks for the section, compute per-question
            per_q_marks = round(per_q_marks / total_questions, 1)
            if per_q_marks == int(per_q_marks):
                per_q_marks = int(per_q_marks)

        return {
            'type': 'objective',
            'compulsory': compulsory,
            'total_questions': total_questions,
            'total_marks': section_marks,
            'marks_per_question': per_q_marks,
            'questions': mcq_questions
        }

    def _extract_mcq_questions(self, text):
        """
        Extract individual MCQ questions with their options from an objective block.
        Splits by numbered items (1., 2., 3. etc.) and extracts options per question.
        """
        questions = []

        # Split by numbered items: "1.", "1)", or bare "1 " at start of line
        q_pattern = r'(?:^|\n)\s*(\d+)\s*[.)]\s*'
        q_matches = list(re.finditer(q_pattern, text, re.MULTILINE))

        # If no "1." / "1)" found, try bare numbers at line starts: "1 What is..."
        if not q_matches or len(q_matches) < 2:
            bare_pattern = r'(?:^|\n)\s*(\d+)\s+(?=[A-Z])'
            bare_matches = list(re.finditer(bare_pattern, text, re.MULTILINE))
            if len(bare_matches) > len(q_matches):
                q_matches = bare_matches

        if q_matches:
            # Filter to reasonable sequential numbers
            filtered = []
            for m in q_matches:
                try:
                    num = int(m.group(1))
                    if 1 <= num <= 200:
                        filtered.append(m)
                except ValueError:
                    continue

            for i, m in enumerate(filtered):
                q_num = m.group(1)
                start = m.end()
                end = filtered[i + 1].start() if i + 1 < len(filtered) else len(text)
                q_raw = text[start:end].strip()

                question_text, options = self._extract_options_from_mcq(q_raw)

                if question_text:
                    questions.append({
                        'question_number': q_num,
                        'question': self._clean_question_text(question_text),
                        'options': options,
                        'correct_answer': None,
                        'evaluation_method': 'option_matching'
                    })
        else:
            # No numbered items — treat entire block as a single MCQ
            question_text, options = self._extract_options_from_mcq(text)
            if question_text:
                questions.append({
                    'question_number': '1',
                    'question': self._clean_question_text(question_text),
                    'options': options,
                    'correct_answer': None,
                    'evaluation_method': 'option_matching'
                })

        return questions

    def _extract_options_from_mcq(self, text):
        """
        Extract question text and options {a, b, c, d} from a single MCQ text.
        Returns (question_text, options_dict).
        """
        option_patterns = [
            r'\(([a-dA-D])\)\s*',          # (a) text
            r'(?:^|\s)([a-dA-D])\)\s*',    # a) text
            r'(?:^|\n)\s*([a-dA-D])\.\s+',  # a. text at line start
            r'(?:\s)([a-dA-D])\.\s+',       # a. text inline (after space)
        ]

        for pattern in option_patterns:
            matches = list(re.finditer(pattern, text, re.MULTILINE))
            # Keep only sequential a-d letters, deduplicated
            filtered = []
            seen = set()
            for m in matches:
                letter = m.group(1).lower()
                if letter in 'abcd' and letter not in seen:
                    filtered.append(m)
                    seen.add(letter)

            if len(filtered) >= 2:
                question_text = text[:filtered[0].start()].strip()
                options = {}
                for j, om in enumerate(filtered):
                    letter = om.group(1).lower()
                    opt_start = om.end()
                    opt_end = filtered[j + 1].start() if j + 1 < len(filtered) else len(text)
                    opt_text = text[opt_start:opt_end].strip()
                    # Clean trailing punctuation / whitespace artifacts
                    opt_text = re.sub(r'[\s,;]+$', '', opt_text)
                    options[letter] = opt_text
                return question_text, options

        # No options found
        return text.strip(), {}

    # ================================================================
    # SUB-QUESTION DETECTION
    # ================================================================

    def _detect_sub_questions(self, text):
        """
        Detect sub-questions using multiple pattern strategies.
        Returns the best result from all strategies.
        """
        strategies = [
            self._try_parenthesized_letters,   # (a) (b) (c) or (A) (B) (C)
            self._try_letter_paren_right,       # a) b) c) or A) B) C)
            self._try_letter_dot,               # a. b. c. or A. B. C.
            self._try_roman_numerals,           # (i) (ii) (iii) or i) ii) iii)
            self._try_numeric_sub,              # 1.1, 1.2 or (1) (2) (3) or i. ii. iii.
        ]

        best = []
        for strategy in strategies:
            result = strategy(text)
            if len(result) > len(best):
                best = result

        return best

    def _try_parenthesized_letters(self, text):
        """Detect (a), (b), (c) or (A), (B), (C) patterns."""
        pattern = r'\(([A-Za-z])\)\s*'
        return self._extract_subs_by_pattern(text, pattern)

    def _try_letter_paren_right(self, text):
        """Detect a) b) c) or A) B) C) patterns."""
        pattern = r'(?:^|\n)\s*([A-Za-z])\)\s*'
        return self._extract_subs_by_pattern(text, pattern)

    def _try_letter_dot(self, text):
        """Detect a. b. c. or A. B. C. patterns at start of line."""
        pattern = r'(?:^|\n)\s*([A-Za-z])\.\s+'
        return self._extract_subs_by_pattern(text, pattern)

    def _try_roman_numerals(self, text):
        """Detect (i), (ii), (iii) or i) ii) iii) patterns."""
        # Parenthesized roman
        pattern = r'\((i{1,4}|iv|v|vi{0,3}|ix|x)\)\s*'
        result = self._extract_roman_subs(text, pattern)
        if result:
            return result

        # Roman with right-paren
        pattern = r'(?:^|\n)\s*(i{1,4}|iv|v|vi{0,3}|ix|x)\)\s*'
        return self._extract_roman_subs(text, pattern)

    def _try_numeric_sub(self, text):
        """Detect numbered sub-questions like (1) (2) (3)."""
        pattern = r'\((\d+)\)\s*'
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if len(matches) < 2:
            return []

        subs = []
        for i, m in enumerate(matches):
            num = m.group(1)
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sub_text = self._clean_question_text(text[start:end])
            if sub_text:
                # Convert number to letter label: 1→A, 2→B, etc.
                label = chr(64 + int(num)) if int(num) <= 26 else num
                subs.append({'label': label, 'text': sub_text})
        return subs

    def _extract_subs_by_pattern(self, text, pattern):
        """
        Generic sub-question extraction using a letter-capturing pattern.
        Filters to only sequential letter runs.
        """
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if len(matches) < 2:
            return []

        # Filter to sequential letters
        filtered = self._filter_sequential(matches)
        if len(filtered) < 2:
            return []

        subs = []
        for i, m in enumerate(filtered):
            label = m.group(1).upper()
            start = m.end()
            end = filtered[i + 1].start() if i + 1 < len(filtered) else len(text)
            sub_text = self._clean_question_text(text[start:end])
            if sub_text:
                subs.append({'label': label, 'text': sub_text})

        return subs

    def _extract_roman_subs(self, text, pattern):
        """Extract sub-questions with roman numeral labels."""
        roman_to_letter = {
            'i': 'A', 'ii': 'B', 'iii': 'C', 'iv': 'D',
            'v': 'E', 'vi': 'F', 'vii': 'G', 'viii': 'H',
            'ix': 'I', 'x': 'J'
        }
        matches = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
        if len(matches) < 2:
            return []

        subs = []
        for i, m in enumerate(matches):
            roman = m.group(1).lower()
            label = roman_to_letter.get(roman, roman.upper())
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sub_text = self._clean_question_text(text[start:end])
            if sub_text:
                subs.append({'label': label, 'text': sub_text})
        return subs

    def _filter_sequential(self, matches):
        """Keep only sequential letter matches (a,b,c... or A,B,C...)."""
        if not matches:
            return []

        filtered = []
        expected_ord = None

        for m in matches:
            letter = m.group(1).upper()
            if len(letter) != 1:
                continue
            if expected_ord is None:
                if letter in ('A', 'B'):
                    filtered.append(m)
                    expected_ord = ord(letter) + 1
            else:
                if ord(letter) == expected_ord:
                    filtered.append(m)
                    expected_ord += 1
                elif ord(letter) > expected_ord + 1:
                    # Gap too large, stop
                    break
                elif ord(letter) == expected_ord + 1:
                    # Skipped one letter (OCR miss), still accept
                    filtered.append(m)
                    expected_ord = ord(letter) + 1

        return filtered

    # ================================================================
    # ATTEMPT RULE DETECTION
    # ================================================================

    def _detect_attempt_rules(self, text):
        """
        Detect attempt rules like 'Solve Any Two', 'Answer All Questions', etc.
        """
        normalized_text = self._normalize_ocr_number_words(text)

        # Patterns that specify a number to attempt
        number_patterns = [
            r'\b(?:solve|attempt|answer|do|choose|write)\s+any\s+([A-Za-z0-9-]+)\b',
            r'\b(?:solve|attempt|answer)\s+([A-Za-z0-9-]+)\s+of\s+the\s+following\b',
            r'\b(?:solve|attempt|answer)\s+any\s+([A-Za-z0-9-]+)\s+out\s+of\s+[A-Za-z0-9-]+\b',
        ]

        for pattern in number_patterns:
            match = re.search(pattern, normalized_text, re.IGNORECASE)
            if match:
                num = self._parse_attempt_count(match.group(1))
                if num is not None:
                    return {'attempt_required': num, 'rule_text': match.group(0)}

        # Patterns that mean "all compulsory"
        compulsory_patterns = [
            r'[Aa]nswer\s+[Aa]ll\s+[Qq]uestions',
            r'[Aa]ll\s+[Qq]uestions\s+are\s+[Cc]ompulsory',
            r'[Ss]olve\s+the\s+following',
            r'[Aa]ttempt\s+all',
            r'[Aa]ll\s+(?:parts|questions)?\s*(?:are\s+)?[Cc]ompulsory',
            r'[Ss]olve\s+all',
        ]

        for pattern in compulsory_patterns:
            match = re.search(pattern, normalized_text, re.IGNORECASE)
            if match:
                return {'attempt_required': None, 'rule_text': match.group(0)}

        return {'attempt_required': None, 'rule_text': None}

    # ================================================================
    # MARKS DETECTION
    # ================================================================

    def _detect_marks(self, text):
        """
        Detect marks allocation from the text.
        Tries multiple patterns, returning the first valid match.
        """
        patterns = [
            r'\[(\d+)\s*[Mm]arks?\]',           # [6 Marks]
            r'\((\d+)\s*[Mm]arks?\)',            # (6 Marks)
            r'\[(\d+)\]',                        # [6]
            r'\((\d+)\s*[Pp]oints?\)',           # (6 Points)
            r'[Mm]arks?\s*[:\-=]\s*(\d+)',       # Marks: 6 or Marks-6
            r'(\d+)\s*[Mm]arks?\b',             # 6 marks or 6 Marks
        ]

        for pattern in patterns:
            matches = re.findall(pattern, text)
            for m in matches:
                try:
                    val = int(m)
                    if 1 <= val <= 100:
                        return val
                except ValueError:
                    continue

        # Detect marks from first line: e.g. "Solve Any Two of the following. 12"
        first_line = text.split('\n')[0].strip() if text.strip() else ''
        m = re.search(r'\b(\d{1,3})\s*$', first_line)
        if m:
            val = int(m.group(1))
            if 1 <= val <= 100:
                return val

        return None

    def _detect_sub_marks(self, text):
        """
        Detect per-sub-question marks from Bloom annotations like 'Understand 6'.
        Returns the most common marks value found, or None.
        """
        # Look for Bloom annotation + number pattern
        matches = re.findall(
            r'(?:Understand|Analyze|Remember|Apply|Create|Evaluate|Design|Knowledge|Comprehension)\s+(\d+)',
            text, re.IGNORECASE
        )
        if matches:
            numbers = [int(m) for m in matches if 1 <= int(m) <= 50]
            if numbers:
                # Return the most common marks value
                from collections import Counter
                return Counter(numbers).most_common(1)[0][0]
        return None

    # ================================================================
    # TEXT CLEANING HELPERS
    # ================================================================

    def _clean_question_text(self, text):
        """Clean a question/sub-question text snippet."""
        # Remove marks indicators
        text = re.sub(r'\[?\d+\s*[Mm]arks?\]?', '', text)
        text = re.sub(r'\(\d+\s*[Mm]arks?\)', '', text)
        text = re.sub(r'\[\d+\]', '', text)
        # Remove attempt rule phrases
        attempt_phrases = [
            r'[Ss]olve\s+[Aa]ny\s+\w+\s*(of\s+the\s+following)?[.:]?',
            r'[Aa]ttempt\s+[Aa]ny\s+\w+\s*(of\s+the\s+following)?[.:]?',
            r'[Aa]nswer\s+[Aa]ny\s+\w+\s*(of\s+the\s+following)?[.:]?',
            r'[Ss]olve\s+the\s+following[.:]?',
            r'[Aa]ttempt\s+all[.:]?',
            r'[Aa]nswer\s+all\s+questions[.:]?',
        ]
        for p in attempt_phrases:
            text = re.sub(p, '', text, flags=re.IGNORECASE)

        # Remove Bloom's taxonomy / CO annotations (e.g. "Understand 6", "Analyze 6", "Design 1")
        text = re.sub(r'\s+(?:Understand|Analyze|Remember|Apply|Create|Evaluate|Design|Knowledge|Comprehension)\s+\d+\s*$', '', text, flags=re.MULTILINE | re.IGNORECASE)
        text = re.sub(r'\s+(?:Understand|Analyze|Remember|Apply|Create|Evaluate|Design|Knowledge|Comprehension)\s+\d+\b', '', text, flags=re.IGNORECASE)

        # Remove repeated OCR artifact numbers (e.g. 51647754 repeated)
        text = re.sub(r'(\b\d{6,}\b\s*){2,}', '', text)
        # Remove standalone large numbers that are OCR artifacts
        text = re.sub(r'\b\d{6,}\b', '', text)

        # Remove standalone marks numbers at end (e.g. trailing " 12" or " 6")
        text = re.sub(r'\s+\d{1,3}\s*$', '', text)

        # Remove end-of-paper markers
        text = re.sub(r'\*{2,}\s*End\s*\*{2,}', '', text, flags=re.IGNORECASE)
        text = re.sub(r'[-=]{3,}\s*End\s*[-=]{3,}', '', text, flags=re.IGNORECASE)

        # Clean up whitespace
        text = re.sub(r'\n{2,}', '\n', text)
        # Normalize newlines to spaces (question text should be single-line)
        text = re.sub(r'\s*\n\s*', ' ', text)
        text = re.sub(r'[ \t]+', ' ', text)
        text = text.strip()
        # Remove leading/trailing punctuation artifacts
        text = re.sub(r'^[.\-:,;\s]+', '', text)
        text = re.sub(r'[.\-:,;\s]+$', '', text)
        return text.strip()
