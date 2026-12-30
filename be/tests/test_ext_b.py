from pathlib import Path

import pytest
from app.core.errors import AppError
from app.core.schema import DocType
from app.ext.b import (
    LayoutLMv3Extractor,
    assign_bio_tags,
    decode_bio_entities,
    scale_bbox_to_1000,
    sliding_window_slices,
)


def test_missing_checkpoint_raises_clear_error(tmp_path: Path):
    ext = LayoutLMv3Extractor(model_dir=tmp_path / "missing_ckpt")
    with pytest.raises(AppError) as exc_info:
        ext.extract(DocType.INVOICE, {"pages": [], "text": ""})
    assert exc_info.value.code == "NO_CKPT"
    assert "Phương pháp B" in exc_info.value.message


def test_sliding_window_covers_all_words():
    slices = sliding_window_slices(total_len=700, max_len=256, stride=64)
    covered: set[int] = set()
    for s, e in slices:
        covered.update(range(s, e))
    assert covered == set(range(700))


def test_bio_tagging_and_decode_and_scale():
    words = [
        {"text": "Invoice", "bbox": [50, 90, 120, 110]},
        {"text": "INV-100", "bbox": [200, 90, 290, 110]},
        {"text": "2026-03-05", "bbox": [200, 130, 300, 150]},
    ]
    tags = assign_bio_tags(
        words,
        {"invoice_no": [195, 85, 295, 115], "issue_date": [195, 125, 305, 155]},
    )
    assert tags == ["O", "B-invoice_no", "B-issue_date"]

    entities = decode_bio_entities(words, tags, [0.9, 0.95, 0.92], page_num=1)
    assert entities["invoice_no"]["raw_text"] == "INV-100"
    assert entities["issue_date"]["raw_text"] == "2026-03-05"
    assert scale_bbox_to_1000([50, 100, 100, 200], 1000, 1000) == [50, 100, 100, 200]


def test_method_b_extracts_line_items_with_spatial_table_parser():
    ocr_data = {
        "pages": [
            {
                "page": 1,
                "width": 900,
                "height": 1100,
                "words": [
                    {"text": "Description", "bbox": [40, 200, 140, 220], "conf": 0.99},
                    {"text": "Qty", "bbox": [300, 200, 340, 220], "conf": 0.99},
                    {"text": "Unit", "bbox": [375, 200, 415, 220], "conf": 0.99},
                    {"text": "Unit", "bbox": [455, 200, 490, 220], "conf": 0.99},
                    {"text": "Price", "bbox": [494, 200, 535, 220], "conf": 0.99},
                    {"text": "Amount", "bbox": [600, 200, 670, 220], "conf": 0.99},
                    {"text": "Cotton", "bbox": [40, 235, 95, 255], "conf": 0.99},
                    {"text": "Shirt", "bbox": [100, 235, 145, 255], "conf": 0.99},
                    {"text": "10", "bbox": [305, 235, 330, 255], "conf": 0.99},
                    {"text": "pcs", "bbox": [382, 235, 415, 255], "conf": 0.99},
                    {"text": "5.00", "bbox": [472, 235, 515, 255], "conf": 0.99},
                    {"text": "50.00", "bbox": [602, 235, 655, 255], "conf": 0.99},
                    {"text": "TOTAL", "bbox": [40, 270, 100, 290], "conf": 0.99},
                    {"text": "10", "bbox": [305, 270, 330, 290], "conf": 0.99},
                    {"text": "50.00", "bbox": [602, 270, 655, 290], "conf": 0.99},
                ],
            }
        ],
        "text": "",
    }
    ext = LayoutLMv3Extractor()

    class _FakeModel:
        class config:
            id2label = {0: "O"}

        def __call__(self, **_kwargs):
            import torch

            class _Out:
                logits = torch.zeros((1, 1, 1))

            return _Out()

    class _FakeEnc(dict):
        def to(self, _device):
            return self

        def word_ids(self, batch_index=0):
            _ = batch_index
            return [None]

    ext._model = _FakeModel()
    ext._processor = lambda *_a, **_kw: _FakeEnc()
    ext.device = "cpu"

    out = ext.extract(DocType.INVOICE, ocr_data)
    assert len(out.items) == 1
    assert out.items[0].values["description"] == "Cotton Shirt"
    assert out.items[0].values["qty"] == 10.0
    assert out.items[0].values["unit_price"] == 5.0
    assert out.items[0].values["amount"] == 50.0

    scaled = scale_bbox_to_1000([200, 90, 290, 110], width=1000, height=1000)
    assert scaled == [200, 90, 290, 110]
