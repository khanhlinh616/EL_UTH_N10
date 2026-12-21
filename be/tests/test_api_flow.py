import io
from pathlib import Path

import pytest
from app.core.config import Settings
from app.core.schema import DocType, ExtractedDoc
from app.ext.base import BaseExtractor, normalize_extracted_doc
from app.main import create_app
from app.svc.auth import create_user_account
from app.svc.pipeline import register_extractor, register_ocr_runner
from fastapi.testclient import TestClient
from PIL import Image


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), color="white").save(buf, format="PNG")
    return buf.getvalue()


class _FakeExtractor(BaseExtractor):
    method = "mock"

    def extract(self, doc_type: DocType, ocr_data: dict, image_paths=None) -> ExtractedDoc:
        if doc_type == DocType.INVOICE:
            return normalize_extracted_doc(
                doc_type,
                {
                    "invoice_no": {
                        "raw_text": "INV-1",
                        "conf": 0.9,
                        "bbox": [1, 1, 10, 10],
                        "page": 1,
                    },
                    "issue_date": {"raw_text": "2026-01-10", "conf": 0.9},
                    "seller": {"raw_text": "ABC", "conf": 0.9},
                    "buyer": {"raw_text": "XYZ", "conf": 0.9},
                    "po_no": {"raw_text": "PO-1", "conf": 0.9},
                    "currency": {"raw_text": "USD", "conf": 0.9},
                    "total_amount": {"raw_text": "500", "conf": 0.9},
                },
                [
                    {
                        "description": "Bolt",
                        "qty": "10",
                        "unit": "pcs",
                        "unit_price": "50",
                        "amount": "500",
                    }
                ],
                method="mock",
            )
        if doc_type == DocType.PACKING_LIST:
            return normalize_extracted_doc(
                doc_type,
                {
                    "packing_list_no": {"raw_text": "PL-1", "conf": 0.9},
                    "issue_date": {"raw_text": "2026-01-10", "conf": 0.9},
                    "invoice_no": {"raw_text": "INV-1", "conf": 0.9},
                    "po_no": {"raw_text": "PO-1", "conf": 0.9},
                    "shipper": {"raw_text": "ABC", "conf": 0.9},
                    "consignee": {"raw_text": "XYZ", "conf": 0.9},
                    "total_packages": {"raw_text": "2", "conf": 0.9},
                    "total_qty": {"raw_text": "10", "conf": 0.9},
                    "total_net_wt": {"raw_text": "20 kg", "conf": 0.9},
                    "total_gross_wt": {"raw_text": "22 kg", "conf": 0.9},
                },
                [
                    {
                        "description": "Bolt",
                        "qty": "9",
                        "unit": "pcs",
                        "packages": "2",
                        "net_wt": "20 kg",
                        "gross_wt": "22 kg",
                    }
                ],
                method="mock",
            )
        return normalize_extracted_doc(
            doc_type,
            {
                "bl_no": {"raw_text": "BL-1", "conf": 0.9},
                "issue_date": {"raw_text": "2026-01-11", "conf": 0.9},
                "shipper": {"raw_text": "ABC", "conf": 0.9},
                "consignee": {"raw_text": "XYZ", "conf": 0.9},
                "port_loading": {"raw_text": "HCM", "conf": 0.9},
                "port_discharge": {"raw_text": "RTM", "conf": 0.9},
                "total_packages": {"raw_text": "2", "conf": 0.9},
                "total_gross_wt": {"raw_text": "22 kg", "conf": 0.9},
            },
            [],
            method="mock",
        )


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test.db"
    cfg = Settings(
        db_url=f"sqlite:///{db_file}",
        data_dir=tmp_path,
        max_file_mb=1,
        max_pages=5,
        ocr_dpi=150,
        jwt_secret="test-jwt-secret-key-at-least-32-chars",
    )
    register_ocr_runner("mock_ocr", lambda _p, _m, _d: ({"text": "sample ocr", "pages": []}, 1.0))
    register_extractor("mock", _FakeExtractor())
    app = create_app(cfg)
    with app.state.session_factory() as db:
        create_user_account(db, "tester", "password123")
    with TestClient(app) as c:
        tok = c.post(
            "/api/auth/login",
            json={"username": "tester", "password": "password123"},
        ).json()["access_token"]
        c.headers.update({"Authorization": f"Bearer {tok}"})
        yield c, tmp_path


