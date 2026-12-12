import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.val.issue import validate_set
from gen import UNSEEN_TEST_TEMPLATES, generate_dataset


def test_gen_determinism_clean_gt_error_labels_and_splits(tmp_path: Path):
    d1 = tmp_path / "run1"
    d2 = tmp_path / "run2"

    s1 = generate_dataset(d1, num_sets=12, seed=123, noise_level="light", error_rate=0.4)
    s2 = generate_dataset(d2, num_sets=12, seed=123, noise_level="light", error_rate=0.4)

    assert s1 == s2

    # No set in more than one split
    train_set = set(s1["train"])
    val_set = set(s1["val"])
    test_set = set(s1["test"])
    assert not (train_set & val_set)
    assert not (train_set & test_set)
    assert not (val_set & test_set)

    # Check every generated set: bboxes inside page, clean GT = 0 errors, error GT matches labels
    for i in range(12):
        gt = json.loads((d1 / f"set_{i:04d}" / "gt.json").read_text(encoding="utf-8"))
        if gt["set_id"] in train_set or gt["set_id"] in val_set:
            assert gt["template"] not in UNSEEN_TEST_TEMPLATES

        val_input = {}
        for dtype, doc in gt["docs"].items():
            w, h = doc["page_size"]["w"], doc["page_size"]["h"]
            for bbox in doc["field_bboxes"].values():
                assert 0 <= bbox[0] < bbox[2] <= w
                assert 0 <= bbox[1] < bbox[3] <= h
            val_input[dtype] = {
                "doc_id": dtype,
                "status": "done",
                "fields": doc["fields"],
                "items": doc["items"],
                "norm_ok": {},
            }

        issues = validate_set(val_input)
        if not gt["is_error"]:
            assert issues == []
        else:
            expected_codes = {lb["rule_code"] for lb in gt["error_labels"]}
            actual_codes = {iss["code"] for iss in issues}
            assert expected_codes.issubset(actual_codes)
