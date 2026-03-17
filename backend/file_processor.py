"""
File Processor Module for the AI Answer Evaluation System.

Handles extraction of text content from various file formats:
- PDF files (using PyPDF2)
- DOCX files (using python-docx)
- TXT files (plain text)
- Image files (JPG, PNG) via OCR

Each file type has its own extraction method.
"""

import os
from backend.ocr_processor import OCRProcessor

# Try importing PDF library
try:
    from PyPDF2 import PdfReader
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# Try importing DOCX library
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

# Try importing pdf2image for scanned PDF OCR
try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False


class FileProcessor:
    """
    Processes uploaded files and extracts text content.
    Supports PDF, DOCX, TXT, and image formats.
    """

    # Supported file extensions
    SUPPORTED_EXTENSIONS = {'.pdf', '.docx', '.txt', '.jpg', '.jpeg', '.png'}

    def __init__(self):
        """Initialize file processor with OCR support."""
        self.ocr = OCRProcessor()

    def get_extension(self, filename):
        """Get file extension in lowercase."""
        return os.path.splitext(filename)[1].lower()

    def is_supported(self, filename):
        """Check if the file format is supported."""
        ext = self.get_extension(filename)
        return ext in self.SUPPORTED_EXTENSIONS

    def extract_text(self, file_path):
        """
        Extract text from a file based on its extension.

        Args:
            file_path: Path to the uploaded file

        Returns:
            Dictionary with extracted text and metadata
        """
        if not os.path.exists(file_path):
            return {
                'success': False,
                'text': '',
                'error': f'File not found: {file_path}',
                'format': 'unknown'
            }

        ext = self.get_extension(file_path)
        result = {
            'success': True,
            'text': '',
            'error': None,
            'format': ext.replace('.', ''),
            'file_path': file_path
        }

        try:
            if ext == '.txt':
                result['text'] = self._extract_from_txt(file_path)
            elif ext == '.pdf':
                result['text'] = self._extract_from_pdf(file_path)
            elif ext == '.docx':
                result['text'] = self._extract_from_docx(file_path)
            elif ext in {'.jpg', '.jpeg', '.png'}:
                result['text'] = self._extract_from_image(file_path)
            else:
                result['success'] = False
                result['error'] = f'Unsupported file format: {ext}'

            # Validate extracted text
            if result['success'] and not result['text'].strip():
                result['success'] = False
                result['error'] = 'No text could be extracted from the file'

        except Exception as e:
            result['success'] = False
            result['error'] = str(e)

        return result

    def _extract_from_txt(self, file_path):
        """
        Extract text from a plain text file.

        Args:
            file_path: Path to the TXT file

        Returns:
            Text content as string
        """
        # Try different encodings
        encodings = ['utf-8', 'latin-1', 'cp1252', 'ascii']

        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except (UnicodeDecodeError, UnicodeError):
                continue

        # Fallback: read with error handling
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()

    def _extract_from_pdf(self, file_path):
        """
        Extract text from a PDF file using PyPDF2.
        For each page: uses digital text if substantial (>= 50 chars),
        otherwise falls back to OCR for that page.

        Args:
            file_path: Path to the PDF file

        Returns:
            Concatenated text from all pages
        """
        if not PDF_AVAILABLE:
            return "[Error: PyPDF2 not installed. Run: pip install PyPDF2]"

        reader = PdfReader(file_path)
        num_pages = len(reader.pages)
        digital_pages = {}
        ocr_needed = []

        for page_num, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text and len(page_text.strip()) >= 50:
                digital_pages[page_num] = page_text
            else:
                ocr_needed.append(page_num)

        # If all pages had good digital text, return it
        if not ocr_needed:
            return '\n'.join(digital_pages[i] for i in range(num_pages))

        # If no digital text at all, OCR everything
        if not digital_pages:
            return self._ocr_pdf_pages(file_path)

        # Mixed: OCR only the pages that need it, merge with digital pages
        ocr_results = self._ocr_pdf_pages_dict(file_path, ocr_needed)
        text_parts = []
        for i in range(num_pages):
            if i in digital_pages:
                text_parts.append(digital_pages[i])
            elif i in ocr_results:
                text_parts.append(ocr_results[i])

        return '\n'.join(text_parts) if text_parts else self._ocr_pdf_pages(file_path)

    def _ocr_pdf_pages(self, file_path):
        """
        Convert scanned PDF pages to images and run OCR on each.

        Args:
            file_path: Path to the scanned PDF file

        Returns:
            OCR-extracted text from all pages
        """
        if PDF2IMAGE_AVAILABLE:
            try:
                images = convert_from_path(file_path, dpi=300)
                text_parts = []
                for i, img in enumerate(images):
                    page_text = self.ocr.extract_text_from_pil(img)
                    if page_text and not page_text.startswith('['):
                        text_parts.append(page_text)
                if text_parts:
                    return '\n'.join(text_parts)
            except Exception as e:
                pass  # Fall through to fitz attempt

        # Fallback: try PyMuPDF (fitz)
        try:
            import fitz
            doc = fitz.open(file_path)
            text_parts = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                pix = page.get_pixmap(dpi=300)
                from PIL import Image
                img = Image.frombytes('RGB', [pix.width, pix.height], pix.samples)
                page_text = self.ocr.extract_text_from_pil(img)
                if page_text and not page_text.startswith('['):
                    text_parts.append(page_text)
            doc.close()
            if text_parts:
                return '\n'.join(text_parts)
        except ImportError:
            pass
        except Exception:
            pass

        return '[OCR Error: Could not process scanned PDF. Install pdf2image and poppler, or PyMuPDF: pip install pdf2image PyMuPDF]'

    def _ocr_pdf_pages_dict(self, file_path, page_nums_needed):
        """
        OCR specific pages of a PDF and return {page_num: text} dict.

        Args:
            file_path: Path to the PDF file
            page_nums_needed: List of page numbers (0-indexed) that need OCR

        Returns:
            Dict mapping page number to extracted text
        """
        results = {}
        needed_set = set(page_nums_needed)

        # Try PyMuPDF first (can render individual pages)
        try:
            import fitz
            doc = fitz.open(file_path)
            for page_num in page_nums_needed:
                if page_num < len(doc):
                    page = doc[page_num]
                    pix = page.get_pixmap(dpi=300)
                    from PIL import Image
                    img = Image.frombytes('RGB', [pix.width, pix.height], pix.samples)
                    page_text = self.ocr.extract_text_from_pil(img)
                    if page_text and not page_text.startswith('['):
                        results[page_num] = page_text
            doc.close()
            if results:
                return results
        except (ImportError, Exception):
            pass

        # Fallback: pdf2image converts all pages, we pick the ones we need
        if PDF2IMAGE_AVAILABLE:
            try:
                images = convert_from_path(file_path, dpi=300)
                for page_num in page_nums_needed:
                    if page_num < len(images):
                        page_text = self.ocr.extract_text_from_pil(images[page_num])
                        if page_text and not page_text.startswith('['):
                            results[page_num] = page_text
            except Exception:
                pass

        return results

    def _extract_from_docx(self, file_path):
        """
        Extract text from a DOCX file using python-docx.

        Args:
            file_path: Path to the DOCX file

        Returns:
            Concatenated text from all paragraphs
        """
        if not DOCX_AVAILABLE:
            return "[Error: python-docx not installed. Run: pip install python-docx]"

        doc = Document(file_path)
        paragraphs = []

        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)

        return '\n'.join(paragraphs)

    def _extract_from_image(self, file_path):
        """
        Extract text from an image using Tesseract OCR.

        Args:
            file_path: Path to the image file (JPG, PNG)

        Returns:
            OCR-extracted text
        """
        return self.ocr.extract_text(file_path)

    def parse_questions_and_answers(self, text, delimiter='Q'):
        """
        Parse text into question-answer pairs.

        Expects format like:
        Q1. What is photosynthesis?
        Answer: Photosynthesis is...

        Q2. Explain osmosis.
        Answer: Osmosis is...

        Or numbered format:
        1. Question text
        Answer text

        Args:
            text: Full text content
            delimiter: Character used to mark question numbers

        Returns:
            List of dicts with 'question' and 'answer' keys
        """
        import re

        qa_pairs = []

        # Try pattern: Q1. or Q1: or Q1) or 1. or 1: or 1)
        # Split by question markers
        pattern = r'(?:Q\.?\s*)?(\d+)[.):]\s*(.*?)(?=(?:(?:Q\.?\s*)?\d+[.):]\s*)|$)'
        matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)

        if matches:
            for match in matches:
                q_num = int(match[0])
                content = match[1].strip()

                # Try to separate question from answer
                # Look for "Answer:", "Ans:", "A:" markers
                ans_pattern = r'(?:Answer|Ans|A)\s*[:.]?\s*(.*)'
                ans_match = re.search(ans_pattern, content, re.DOTALL | re.IGNORECASE)

                if ans_match:
                    question_text = content[:ans_match.start()].strip()
                    answer_text = ans_match.group(1).strip()
                else:
                    # The whole content is the answer (question might be in a separate file)
                    question_text = f"Question {q_num}"
                    answer_text = content

                qa_pairs.append({
                    'question_number': q_num,
                    'question_text': question_text,
                    'answer_text': answer_text
                })
        else:
            # If no pattern found, treat the entire text as one answer
            qa_pairs.append({
                'question_number': 1,
                'question_text': 'Question 1',
                'answer_text': text.strip()
            })

        return qa_pairs
