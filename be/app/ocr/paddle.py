"""FR-04: PaddleOCR runner with direct PDF text-layer support (PaddleOCR 2.x & 3.x)."""

import importlib.util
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

_PADDLE_INSTANCE: Any = None


def _get_paddle():
    global _PADDLE_INSTANCE
    if _PADDLE_INSTANCE is not None:
        return _PADDLE_INSTANCE
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    if importlib.util.find_spec("torch") is not None:
        try:
            import torch  # noqa: F401
        except ImportError:
            pass
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise AppError(
            "OCR_ENGINE_MISSING",
            detail=f"PaddleOCR import failed: {exc}",
            engine="PaddleOCR",
            method="B/C",
            alt="Tesseract",
        ) from exc

    try:
        # PaddleOCR 3.x API (disable mkldnn to avoid Paddle 3.3 PIR oneDNN NotImplementedError)
        _PADDLE_INSTANCE = PaddleOCR(
            lang="en",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            enable_mkldnn=False,
        )
    except TypeError:
        # Fallback for PaddleOCR 2.x API
        use_gpu = os.getenv("CK_PADDLE_USE_GPU", "false").lower() == "true"
        try:
            _PADDLE_INSTANCE = PaddleOCR(
                use_angle_cls=True, lang="en", use_gpu=use_gpu, show_log=False
            )
        except Exception as exc:
            raise AppError(
                "OCR_ENGINE_MISSING",
                detail=f"PaddleOCR init failed: {exc}",
                engine="PaddleOCR",
                method="B/C",
                alt="Tesseract",
            ) from exc
    except Exception as exc:
        raise AppError(
            "OCR_ENGINE_MISSING",
            detail=f"PaddleOCR init failed: {exc}",
            engine="PaddleOCR",
            method="B/C",
            alt="Tesseract",
        ) from exc
    return _PADDLE_INSTANCE


def _extract_lines_from_paddle(ocr: Any, arr: Any) -> list[tuple[list[list[float]], str, float]]:
    if hasattr(ocr, "predict"):
        raw_res = ocr.predict(arr) or []
        out: list[tuple[list[list[float]], str, float]] = []
        for page_res in raw_res:
            texts = page_res.get("rec_texts", []) if hasattr(page_res, "get") else []
            scores = page_res.get("rec_scores", []) if hasattr(page_res, "get") else []
            polys = page_res.get("rec_polys", []) if hasattr(page_res, "get") else []
            for pts, txt, conf in zip(polys, texts, scores, strict=False):
                poly_list = [[float(p[0]), float(p[1])] for p in pts]
                out.append((poly_list, str(txt), float(conf)))
        return out

    raw_res = ocr.ocr(arr, cls=True) or []
    lines = raw_res[0] if raw_res and isinstance(raw_res[0], list) else []
    return [(entry[0], str(entry[1][0]), float(entry[1][1])) for entry in lines]


def run_paddle(file_path: str, mime_type: str, dpi: int = 200) -> tuple[dict[str, Any], float]:
    t0 = time.perf_counter()
    is_pdf = mime_type == "application/pdf" or Path(file_path).suffix.lower() == ".pdf"
    text_pages: list[dict[str, Any] | None] = (
        extract_pdf_text_pages(file_path, dpi=dpi) if is_pdf else []
    )
    if is_pdf and text_pages and all(p is not None for p in text_pages):
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return build_ocr_result([p for p in text_pages if p is not None]), elapsed_ms

    ocr = _get_paddle()
    import numpy as np

    try:
        images = load_page_images(file_path, mime_type, dpi=dpi)
        pages_out: list[dict[str, Any]] = []
        for page_idx, img in enumerate(images, start=1):
            if is_pdf and page_idx - 1 < len(text_pages) and text_pages[page_idx - 1] is not None:
                pages_out.append(text_pages[page_idx - 1])  # type: ignore[arg-type]
                continue
            w, h = img.size
            arr = np.array(img)
            words: list[dict[str, Any]] = []
            for pts, txt, conf in _extract_lines_from_paddle(ocr, arr):
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                line_bbox = clamp_bbox([min(xs), min(ys), max(xs), max(ys)], w, h)
                tokens = (txt or "").strip().split()
                if not tokens:
                    continue
                step_w = (line_bbox[2] - line_bbox[0]) / max(1, len(tokens))
                for ti, tok in enumerate(tokens):
                    tx1 = line_bbox[0] + ti * step_w
                    tx2 = tx1 + step_w
                    words.append(
                        {
                            "text": tok,
                            "bbox": clamp_bbox([tx1, line_bbox[1], tx2, line_bbox[3]], w, h),
                            "conf": max(0.0, min(1.0, float(conf))),
                            "page": page_idx,
                        }
                    )
            pages_out.append({"page": page_idx, "width": w, "height": h, "words": words})
    except AppError:
        raise
    except Exception as exc:
        raise AppError("OCR_FAILED", detail=f"PaddleOCR failed: {exc}", name=file_path) from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return build_ocr_result(pages_out), elapsed_ms
