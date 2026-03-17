"""
OCR Processor Module for the AI Answer Evaluation System.

Uses EasyOCR (primary) or Tesseract OCR (fallback) to extract text from
images and scanned documents. Supports JPG, PNG image formats.
"""

import os
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

# EasyOCR — primary OCR engine (no system binary needed)
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

# Tesseract — fallback OCR engine
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

# Lazy-loaded EasyOCR reader (heavy init, reuse across calls)
_easyocr_reader = None


def _get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None and EASYOCR_AVAILABLE:
        _easyocr_reader = easyocr.Reader(['en'], gpu=False)
    return _easyocr_reader


class OCRProcessor:
    """
    Handles text extraction from images using EasyOCR (primary)
    or Tesseract OCR (fallback).
    """

    def __init__(self, tesseract_path=None):
        if tesseract_path and TESSERACT_AVAILABLE:
            pytesseract.pytesseract.tesseract_cmd = tesseract_path

    def preprocess_image(self, image):
        """
        Preprocess image to improve OCR accuracy.

        Steps:
        1. Convert to grayscale
        2. Enhance contrast
        3. Apply sharpening filter
        4. Resize if too small

        Args:
            image: PIL Image object

        Returns:
            Preprocessed PIL Image object
        """
        # Convert to grayscale
        if image.mode != 'L':
            image = image.convert('L')

        # Enhance contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(2.0)

        # Sharpen the image
        image = image.filter(ImageFilter.SHARPEN)

        # Resize if image is too small (improves OCR accuracy)
        width, height = image.size
        if width < 1000:
            ratio = 1000 / width
            new_size = (int(width * ratio), int(height * ratio))
            image = image.resize(new_size, Image.LANCZOS)

        return image

    def _ocr_with_easyocr(self, image):
        """Run EasyOCR on a PIL Image. EasyOCR works best with original images."""
        reader = _get_easyocr_reader()
        if reader is None:
            return None
        # EasyOCR has its own preprocessing — feed it RGB, just upscale tiny images
        if image.mode not in ('RGB', 'L'):
            image = image.convert('RGB')
        width, height = image.size
        if width < 1000:
            ratio = 1000 / width
            image = image.resize((int(width * ratio), int(height * ratio)), Image.LANCZOS)
        img_array = np.array(image)
        results = reader.readtext(img_array, detail=1, paragraph=False)
        if not results:
            return None
        # Filter out very low confidence detections (garbage)
        results = [r for r in results if r[2] > 0.15]
        if not results:
            return None
        # Sort by Y-coordinate (top-to-bottom), then X (left-to-right)
        results.sort(key=lambda r: (min(p[1] for p in r[0]), min(p[0] for p in r[0])))
        # Group into lines based on vertical proximity
        lines = []
        current_line = []
        current_y = None
        for bbox, text, conf in results:
            top_y = min(p[1] for p in bbox)
            bot_y = max(p[1] for p in bbox)
            mid_y = (top_y + bot_y) / 2
            line_height = max(bot_y - top_y, 1)
            if current_y is not None and abs(mid_y - current_y) > line_height * 0.6:
                # New line — flush current
                current_line.sort(key=lambda x: min(p[0] for p in x[0]))
                lines.append(' '.join(t for _, t, _ in current_line))
                current_line = [(bbox, text, conf)]
                current_y = mid_y
            else:
                current_line.append((bbox, text, conf))
                current_y = mid_y if current_y is None else (current_y + mid_y) / 2
        if current_line:
            current_line.sort(key=lambda x: min(p[0] for p in x[0]))
            lines.append(' '.join(t for _, t, _ in current_line))
        text = '\n'.join(lines)
        return text if text.strip() else None

    def _ocr_with_tesseract(self, image):
        """Run Tesseract OCR on a PIL Image and return extracted text."""
        if not TESSERACT_AVAILABLE:
            return None
        try:
            custom_config = r'--oem 3 --psm 6'
            text = pytesseract.image_to_string(image, config=custom_config)
            return text.strip() if text else None
        except Exception:
            return None

    def extract_text(self, image_path):
        """Extract text from an image file."""
        if not os.path.exists(image_path):
            return f"[OCR Error: File not found: {image_path}]"

        try:
            image = Image.open(image_path)
            return self.extract_text_from_pil(image)
        except Exception as e:
            return f"[OCR Error: {str(e)}]"

    def extract_text_from_pil(self, image):
        """Extract text from a PIL Image object using EasyOCR → Tesseract fallback."""
        try:
            # EasyOCR works best with original images (has its own preprocessing)
            if EASYOCR_AVAILABLE:
                text = self._ocr_with_easyocr(image)
                if text:
                    return text

            # Tesseract needs our preprocessing (grayscale, contrast, sharpen)
            processed = self.preprocess_image(image)
            text = self._ocr_with_tesseract(processed)
            if text:
                return text

            return "[OCR Warning: No text could be extracted from the image]"
        except Exception as e:
            return f"[OCR Error: {str(e)}]"

    def is_available(self):
        """Check if any OCR engine is available."""
        if EASYOCR_AVAILABLE:
            return True
        if TESSERACT_AVAILABLE:
            try:
                pytesseract.get_tesseract_version()
                return True
            except Exception:
                return False
        return False
