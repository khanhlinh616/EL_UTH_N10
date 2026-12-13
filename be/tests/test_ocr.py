from pathlib import Path
from unittest.mock import patch

import fitz
import pytest
from app.core.errors import AppError
from app.ocr import paddle as paddle_mod
from app.ocr import tess as tess_mod


def _make_3page_pdf(path: Path) -> None:
    doc = fitz.open()
    for i in range(1, 4):
        page = doc.new_page(width=400, height=600)
        page.insert_text((50, 80), f"Invoice Page {i}")
    doc.save(str(path))
    doc.close()


def test_tesseract_3page_pdf_structure_bbox_and_conf(tmp_path: Path):
    pdf = tmp_path / "three.pdf"
    _make_3page_pdf(pdf)

    fake_dict = {
        "text": ["Invoice", "INV-1"],
        "conf": ["95", "88"],
        "left": [10, 100],
        "top": [20, 20],
        "width": [50, 60],
        "height": [20, 20],
    }
    with patch("pytesseract.image_to_data", return_value=fake_dict):
        res, ms = tess_mod.run_tesseract(str(pdf), "application/pdf", dpi=72)

    assert ms >= 0.0
    assert len(res["pages"]) == 3
    for p_idx, page in enumerate(res["pages"], start=1):
        assert page["page"] == p_idx
        for w in page["words"]:
            assert w["page"] == p_idx
            assert 0.0 <= w["conf"] <= 1.0
            assert 0.0 <= w["bbox"][0] <= w["bbox"][2] <= page["width"]
            assert 0.0 <= w["bbox"][1] <= w["bbox"][3] <= page["height"]


def test_paddle_unavailable_raises_clear_error(tmp_path: Path):
    pdf = tmp_path / "one.pdf"
    _make_3page_pdf(pdf)
    with patch.object(paddle_mod, "_PADDLE_INSTANCE", None):
        with patch.dict("sys.modules", {"paddleocr": None}):
            with pytest.raises(AppError) as exc_info:
                paddle_mod.run_paddle(str(pdf), "application/pdf")
    assert exc_info.value.code == "OCR_ENGINE_MISSING"
    assert "PaddleOCR" in exc_info.value.message