def test_upload_validation_rules(client):
    c, tmp_path = client
    s = c.post("/api/sets", json={"name": "Lot-Upload"}).json()
    sid = s["id"]

    # Fake PDF rejected
    r_fake = c.post(
        f"/api/sets/{sid}/docs",
        data={"doc_type": "invoice"},
        files={"file": ("fake.pdf", b"not a real pdf", "application/pdf")},
    )
    assert r_fake.status_code == 400
    assert r_fake.json()["code"] == "FILE_TYPE"
    assert r_fake.json()["fix"]
    assert "fake.pdf" in r_fake.json()["message"]

    # Oversized file rejected (> 1 MB)
    r_big = c.post(
        f"/api/sets/{sid}/docs",
        data={"doc_type": "invoice"},
        files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10), "image/png")},
    )
    assert r_big.status_code == 413
    assert r_big.json()["code"] == "FILE_TOO_BIG"
    assert r_big.json()["fix"]

    # Path traversal filename does not escape uploads dir
    png = _png_bytes()
    r_ok = c.post(
        f"/api/sets/{sid}/docs",
        data={"doc_type": "invoice"},
        files={"file": ("../../evil.png", png, "image/png")},
    )
    assert r_ok.status_code == 201
    uploaded_files = list((tmp_path / "uploads").glob("*.png"))
    assert len(uploaded_files) == 1

    # F2: File endpoint must serve inline with exact Content-Type (never attachment)
    doc_id = r_ok.json()["id"]
    r_file = c.get(f"/api/sets/{sid}/docs/{doc_id}/file")
    assert r_file.status_code == 200
    assert r_file.headers["content-type"].startswith("image/png")
    cd = r_file.headers.get("content-disposition", "")
    assert cd.startswith("inline")
    assert "attachment" not in cd.lower()

    # Duplicate doc_type rejected
    r_dup = c.post(
        f"/api/sets/{sid}/docs",
        data={"doc_type": "invoice"},
        files={"file": ("inv2.png", png, "image/png")},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["code"] == "DUPLICATE_DOC_TYPE"


def test_full_pipeline_review_edit_confirm_reopen_and_openapi(client):
    c, _ = client
    assert c.get("/openapi.json").status_code == 200
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/evals").status_code == 404
    caps = c.get("/api/capabilities")
    assert caps.status_code == 200
    assert "methods" in caps.json()
    rules = c.get("/api/rules")
    assert rules.status_code == 200
    assert len(rules.json()["required_docs"]) == 3
    assert len(rules.json()["issue_explanations"]) >= 10
    metrics = c.get("/api/metrics")
    assert metrics.status_code == 200
    assert "items" in metrics.json()

    sid = c.post("/api/sets", json={"name": "Lot-Flow"}).json()["id"]
    png = _png_bytes()
    for dtype in ("invoice", "packing_list", "bill_of_lading"):
        r = c.post(
            f"/api/sets/{sid}/docs",
            data={"doc_type": dtype},
            files={"file": (f"{dtype}.png", png, "image/png")},
        )
        assert r.status_code == 201

    r_run = c.post(
        f"/api/sets/{sid}/runs",
        json={"method": "mock", "ocr_engine": "mock_ocr"},
    )
    assert r_run.status_code == 202

    detail = c.get(f"/api/sets/{sid}").json()
    assert detail["status"] == "review"
    assert any(i["code"] == "QTY_MISMATCH" and i["status"] == "open" for i in detail["issues"])

    # Invalid numeric edit rejected
    inv_doc = next(d for d in detail["docs"] if d["doc_type"] == "invoice")
    total_amt_field = next(
        f for f in detail["fields"] if f["doc_id"] == inv_doc["id"] and f["key"] == "total_amount"
    )
    r_bad = c.patch(f"/api/sets/{sid}/fields/{total_amt_field['id']}", json={"value": "abc"})
    assert r_bad.status_code == 422

    # Valid edit + restore preserves val_model
    r_edit = c.patch(f"/api/sets/{sid}/fields/{total_amt_field['id']}", json={"value": "500.0"})
    assert r_edit.status_code == 200
    assert r_edit.json()["val_model"] == "500.0"
    assert r_edit.json()["source"] == "manual"

    r_rest = c.post(f"/api/sets/{sid}/fields/{total_amt_field['id']}/restore")
    assert r_rest.status_code == 200
    assert r_rest.json()["source"] == "model"

    # Fix packing_list item qty 9 -> 10 to resolve QTY_MISMATCH
    pl_doc = next(d for d in detail["docs"] if d["doc_type"] == "packing_list")
    pl_item = next(it for it in detail["items"] if it["doc_id"] == pl_doc["id"])
    new_data = dict(pl_item["data_cur"])
    new_data["qty"] = 10.0
    r_item = c.patch(f"/api/sets/{sid}/items/{pl_item['id']}", json={"data": new_data})
    assert r_item.status_code == 200

    detail2 = c.get(f"/api/sets/{sid}").json()
    assert not any(i["status"] == "open" for i in detail2["issues"])

    # Reject without note blocked
    r_rej = c.post(f"/api/sets/{sid}/decision", json={"decision": "rejected", "note": ""})
    assert r_rej.status_code == 422

    # Confirm succeeds and becomes read-only
    r_conf = c.post(f"/api/sets/{sid}/decision", json={"decision": "confirmed"})
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "confirmed"

    r_ro = c.patch(f"/api/sets/{sid}/fields/{total_amt_field['id']}", json={"value": "600"})
    assert r_ro.status_code == 409

    # Reopen returns to review
    r_reopen = c.post(f"/api/sets/{sid}/reopen")
    assert r_reopen.status_code == 200
    assert r_reopen.json()["status"] == "review"


def test_unavailable_ocr_sets_error_state(client):
    c, _ = client
    sid = c.post("/api/sets", json={"name": "Lot-Err"}).json()["id"]
    c.post(
        f"/api/sets/{sid}/docs",
        data={"doc_type": "invoice"},
        files={"file": ("inv.png", _png_bytes(), "image/png")},
    )
    r_run = c.post(
        f"/api/sets/{sid}/runs",
        json={"method": "mock", "ocr_engine": "nonexistent_engine"},
    )
    assert r_run.status_code == 202
    detail = c.get(f"/api/sets/{sid}").json()
    assert detail["status"] == "error"
    assert detail["err_step"] == "ocr"
