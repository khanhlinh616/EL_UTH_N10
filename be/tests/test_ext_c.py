import json

import pytest
from app.core.errors import AppError
from app.core.schema import DocType
from app.ext.c import LLMExtractor


def _ocr_sample() -> dict:
    return {
        "pages": [
            {
                "page": 1,
                "width": 900,
                "height": 1100,
                "words": [
                    {"text": "INV-2026-01", "bbox": [200, 90, 310, 110], "conf": 0.96, "page": 1},
                    {"text": "2026-03-05", "bbox": [200, 130, 300, 150], "conf": 0.94, "page": 1},
                ],
            }
        ],
        "text": "Invoice No: INV-2026-01 Date: 2026-03-05",
    }


def test_llm_extractor_retries_exact_n_times_on_bad_json():
    calls = 0

    def bad_caller(_p, _m, _t, _to):
        nonlocal calls
        calls += 1
        return "{not valid json"

    ext = LLMExtractor(caller=bad_caller, max_retries=2)
    with pytest.raises(AppError) as exc_info:
        ext.extract(DocType.INVOICE, _ocr_sample())
    assert exc_info.value.code == "LLM_EXTRACT_FAILED"
    assert calls == 3  # 1 initial + 2 retries


def test_llm_extractor_null_missing_and_not_in_ocr_flag():
    def fake_caller(_p, _m, _t, _to):
        return json.dumps(
            {
                "fields": {
                    "invoice_no": "INV-2026-01",
                    "issue_date": "2026-03-05",
                    "seller": "HALLUCINATED CORP",
                    "buyer": None,
                },
                "items": [],
            }
        )

    ext = LLMExtractor(caller=fake_caller, max_retries=1)
    out = ext.extract(DocType.INVOICE, _ocr_sample())
    fmap = {f.key: f for f in out.fields}

    assert fmap["invoice_no"].val_norm == "INV-2026-01"
    assert fmap["invoice_no"].bbox == [200, 90, 310, 110]
    assert fmap["buyer"].val_norm is None
    assert fmap["seller"].val_norm == "HALLUCINATED CORP"
    assert fmap["seller"].bbox is None
    assert "seller" in ext.not_in_ocr_fields
