"""Shared OCR helpers: PDF text-layer extraction, PDF-to-image rendering, and FR-04 output."""

from pathlib import Path
from typing import Any

from PIL import Image


def load_page_images(file_path: str, mime_type: str, dpi: int = 200) -> list[Image.Image]:
    """Load an image or render each page of a PDF into PIL Images."""
    path = Path(file_path)
    if mime_type == "application/pdf" or path.suffix.lower() == ".pdf":
        import pymupdf

        doc = pymupdf.open(str(path))
        images: list[Image.Image] = []
        scale = dpi / 72.0
        matrix = pymupdf.Matrix(scale, scale)
        for page in doc:
            pix = page.get_pixmap(matrix=matrix)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            images.append(img)
        return images

    with Image.open(path) as img:
        return [img.convert("RGB")]


def extract_pdf_text_pages(
    file_path: str, dpi: int = 200, min_words: int = 5
) -> list[dict[str, Any] | None]:
    """Extract embedded text words per PDF page; return None for scanned pages needing OCR."""
    import pymupdf

    doc = pymupdf.open(str(file_path))
    scale = dpi / 72.0
    pages: list[dict[str, Any] | None] = []
    for page_idx, page in enumerate(doc, start=1):
        w_px = int(round(page.rect.width * scale))
        h_px = int(round(page.rect.height * scale))
        raw_words = page.get_text("words") or []
        words: list[dict[str, Any]] = []
        for item in raw_words:
            x0, y0, x1, y1, txt = item[0], item[1], item[2], item[3], (item[4] or "").strip()
            if not txt:
                continue
            words.append(
                {
                    "text": txt,
                    "bbox": clamp_bbox(
                        [x0 * scale, y0 * scale, x1 * scale, y1 * scale], w_px, h_px
                    ),
                    "conf": 1.0,
                    "page": page_idx,
                }
            )
        if len(words) >= min_words:
            pages.append({"page": page_idx, "width": w_px, "height": h_px, "words": words})
        else:
            pages.append(None)
    return pages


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
