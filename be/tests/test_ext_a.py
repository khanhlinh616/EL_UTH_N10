import json
from pathlib import Path

from app.core.schema import DocType
from app.ext.a import RuleExtractor


def _sample_ocr() -> dict:
    return {
        "pages": [
            {
                "page": 1,
                "width": 900,
                "height": 1100,
                "words": [
                    {"text": "Invoice", "bbox": [50, 90, 110, 110], "conf": 0.95, "page": 1},
                    {"text": "No:", "bbox": [115, 90, 145, 110], "conf": 0.96, "page": 1},
                    {"text": "INV-2026-01", "bbox": [200, 90, 310, 110], "conf": 0.92, "page": 1},
                    {"text": "Inv", "bbox": [50, 130, 80, 150], "conf": 0.90, "page": 1},
                    {"text": "#:", "bbox": [85, 130, 105, 150], "conf": 0.90, "page": 1},
                    {"text": "INV-ALT", "bbox": [200, 130, 280, 150], "conf": 0.85, "page": 1},
                    {"text": "Date:", "bbox": [50, 170, 100, 190], "conf": 0.94, "page": 1},
                    {"text": "2026-03-05", "bbox": [200, 170, 300, 190], "conf": 0.94, "page": 1},
                    {"text": "Total", "bbox": [50, 210, 90, 230], "conf": 0.93, "page": 1},
                    {"text": "Amount:", "bbox": [95, 210, 160, 230], "conf": 0.93, "page": 1},
                    {"text": "1,250.50", "bbox": [200, 210, 290, 230], "conf": 0.91, "page": 1},
                ],
            }
        ],
        "text": "Invoice No: INV-2026-01\nInv #: INV-ALT\nDate: 2026-03-05\nTotal Amount: 1,250.50",
    }


def test_rule_extractor_priority_and_fr05_contract():
    ext = RuleExtractor()
    out = ext.extract(DocType.INVOICE, _sample_ocr())
    fmap = {f.key: f for f in out.fields}

    # First priority rule ("invoice no") wins over "inv #"
    assert fmap["invoice_no"].val_norm == "INV-2026-01"
    assert fmap["issue_date"].val_norm == "2026-03-05"
    assert fmap["total_amount"].val_norm == 1250.5
    assert fmap["po_no"].val_norm is None


def test_adding_rule_only_edits_config_file(tmp_path: Path):
    rules_file = tmp_path / "custom_rules.json"
    rules_file.write_text(
        json.dumps(
            {
                "invoice": {
                    "date_format": "yyyy-mm-dd",
                    "fields": {"po_no": ["custom po label"]},
                }
            }
        ),
        encoding="utf-8",
    )
    ocr = {
        "pages": [
            {
                "page": 1,
                "width": 500,
                "height": 500,
                "words": [
                    {"text": "Custom", "bbox": [10, 10, 60, 30], "conf": 0.9, "page": 1},
                    {"text": "PO", "bbox": [65, 10, 85, 30], "conf": 0.9, "page": 1},
                    {"text": "Label:", "bbox": [90, 10, 130, 30], "conf": 0.9, "page": 1},
                    {"text": "PO-999", "bbox": [140, 10, 210, 30], "conf": 0.95, "page": 1},
                ],
            }
        ],
        "text": "Custom PO Label: PO-999",
    }
    ext = RuleExtractor(rules_path=rules_file)
    out = ext.extract(DocType.INVOICE, ocr)
    fmap = {f.key: f for f in out.fields}
    assert fmap["po_no"].val_norm == "PO-999"
