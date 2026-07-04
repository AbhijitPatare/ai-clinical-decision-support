"""
OCR service. Extracts text from uploaded medical report files
(PDF or image) using Tesseract OCR via pytesseract.
"""
import io
from pathlib import Path
from typing import List

import pytesseract
from pdf2image import convert_from_path
from PIL import Image

from app.core.config import settings
from app.core.logging import logger

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}
SUPPORTED_PDF_EXTENSIONS = {".pdf"}


def extract_text_from_image(image_path: str) -> str:
    image = Image.open(image_path)
    text = pytesseract.image_to_string(image)
    return text.strip()


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Converts each PDF page to an image and runs OCR on it.
    This handles scanned medical reports that have no embedded text layer,
    which is the common case for faxed/scanned clinical documents.
    """
    pages = convert_from_path(pdf_path, dpi=300)
    page_texts: List[str] = []
    for i, page_image in enumerate(pages):
        text = pytesseract.image_to_string(page_image)
        page_texts.append(f"--- Page {i + 1} ---\n{text.strip()}")
    return "\n\n".join(page_texts)


def extract_text(file_path: str) -> str:
    """Dispatch to the correct extractor based on file extension."""
    ext = Path(file_path).suffix.lower()
    logger.info(f"Running OCR on {file_path} (ext={ext})")

    if ext in SUPPORTED_PDF_EXTENSIONS:
        return extract_text_from_pdf(file_path)
    if ext in SUPPORTED_IMAGE_EXTENSIONS:
        return extract_text_from_image(file_path)

    raise ValueError(f"Unsupported file type for OCR: {ext}")
