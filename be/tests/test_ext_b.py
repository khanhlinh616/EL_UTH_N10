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
    assert exc_info.value.code == "MODEL_B_MISSING"
    assert "phương pháp B" in exc_info.value.message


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

    scaled = scale_bbox_to_1000([200, 90, 290, 110], width=1000, height=1000)
    assert scaled == [200, 90, 290, 110]
