"""FR-04: Tesseract OCR runner with direct PDF text-layer support."""

import os
import time
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.ocr.base import (
    build_ocr_result,
    clamp_bbox,
    extract_pdf_text_pages,
    load_page_images,
)


def run_tesseract(file_path: str, mime_type: str, dpi: int = 200) -> tuple[dict[str, Any], float]:
    t0 = time.perf_counter()
    is_pdf = mime_type == "application/pdf" or Path(file_path).suffix.lower() == ".pdf"
    text_pages: list[dict[str, Any] | None] = (
        extract_pdf_text_pages(file_path, dpi=dpi) if is_pdf else []
    )
    if is_pdf and text_pages and all(p is not None for p in text_pages):
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return build_ocr_result([p for p in text_pages if p is not None]), elapsed_ms

    try:
        import pytesseract
        from pytesseract import Output
    except ImportError as exc:
        raise AppError(
            "OCR_ENGINE_MISSING",
            detail=f"pytesseract import failed: {exc}",
            engine="Tesseract",
            method="A",
            alt="PaddleOCR",
        ) from exc

    cmd = os.getenv("CK_TESSERACT_CMD", "tesseract")
    pytesseract.pytesseract.tesseract_cmd = cmd

    try:
        images = load_page_images(file_path, mime_type, dpi=dpi)
        pages_out: list[dict[str, Any]] = []
        for page_idx, img in enumerate(images, start=1):
            if is_pdf and page_idx - 1 < len(text_pages) and text_pages[page_idx - 1] is not None:
                pages_out.append(text_pages[page_idx - 1])  # type: ignore[arg-type]
                continue
            w, h = img.size
            data = pytesseract.image_to_data(img, output_type=Output.DICT)
            words: list[dict[str, Any]] = []
            n = len(data.get("text", []))
            for i in range(n):
                txt = (data["text"][i] or "").strip()
                if not txt:
                    continue
                conf_raw = float(data["conf"][i])
                conf = max(0.0, min(1.0, conf_raw / 100.0)) if conf_raw >= 0 else 0.0
                left = float(data["left"][i])
                top = float(data["top"][i])
                bw = float(data["width"][i])
                bh = float(data["height"][i])
                words.append(
                    {
                        "text": txt,
                        "bbox": clamp_bbox([left, top, left + bw, top + bh], w, h),
                        "conf": conf,
                        "page": page_idx,
                    }
                )
            pages_out.append({"page": page_idx, "width": w, "height": h, "words": words})
    except pytesseract.TesseractNotFoundError as exc:
        raise AppError(
            "OCR_ENGINE_MISSING",
            detail=f"Tesseract binary not found ({cmd}): {exc}",
            engine="Tesseract",
            method="A",
            alt="PaddleOCR",
        ) from exc
    except AppError:
        raise
    except Exception as exc:
        raise AppError("OCR_FAILED", detail=f"Tesseract failed: {exc}", name=file_path) from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return build_ocr_result(pages_out), elapsed_ms
