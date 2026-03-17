"""
Student Answer Sheet Analyzer Module for the AI Answer Evaluation System.

Analyzes uploaded student answer files (PDF, images, DOCX, TXT) and extracts
structured data mapping student answers to question numbers and sub-questions.

Pipeline:
1. Extract text via OCR / digital extraction (high-accuracy preprocessing)
2. Detect main question numbers (Q1, Q.1, 1., 1), etc.)
3. Detect sub-question labels (A, B, C / a, b, c / i, ii, iii / 1, 2, 3)
4. Build hierarchical mapping: Q#.Sub → answer text
5. Return structured JSON for evaluation engine

Handles:
- Scanned PDFs (OCR with preprocessing)
- Digital PDFs
- Images (JPG, PNG)
- Handwritten or printed text
- Various numbering formats
- Messy OCR output with heuristic fallbacks
"""

import re
import os
from PIL import Image, ImageFilter, ImageEnhance, ImageOps

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

try:
    from PyPDF2 import PdfReader
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

from backend.ocr_processor import OCRProcessor


class StudentAnswerAnalyzer:
    """
    Analyzes student answer sheets and converts them into structured JSON
    that maps each answer to its question number and sub-question label.
    """

    def __init__(self):
        self.ocr = OCRProcessor()

    # ================================================================
    # MAIN ENTRY POINT
    # ================================================================

    def analyze(self, file_path):
        """
        Analyze a student answer file and return structured data.

        Args:
            file_path: Path to the uploaded student answer file

        Returns:
            dict with 'success', 'structure', 'raw_text', 'summary'
        """
        ext = os.path.splitext(file_path)[1].lower()

        # Step 1: High-accuracy text extraction
        raw_text = self._extract_text_high_accuracy(file_path, ext)

        if not raw_text or len(raw_text.strip()) < 10:
            return {
                'success': False,
                'error': 'Could not extract meaningful text from the file.',
                'structure': {},
                'raw_text': raw_text or '',
                'summary': {}
            }

        # Step 2: Clean and normalize text
        cleaned_text = self._clean_text(raw_text)

        # Step 3: Parse answer structure
        structure = self._parse_answer_structure(cleaned_text)

        # Step 4: Build summary
        summary = self._build_summary(structure)

        return {
            'success': True,
            'structure': structure,
            'raw_text': raw_text,
            'summary': summary
        }

    # ================================================================
    # HIGH-ACCURACY OCR PIPELINE
    # ================================================================

    def _extract_text_high_accuracy(self, file_path, ext):
        """
        Extract text with enhanced preprocessing for ~90-95% accuracy.

        Pipeline:
        1. PDF → image conversion (if PDF)
        2. Image preprocessing (grayscale, denoise, contrast, threshold, deskew)
        3. OCR with optimized config
        4. Post-processing correction
        """
        if ext == '.txt':
            return self._read_text_file(file_path)
        elif ext == '.docx':
            return self._read_docx_file(file_path)
        elif ext == '.pdf':
            return self._extract_from_pdf_enhanced(file_path)
        elif ext in {'.jpg', '.jpeg', '.png'}:
            return self._ocr_image_enhanced(file_path)
        else:
            return ''

    def _read_text_file(self, file_path):
        """Read plain text file with encoding detection."""
        for encoding in ['utf-8', 'latin-1', 'cp1252', 'ascii']:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except (UnicodeDecodeError, UnicodeError):
                continue
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()

    def _read_docx_file(self, file_path):
        """Read DOCX file."""
        try:
            from docx import Document
            doc = Document(file_path)
            return '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
        except ImportError:
            return '[Error: python-docx not installed]'

    def _extract_from_pdf_enhanced(self, file_path):
        """
        Extract text from PDF with high accuracy.
        For each page: tries digital extraction first; if page yields less than
        50 chars of digital text, falls back to OCR for that page.
        This handles mixed PDFs (some pages digital, some scanned).
        """
        page_texts = []
        num_pages = 0

        # Try page-by-page digital extraction first
        digital_pages = {}  # page_num -> text
        if PDF_AVAILABLE:
            try:
                reader = PdfReader(file_path)
                num_pages = len(reader.pages)
                for i, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text and len(page_text.strip()) >= 50:
                        digital_pages[i] = page_text
            except Exception:
                pass

        # If all pages had good digital text, return it
        if num_pages > 0 and len(digital_pages) == num_pages:
            return '\n'.join(digital_pages[i] for i in range(num_pages))

        # Otherwise, OCR the pages that didn't have good digital text
        # If we got no digital pages at all, OCR everything
        if not digital_pages:
            return self._ocr_pdf_pages_enhanced(file_path)

        # Mixed: some pages digital, some need OCR
        ocr_pages = self._ocr_pdf_pages_enhanced_dict(file_path)
        for i in range(num_pages):
            if i in digital_pages:
                page_texts.append(digital_pages[i])
            elif i in ocr_pages:
                page_texts.append(ocr_pages[i])

        return '\n'.join(page_texts) if page_texts else self._ocr_pdf_pages_enhanced(file_path)

    def _ocr_pdf_pages_enhanced(self, file_path):
        """Convert PDF pages to images and run enhanced OCR on each.
        Returns concatenated text from all pages."""
        page_dict = self._ocr_pdf_pages_enhanced_dict(file_path)
        if page_dict:
            return '\n'.join(page_dict[k] for k in sorted(page_dict.keys()))
        return ''

    def _ocr_pdf_pages_enhanced_dict(self, file_path):
        """Convert PDF pages to images and run enhanced OCR on each.
        Returns dict of {page_num: text} so caller can merge with digital pages."""
        page_texts = {}

        # Try PyMuPDF first (faster, no external poppler binary needed)
        try:
            import fitz
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                pix = page.get_pixmap(dpi=300)
                img = Image.frombytes('RGB', [pix.width, pix.height], pix.samples)
                page_text = self._ocr_pil_image_enhanced(img)
                if page_text:
                    page_texts[page_num] = page_text
            doc.close()
            if page_texts:
                return page_texts
        except (ImportError, Exception):
            pass

        # Fallback: pdf2image (needs poppler)
        if PDF2IMAGE_AVAILABLE:
            try:
                images = convert_from_path(file_path, dpi=300)
                for i, img in enumerate(images):
                    page_text = self._ocr_pil_image_enhanced(img)
                    if page_text:
                        page_texts[i] = page_text
                if page_texts:
                    return page_texts
            except Exception:
                pass

        return page_texts

    def _ocr_image_enhanced(self, file_path):
        """Run enhanced OCR on an image file."""
        try:
            img = Image.open(file_path)
            return self._ocr_pil_image_enhanced(img)
        except Exception:
            return self.ocr.extract_text(file_path)

    def _ocr_pil_image_enhanced(self, image):
        """
        Enhanced OCR pipeline on a PIL image.
        Runs BOTH EasyOCR and Tesseract, then picks the result with more
        extracted text (word count). This ensures we never lose content
        when one engine captures more than the other.
        """
        try:
            easyocr_text = None
            tesseract_text = None

            # Run EasyOCR with LIGHT preprocessing (no binarization)
            if EASYOCR_AVAILABLE:
                from backend.ocr_processor import _get_easyocr_reader
                reader = _get_easyocr_reader()
                if reader is not None:
                    try:
                        light = self._preprocess_light(image)
                        img_array = np.array(light)
                        results = reader.readtext(img_array, detail=1, paragraph=False)
                        if results:
                            # Filter garbage detections
                            results = [r for r in results if r[2] > 0.10]
                            if results:
                                easyocr_text = self._group_ocr_results_into_text(results)
                    except Exception:
                        pass

            # Run Tesseract with HEAVY preprocessing (binarization)
            if TESSERACT_AVAILABLE:
                try:
                    heavy = self._preprocess_heavy(image)
                    config = r'--oem 3 --psm 6 -l eng'
                    tesseract_text = pytesseract.image_to_string(heavy, config=config)
                    if tesseract_text:
                        tesseract_text = tesseract_text.strip()
                    if not tesseract_text:
                        tesseract_text = None
                except Exception:
                    pass

            # Pick the result with more words (more complete extraction)
            text = self._pick_best_ocr_result(easyocr_text, tesseract_text)

            if not text:
                return self.ocr.extract_text_from_pil(image)

            text = self._post_process_ocr(text)
            return text.strip()
        except Exception:
            return self.ocr.extract_text_from_pil(image)

    def _group_ocr_results_into_text(self, results):
        """
        Group EasyOCR bounding-box results into lines of text.
        Uses adaptive line-height threshold to avoid merging separate lines.
        """
        if not results:
            return None

        # Sort top-to-bottom, left-to-right
        results.sort(key=lambda r: (min(p[1] for p in r[0]), min(p[0] for p in r[0])))

        # Compute median line height for adaptive threshold
        line_heights = []
        for bbox, txt, conf in results:
            top_y = min(p[1] for p in bbox)
            bot_y = max(p[1] for p in bbox)
            lh = bot_y - top_y
            if lh > 0:
                line_heights.append(lh)

        if line_heights:
            line_heights.sort()
            median_lh = line_heights[len(line_heights) // 2]
        else:
            median_lh = 20  # fallback

        # Use 0.8x median line height as the threshold for new-line detection
        threshold = median_lh * 0.8

        lines = []
        cur_line = []
        cur_y = None
        for bbox, txt, conf in results:
            top_y = min(p[1] for p in bbox)
            bot_y = max(p[1] for p in bbox)
            mid_y = (top_y + bot_y) / 2
            if cur_y is not None and abs(mid_y - cur_y) > threshold:
                # New line — flush current
                cur_line.sort(key=lambda x: min(p[0] for p in x[0]))
                lines.append(' '.join(t for _, t, _ in cur_line))
                cur_line = [(bbox, txt, conf)]
                cur_y = mid_y
            else:
                cur_line.append((bbox, txt, conf))
                cur_y = mid_y if cur_y is None else (cur_y + mid_y) / 2
        if cur_line:
            cur_line.sort(key=lambda x: min(p[0] for p in x[0]))
            lines.append(' '.join(t for _, t, _ in cur_line))

        text = '\n'.join(lines)
        return text if text.strip() else None

    def _pick_best_ocr_result(self, easyocr_text, tesseract_text):
        """
        Pick the OCR result with more extracted words.
        If both are available and close in length, prefer EasyOCR (usually cleaner).
        """
        if not easyocr_text and not tesseract_text:
            return None
        if not easyocr_text:
            return tesseract_text
        if not tesseract_text:
            return easyocr_text

        easy_words = len(easyocr_text.split())
        tess_words = len(tesseract_text.split())

        # If Tesseract got significantly more words (50%+ more), use it
        if tess_words > easy_words * 1.5:
            return tesseract_text
        # Otherwise prefer EasyOCR (usually better quality)
        return easyocr_text

    def _preprocess_light(self, image):
        """
        Light preprocessing for EasyOCR — NO binarization.
        EasyOCR handles its own preprocessing; we only upscale + mild enhance.
        """
        # Keep color info if available (EasyOCR handles RGB)
        if image.mode not in ('RGB', 'L'):
            image = image.convert('RGB')

        # Upscale small images
        width, height = image.size
        if width < 1200:
            ratio = 1200 / width
            image = image.resize((int(width * ratio), int(height * ratio)), Image.LANCZOS)

        # Mild contrast boost
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(1.3)

        # Mild sharpening
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(1.5)

        return image

    def _preprocess_heavy(self, image):
        """
        Heavy preprocessing for Tesseract — includes binarization.
        """
        # Step 1: Convert to grayscale
        if image.mode != 'L':
            gray = image.convert('L')
        else:
            gray = image.copy()

        # Step 2: Upscale small images for better OCR
        width, height = gray.size
        if width < 1500:
            ratio = 1500 / width
            gray = gray.resize((int(width * ratio), int(height * ratio)), Image.LANCZOS)

        # Step 3: Noise removal (median filter)
        gray = gray.filter(ImageFilter.MedianFilter(size=3))

        # Step 4: Contrast enhancement (CLAHE-like via equalize + contrast)
        gray = ImageOps.autocontrast(gray, cutoff=1)
        enhancer = ImageEnhance.Contrast(gray)
        gray = enhancer.enhance(1.8)

        # Step 5: Sharpening
        enhancer = ImageEnhance.Sharpness(gray)
        gray = enhancer.enhance(2.0)

        # Step 6: Adaptive thresholding (binarization)
        # Use a simple Otsu-like approach with PIL
        if NUMPY_AVAILABLE:
            arr = np.array(gray)
            # Otsu threshold
            threshold = self._otsu_threshold(arr)
            arr = ((arr > threshold) * 255).astype(np.uint8)
            gray = Image.fromarray(arr)
        else:
            # Simple threshold at 128
            gray = gray.point(lambda x: 255 if x > 128 else 0)

        return gray

    def _otsu_threshold(self, image_array):
        """Compute Otsu's threshold for binarization."""
        hist, _ = np.histogram(image_array.flatten(), bins=256, range=(0, 256))
        total = image_array.size
        sum_total = np.dot(np.arange(256), hist)

        sum_bg = 0.0
        weight_bg = 0
        max_variance = 0
        threshold = 0

        for t in range(256):
            weight_bg += hist[t]
            if weight_bg == 0:
                continue
            weight_fg = total - weight_bg
            if weight_fg == 0:
                break
            sum_bg += t * hist[t]
            mean_bg = sum_bg / weight_bg
            mean_fg = (sum_total - sum_bg) / weight_fg
            variance = weight_bg * weight_fg * (mean_bg - mean_fg) ** 2
            if variance > max_variance:
                max_variance = variance
                threshold = t

        return threshold

    def _post_process_ocr(self, text):
        """
        Post-processing corrections for common OCR errors.
        """
        if not text:
            return text

        # Fix common OCR misreads
        # l/1/I confusion near question numbers
        text = re.sub(r'(?i)\bQl\b', 'Q1', text)
        text = re.sub(r'(?i)\bQ\.l\b', 'Q.1', text)
        text = re.sub(r'(?i)\bQll\b', 'Q11', text)

        # Fix "0" misread as "O" near question numbers (e.g., "Q1O" -> "Q10")
        text = re.sub(r'(?i)\bQ(\d)O\b', r'Q\g<1>0', text)

        # Fix pipe characters misread
        text = text.replace('|', 'l')

        # Normalize bracket-like OCR artifacts around sub-question letters
        # e.g., "[A)" or "{a)" -> "(A)" or "a)"
        text = re.sub(r'\[([A-Za-z])\)', r'(\1)', text)
        text = re.sub(r'\{([A-Za-z])\)', r'(\1)', text)

        # Normalize dashes
        text = re.sub(r'[–—−]', '-', text)

        # Clean up excessive whitespace within lines (keep newlines)
        text = re.sub(r'[^\S\n]+', ' ', text)

        # Remove excessive blank lines
        text = re.sub(r'\n{3,}', '\n\n', text)

        return text

    # ================================================================
    # TEXT CLEANING
    # ================================================================

    def _clean_text(self, text):
        """Clean and normalize extracted text."""
        text = re.sub(r'[–—−]', '-', text)
        text = re.sub(r'[^\S\n]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    # ================================================================
    # ANSWER STRUCTURE PARSING
    # ================================================================

    def _parse_answer_structure(self, text):
        """
        Parse student answer text into structured data.

        Detects main question numbers and sub-question labels,
        then maps each answer text to its Q#.Sub label.

        Returns:
            dict mapping Q# keys to answer data
        """
        # Strategy 1: Try combined Q+Sub pattern first (e.g. "Q1 A)", "Q1.A", "1.a)")
        combined = self._try_combined_q_sub_split(text)
        if combined:
            return combined

        # Strategy 2: Split into main question blocks, then detect subs within each
        question_blocks = self._split_into_answer_blocks(text)

        if not question_blocks:
            # If no question numbers found, treat entire text as Q1
            question_blocks = [{'number': 1, 'raw': text}]

        structure = {}
        for block in question_blocks:
            q_key = f"Q{block['number']}"
            q_data = self._parse_answer_block(block['raw'], block['number'])
            structure[q_key] = q_data

        return structure

    def _try_combined_q_sub_split(self, text):
        """
        Detect combined Q+Sub patterns where the student writes:
        Q1 A) answer...
        Q1 B) answer...
        Q2 A) answer...
        etc.

        This handles the case where each sub-question has its own Q prefix.
        Returns structured dict or None if pattern not found.
        """
        # Patterns matching: Q1 A), Q1.A), Q1A), Q.1 A), Q1 a., Q1(a), 1.A), 1 A) etc.
        # IMPORTANT: Use [^\S\n]* instead of \s* between Q# and sub-label
        # to avoid matching across newlines (Q and sub must be on same line)
        combined_patterns = [
            # Q1 A) / Q1.A) / Q1 A. / Q1 A: / Q.1 A) / Q 1 A)
            r'(?:^|\n)[^\S\n]*Q\.?[^\S\n]*(\d+)[^\S\n]*[.):\-]?[^\S\n]*([A-Za-z])[^\S\n]*[.):\-][^\S\n]*',
            # Q1(A) / Q1 (A) / Q.1(A)
            r'(?:^|\n)[^\S\n]*Q\.?[^\S\n]*(\d+)[^\S\n]*[.):\-]?[^\S\n]*\(([A-Za-z])\)[^\S\n]*',
            # 1.A) / 1.a) / 1 A) / 1 a.
            r'(?:^|\n)[^\S\n]*(\d+)[^\S\n]*\.[^\S\n]*([A-Za-z])[^\S\n]*[.):\-][^\S\n]*',
            # 1(A) / 1 (a)
            r'(?:^|\n)[^\S\n]*(\d+)[^\S\n]*\(([A-Za-z])\)[^\S\n]*',
        ]

        for pattern in combined_patterns:
            matches = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
            if len(matches) < 2:
                continue

            # Validate: must have at least 2 different question numbers
            q_nums = set()
            entries = []
            for m in matches:
                try:
                    q_num = int(m.group(1))
                    sub = m.group(2).upper()
                    if 1 <= q_num <= 50:
                        q_nums.add(q_num)
                        entries.append({'match': m, 'q_num': q_num, 'sub': sub})
                except (ValueError, IndexError):
                    continue

            # Need at least 2 entries total to consider this pattern valid
            if len(entries) < 2:
                continue

            # Extract text for each entry
            structure = {}
            for i, entry in enumerate(entries):
                start = entry['match'].end()
                end = entries[i + 1]['match'].start() if i + 1 < len(entries) else len(text)
                answer_text = text[start:end].strip()

                q_key = f"Q{entry['q_num']}"
                if q_key not in structure:
                    structure[q_key] = {'total_sub_answers': 0, 'answers': {}}

                structure[q_key]['answers'][entry['sub']] = answer_text
                structure[q_key]['total_sub_answers'] = len(structure[q_key]['answers'])

            # Validate: should have extracted meaningful text and
            # at least one Q must have multiple subs (otherwise it's just Q-level)
            total_answers = sum(len(v['answers']) for v in structure.values())
            has_multi_sub = any(len(v['answers']) > 1 for v in structure.values())
            if total_answers >= 2 and has_multi_sub:
                return structure

        return None

    def _split_into_answer_blocks(self, text):
        """
        Split student answer text into main question blocks.
        Tries multiple patterns in priority order.
        """
        # Strategy 1: Q1 / Q.1 / Q1) / Q 1. / Q1: (with optional sub-label following)
        blocks = self._split_by_answer_pattern(
            text,
            r'(?:^|\n)\s*Q\.?\s*(\d+)\s*[.):\-]?\s*(?![A-Za-z]\s*[.):\-])'
        )
        if blocks and len(blocks) >= 1:
            return blocks

        # Strategy 1b: Q1 without strict lookahead (broader match)
        blocks = self._split_by_answer_pattern(
            text,
            r'(?:^|\n)\s*Q\.?\s*(\d+)\s*[.):\-]?\s*'
        )
        if blocks and len(blocks) >= 1:
            return blocks

        # Strategy 2: "Question 1" / "QUESTION 1"
        blocks = self._split_by_answer_pattern(
            text,
            r'(?:^|\n)\s*[Qq][Uu][Ee][Ss][Tt][Ii][Oo][Nn]\s*[#:.\-\s]*(\d+)\s*[.):\-]?\s*'
        )
        if blocks and len(blocks) >= 1:
            return blocks

        # Strategy 3: "Ans 1" / "Answer 1" / "Ans.1"
        blocks = self._split_by_answer_pattern(
            text,
            r'(?:^|\n)\s*(?:Ans(?:wer)?)\s*\.?\s*(\d+)\s*[.):\-]?\s*'
        )
        if blocks and len(blocks) >= 1:
            return blocks

        # Strategy 4: Number at start of line: 1. / 1) / 1:
        blocks = self._split_by_answer_pattern(
            text,
            r'(?:^|\n)\s*(\d+)\s*[.)]\s+'
        )
        if blocks and len(blocks) >= 1:
            return blocks

        return []

    def _split_by_answer_pattern(self, text, pattern):
        """
        Split text by a regex pattern capturing question numbers.
        Returns list of {'number': int, 'raw': str} or empty list.
        """
        matches = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
        if not matches:
            return []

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

        # Check reasonable sequentiality
        numbers = [v['number'] for v in valid]
        if numbers[0] > 10:
            return []

        # Deduplicate: keep first occurrence
        seen = {}
        deduped = []
        for v in valid:
            if v['number'] not in seen:
                seen[v['number']] = True
                deduped.append(v)

        blocks = []
        for i, v in enumerate(deduped):
            start = v['match'].end()
            end = deduped[i + 1]['match'].start() if i + 1 < len(deduped) else len(text)
            raw = text[start:end].strip()
            if raw:
                blocks.append({'number': v['number'], 'raw': raw})

        return blocks

    def _parse_answer_block(self, block_text, q_number):
        """
        Parse a single question answer block to detect sub-answers.

        Returns:
            dict with sub-question labels and answer texts
        """
        sub_answers = self._detect_sub_answers(block_text)

        if sub_answers:
            answers = {}
            for sa in sub_answers:
                answers[sa['label']] = sa['text']
            return {
                'total_sub_answers': len(sub_answers),
                'answers': answers
            }
        else:
            # No sub-questions — entire block is the answer
            clean_text = block_text.strip()
            # Remove leading label if present (e.g. "Ans:" at start)
            clean_text = re.sub(r'^(?:Ans(?:wer)?)\s*[:.]\s*', '', clean_text, flags=re.IGNORECASE)
            return {
                'total_sub_answers': 1,
                'answers': {
                    'A': clean_text
                }
            }

    def _detect_sub_answers(self, text):
        """
        Detect sub-answer labels in multiple formats.
        Returns list of {'label': str, 'text': str}.
        """
        strategies = [
            self._try_letter_sub_answers,      # (a)/(A), a), A., etc.
            self._try_roman_sub_answers,        # (i), i), etc.
            self._try_dotted_numeric_sub,       # Q1.A or 1.A / 1.a patterns
            self._try_numeric_sub_answers,      # (1), 1), 1. within a block
        ]

        for strategy in strategies:
            result = strategy(text)
            # Accept even a single sub-answer if detected
            if len(result) >= 1:
                return result

        return []

    def _try_letter_sub_answers(self, text):
        """Detect A), (A), A. patterns."""
        patterns = [
            r'\(([A-Za-z])\)\s*',           # (a) or (A)
            r'(?:^|\n)\s*([A-Za-z])\)\s*',  # a) or A)
            r'(?:^|\n)\s*([A-Za-z])\.\s+',  # a. or A.
            r'(?:^|\n)\s*([A-Za-z])\s*[:\-]\s+',  # a: or A- or A :
        ]
        for pattern in patterns:
            result = self._extract_sub_by_pattern(text, pattern)
            if len(result) >= 1:
                return result
        return []

    def _try_roman_sub_answers(self, text):
        """Detect (i), i), i. patterns with roman numeral labels."""
        roman_to_letter = {
            'i': 'A', 'ii': 'B', 'iii': 'C', 'iv': 'D',
            'v': 'E', 'vi': 'F', 'vii': 'G', 'viii': 'H',
            'ix': 'I', 'x': 'J'
        }
        patterns = [
            r'\((i{1,4}|iv|v|vi{0,3}|ix|x)\)\s*',
            r'(?:^|\n)\s*(i{1,4}|iv|v|vi{0,3}|ix|x)\)\s*',
            r'(?:^|\n)\s*(i{1,4}|iv|v|vi{0,3}|ix|x)\.\s+',
        ]
        for pattern in patterns:
            matches = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
            if len(matches) >= 1:
                subs = []
                for i, m in enumerate(matches):
                    roman = m.group(1).lower()
                    label = roman_to_letter.get(roman, roman.upper())
                    start = m.end()
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                    sub_text = text[start:end].strip()
                    if sub_text:
                        subs.append({'label': label, 'text': sub_text})
                if len(subs) >= 1:
                    return subs
        return []

    def _try_dotted_numeric_sub(self, text):
        """Detect patterns like 1.A, 1.a, Q1.A within answer blocks."""
        pattern = r'(?:^|\n)\s*(?:Q?\d+\.)?([A-Za-z])\s*[.):]?\s*'
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if len(matches) < 1:
            return []

        # Filter to sequential letters
        filtered = self._filter_sequential_letters(matches)
        if len(filtered) < 1:
            return []

        subs = []
        for i, m in enumerate(filtered):
            label = m.group(1).upper()
            start = m.end()
            end = filtered[i + 1].start() if i + 1 < len(filtered) else len(text)
            sub_text = text[start:end].strip()
            if sub_text:
                subs.append({'label': label, 'text': sub_text})
        return subs

    def _try_numeric_sub_answers(self, text):
        """Detect (1), 1), 1. numbered sub-answers."""
        patterns = [
            r'\((\d+)\)\s*',
            r'(?:^|\n)\s*(\d+)\)\s+',
        ]
        for pattern in patterns:
            matches = list(re.finditer(pattern, text, re.MULTILINE))
            if len(matches) >= 1:
                subs = []
                for i, m in enumerate(matches):
                    num = int(m.group(1))
                    if num > 26:
                        continue
                    label = chr(64 + num)  # 1→A, 2→B, etc.
                    start = m.end()
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                    sub_text = text[start:end].strip()
                    if sub_text:
                        subs.append({'label': label, 'text': sub_text})
                if len(subs) >= 1:
                    return subs
        return []

    def _extract_sub_by_pattern(self, text, pattern):
        """Extract sub-answers by a letter-capturing pattern."""
        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if len(matches) < 1:
            return []

        filtered = self._filter_sequential_letters(matches)
        if len(filtered) < 1:
            return []

        subs = []
        for i, m in enumerate(filtered):
            label = m.group(1).upper()
            start = m.end()
            end = filtered[i + 1].start() if i + 1 < len(filtered) else len(text)
            sub_text = text[start:end].strip()
            if sub_text:
                subs.append({'label': label, 'text': sub_text})
        return subs

    def _filter_sequential_letters(self, matches):
        """Keep only sequential letter matches (a,b,c... or A,B,C...).
        Tolerant of OCR errors — allows up to 2 letter gaps."""
        if not matches:
            return []

        filtered = []
        expected_ord = None

        for m in matches:
            letter = m.group(1).upper()
            if len(letter) != 1 or not letter.isalpha():
                continue
            if expected_ord is None:
                # Accept starting from A, B, or C (OCR might miss the first label)
                if letter in ('A', 'B', 'C'):
                    filtered.append(m)
                    expected_ord = ord(letter) + 1
            else:
                if ord(letter) == expected_ord:
                    filtered.append(m)
                    expected_ord += 1
                elif ord(letter) > expected_ord and ord(letter) <= expected_ord + 2:
                    # Allow up to 2-letter gap (OCR may miss labels)
                    filtered.append(m)
                    expected_ord = ord(letter) + 1
                elif ord(letter) > expected_ord + 2:
                    break

        return filtered

    # ================================================================
    # SUMMARY BUILDER
    # ================================================================

    def _build_summary(self, structure):
        """Build a summary of the parsed answer structure."""
        total_questions = len(structure)
        total_answers = 0
        question_list = []

        for q_key, q_data in structure.items():
            num_subs = q_data.get('total_sub_answers', 0)
            total_answers += num_subs
            labels = list(q_data.get('answers', {}).keys())
            question_list.append({
                'question': q_key,
                'sub_answers': num_subs,
                'labels': labels
            })

        return {
            'total_questions': total_questions,
            'total_answers': total_answers,
            'questions': question_list
        }
