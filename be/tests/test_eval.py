import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from eval import (
    compute_extraction_f1,
    evaluate_error_detection,
    normalized_similarity,
    summarize_timings,
    write_eval_table_to_markdown,
)


def test_fr21_hand_calculated_f1():
    # Docx FR-21 example: 10 non-null GT fields -> 7 right, 1 wrong, 2 null
    # Expected: TP=7, FP=1, FN=3, precision=0.875, recall=0.7
    gt = {f"f{i}": f"val_{i}" for i in range(10)}
    pred = {f"f{i}": f"val_{i}" for i in range(7)}
    pred["f7"] = "WRONG"
    pred["f8"] = None
    pred["f9"] = None

    res = compute_extraction_f1(
        [
            {
                "doc_type": "invoice",
                "template": "tpl_0",
                "status": "done",
                "gt_fields": gt,
                "pred_fields": pred,
            }
        ]
    )
    assert res["tp"] == 7
    assert res["fp"] == 1
    assert res["fn"] == 3
    assert abs(res["precision"] - 0.875) < 1e-9
    assert abs(res["recall"] - 0.7) < 1e-9
    assert abs(res["null_rate"] - 0.2) < 1e-9
    assert res["doc_exact_match"] == 0.0
    assert 0.7 <= res["avg_similarity"] < 0.8
    assert abs(res["macro_f1"] - 0.7) < 1e-9
    assert normalized_similarity("abc", "abx") == pytest.approx(2.0 / 3.0)


def test_fr22_error_detection_and_false_alarm():
    clean_docs = {
        "invoice": {
            "doc_id": "invoice",
            "status": "done",
            "fields": {
                "invoice_no": "INV-1",
                "issue_date": "2026-01-01",
                "seller": "A",
                "buyer": "B",
                "currency": "USD",
                "total_amount": 100.0,
            },
            "items": [
                {
                    "description": "X",
                    "qty": 10.0,
                    "unit": "pcs",
                    "unit_price": 10.0,
                    "amount": 100.0,
                }
            ],
            "norm_ok": {},
        },
        "packing_list": {
            "doc_id": "packing_list",
            "status": "done",
            "fields": {
                "packing_list_no": "PL-1",
                "issue_date": "2026-01-01",
                "invoice_no": "INV-1",
                "shipper": "A",
                "consignee": "B",
                "total_packages": 1.0,
                "total_qty": 10.0,
                "total_net_wt": 5.0,
                "total_gross_wt": 6.0,
            },
            "items": [
                {
                    "description": "X",
                    "qty": 10.0,
                    "unit": "pcs",
                    "packages": 1.0,
                    "net_wt": 5.0,
                    "gross_wt": 6.0,
                }
            ],
            "norm_ok": {},
        },
        "bill_of_lading": {
            "doc_id": "bill_of_lading",
            "status": "done",
            "fields": {
                "bl_no": "BL-1",
                "issue_date": "2026-01-01",
                "shipper": "A",
                "consignee": "B",
                "port_loading": "HCM",
                "port_discharge": "RTM",
                "total_packages": 1.0,
                "total_gross_wt": 6.0,
            },
            "items": [],
            "norm_ok": {},
        },
    }
    err_docs = {
        k: {
            **v,
            "fields": dict(v["fields"]),
            "items": [dict(it) for it in v["items"]],
        }
        for k, v in clean_docs.items()
    }
    err_docs["bill_of_lading"]["fields"]["total_gross_wt"] = 20.0

    out = evaluate_error_detection(
        [
            {"is_error": False, "error_labels": [], "docs_for_val": clean_docs},
            {
                "is_error": True,
                "error_labels": [{"rule_code": "WT_MISMATCH", "doc_type": "bill_of_lading"}],
                "docs_for_val": err_docs,
            },
        ]
    )
    assert out["detection_rate"] == 1.0
    assert out["false_alarm_rate"] == 0.0
    assert out["err_f1"] == 1.0


def test_fr23_timing_summary_excludes_warmup():
    stats = summarize_timings([10.0, 20.0, 30.0, 40.0, 100.0], warmup_ms=500.0)
    assert stats["avg_ms"] == 40.0
    assert stats["med_ms"] == 30.0
    assert stats["p95_ms"] == 100.0
    assert stats["min_ms"] == 10.0
    assert stats["max_ms"] == 100.0
    assert stats["docs_per_sec"] == 25.0
    assert stats["warmup_ms"] == 500.0


def test_eval_writes_markdown_table(tmp_path: Path):
    md = tmp_path / "evaluation.md"
    md.write_text("# Eval\n\n## Kết quả\n", encoding="utf-8")
    rows = [
        {
            "method": "A",
            "ocr_engine": "tesseract",
            "split": "test",
            "f1": 0.85,
            "precision": 0.9,
            "recall": 0.8,
            "err_det_rate": 0.75,
            "avg_ms": 120.5,
            "status": "done",
            "note": None,
        }
    ]
    write_eval_table_to_markdown(rows, md)
    text = md.read_text(encoding="utf-8")
    assert "| A | tesseract | test | 0.850 |" in text
    assert "<!-- EVAL_TABLE_START -->" in text
