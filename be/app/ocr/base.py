"""Shared OCR helpers: PDF-to-image rendering and unified FR-04 output structure."""

from pathlib import Path
from typing import Any

from PIL import Image


def load_page_images(file_path: str, mime_type: str, dpi: int = 200) -> list[Image.Image]:
    """Load an image or render each page of a PDF into PIL Images."""
    path = Path(file_path)
    if mime_type == "application/pdf" or path.suffix.lower() == ".pdf":
        import fitz

        doc = fitz.open(str(path))
        images: list[Image.Image] = []
        scale = dpi / 72.0
        matrix = fitz.Matrix(scale, scale)
        for page in doc:
            pix = page.get_pixmap(matrix=matrix)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            images.append(img)
        return images

    with Image.open(path) as img:
        return [img.convert("RGB")]


def clamp_bbox(bbox: list[float], width: int, height: int) -> list[float]:
    x1 = max(0.0, min(float(width), float(bbox[0])))
    y1 = max(0.0, min(float(height), float(bbox[1])))
    x2 = max(x1, min(float(width), float(bbox[2])))
    y2 = max(y1, min(float(height), float(bbox[3])))
    return [x1, y1, x2, y2]


def build_ocr_result(pages_words: list[dict[str, Any]]) -> dict[str, Any]:
    """Assemble standardized FR-04 OCR output across all engines."""
    full_lines: list[str] = []
    for p in pages_words:
        words_text = " ".join(w["text"] for w in p["words"] if w["text"])
        if words_text:
            full_lines.append(words_text)
    return {"pages": pages_words, "text": "\n".join(full_lines)}
