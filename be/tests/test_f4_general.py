from pathlib import Path

import pymupdf
from app.core.config import Settings
from app.core.schema import DocType, ExtractedDoc, ExtractedField
from app.ext.a import RuleExtractor
from app.ext.base import BaseExtractor
from app.main import create_app
from app.ocr.tess import run_tesseract
from app.svc.auth import create_access_token, create_user_account
from app.svc.pipeline import register_extractor, register_ocr_runner
from app.val.issue import validate_set
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw


def _make_pdf(path: Path, pages_lines: list[list[tuple[float, float, str]]]) -> None:
    doc = pymupdf.open()
    for lines in pages_lines:
        page = doc.new_page(width=600, height=800)
        for x, y, txt in lines:
            page.insert_text((x, y), txt, fontsize=11)
    doc.save(str(path))
    doc.close()


def test_pdf_text_layer_and_unseen_templates_with_errors(tmp_path: Path):
    # Unseen Template 1: Stacked labels (value on next line) + Vietnamese/English synonyms
    inv_pdf = tmp_path / "inv_unseen1.pdf"
    _make_pdf(
        inv_pdf,
        [
            [
                (40, 50, "INVOICE"),
                (40, 80, "Inv. No."),
                (40, 96, "INV-9001"),
                (300, 80, "Issue Date"),
                (300, 96, "2026-05-10"),
                (40, 125, "Seller: Alpha Export Ltd"),
                (40, 145, "Buyer: Beta Import GmbH"),
                (40, 165, "Currency: USD"),
                (40, 185, "Total Amount: 500.00"),
                (40, 230, "Description"),
                (220, 230, "Qty"),
                (300, 230, "Unit"),
                (380, 230, "Unit Price"),
                (480, 230, "Amount"),
                (40, 255, "Copper Wire"),
                (220, 255, "10"),
                (300, 255, "pcs"),
                (380, 255, "50.00"),
                (480, 255, "500.00"),
            ]
        ],
    )

    # Unseen Template 2: Multi-page packing list with QTY_MISMATCH (qty=8 vs 10)
    pl_pdf = tmp_path / "pl_unseen2.pdf"
    _make_pdf(
        pl_pdf,
        [
            [
                (40, 50, "PACKING LIST"),
                (40, 80, "Số bảng kê: PL-9001"),
                (40, 100, "Số hóa đơn: INV-9001"),
                (40, 120, "Ngày lập: 2026-05-10"),
                (40, 140, "Shipper: Alpha Export Ltd"),
                (40, 160, "Consignee: Beta Import GmbH"),
                (40, 180, "Total Packages: 2"),
                (40, 200, "Total Qty: 8"),
                (40, 220, "Total Net Wt: 40 kg"),
                (40, 240, "Total Gross Wt: 45 kg"),
            ],
            [
                (40, 60, "Description"),
                (220, 60, "Qty"),
                (300, 60, "Packages"),
                (390, 60, "Net Wt"),
                (480, 60, "Gross Wt"),
                (40, 85, "Copper Wire"),
                (220, 85, "8"),
                (300, 85, "2"),
                (390, 85, "40"),
                (480, 85, "45"),
            ],
        ],
    )

    bl_pdf = tmp_path / "bl_unseen.pdf"
    _make_pdf(
        bl_pdf,
        [
            [
                (40, 50, "BILL OF LADING"),
                (40, 80, "B/L No: BL-9001"),
                (40, 100, "Issue Date: 2026-05-11"),
                (40, 120, "Shipper: Alpha Export Ltd"),
                (40, 140, "Consignee: Beta Import GmbH"),
                (40, 160, "Port of Loading: HCM"),
                (40, 180, "Port of Discharge: Hamburg"),
                (40, 200, "Total Packages: 2"),
                (40, 220, "Total Gross Wt: 70 kg"),
            ]
        ],
    )

    ext = RuleExtractor()
    docs_for_val = {}
    for dtype, p in (
        (DocType.INVOICE, inv_pdf),
        (DocType.PACKING_LIST, pl_pdf),
        (DocType.BILL_OF_LADING, bl_pdf),
    ):
        ocr_data, _ = run_tesseract(str(p), "application/pdf", dpi=150)
        res = ext.extract(dtype, ocr_data)
        docs_for_val[dtype.value] = {
            "doc_id": dtype.value,
            "status": "done",
            "fields": {f.key: f.val_norm for f in res.fields},
            "items": [{"row_idx": it.row_idx, **it.values} for it in res.items],
            "norm_ok": {f.key: f.is_norm_ok for f in res.fields},
        }

    assert docs_for_val["invoice"]["fields"]["invoice_no"] == "INV-9001"
    assert docs_for_val["invoice"]["fields"]["issue_date"] == "2026-05-10"
    assert len(docs_for_val["invoice"]["items"]) == 1
    assert len(docs_for_val["packing_list"]["items"]) == 1

    issues = validate_set(docs_for_val)
    codes = {i["code"] for i in issues}
    # Must NOT silently return 0 errors!
    assert "QTY_MISMATCH" in codes
    assert "WT_MISMATCH" in codes


def test_val_never_silent_on_missing_fields():
    # Missing total_packages & total_gross_wt on BL -> REQ_MISSING + UNCOMPARED
    docs = {
        "invoice": {
            "doc_id": 1,
            "status": "done",
            "fields": {
                "invoice_no": "INV-1",
                "issue_date": "2026-01-01",
                "seller": "A",
                "buyer": "B",
                "currency": "USD",
                "total_amount": 100.0,
            },
            "items": [],
            "norm_ok": {},
        },
        "packing_list": {
            "doc_id": 2,
            "status": "done",
            "fields": {
                "packing_list_no": "PL-1",
                "issue_date": "2026-01-01",
                "invoice_no": "INV-1",
                "shipper": "A",
                "consignee": "B",
                "total_packages": 5.0,
                "total_qty": 10.0,
                "total_net_wt": 20.0,
                "total_gross_wt": 22.0,
            },
            "items": [{"description": "X", "qty": 10.0, "net_wt": 20.0, "gross_wt": 22.0}],
            "norm_ok": {},
        },
        "bill_of_lading": {
            "doc_id": 3,
            "status": "done",
            "fields": {
                "bl_no": "BL-1",
                "issue_date": "2026-01-01",
                "shipper": "A",
                "consignee": "B",
                "port_loading": "HCM",
                "port_discharge": "RTM",
                "total_packages": None,
                "total_gross_wt": None,
            },
            "items": [],
            "norm_ok": {},
        },
    }
    issues = validate_set(docs)
    codes = {i["code"] for i in issues}
    assert "REQ_MISSING" in codes
    assert "UNCOMPARED" in codes


def test_not_doc_error_when_mostly_empty(tmp_path: Path):
    class _EmptyExt(BaseExtractor):
        method = "empty_mock"

        def extract(self, doc_type: DocType, ocr_data: dict, image_paths=None) -> ExtractedDoc:
            return ExtractedDoc(
                doc_type=doc_type,
                fields=[ExtractedField(key="invoice_no", val_norm=None, method="mock")],
                items=[],
            )

    cfg = Settings(
        db_url=f"sqlite:///{tmp_path / 'nd.db'}",
        data_dir=tmp_path,
        jwt_secret="test-jwt-secret-key-at-least-32-chars",
    )
    register_ocr_runner("mock_nd", lambda _p, _m, _d: ({"text": "random text", "pages": []}, 1.0))
    register_extractor("empty_mock", _EmptyExt())
    app = create_app(cfg)
    with app.state.session_factory() as db:
        user = create_user_account(db, "nd_tester", "StrongPass9")
    tok = create_access_token(user, cfg)
    with TestClient(app) as c:
        c.headers.update({"Authorization": f"Bearer {tok}"})
        sid = c.post("/api/sets", json={"name": "WrongDoc"}).json()["id"]
        img_path = tmp_path / "x.png"
        img = Image.new("RGB", (200, 100), "white")
        ImageDraw.Draw(img).text((10, 10), "Hello", fill="black")
        img.save(img_path)
        c.post(
            f"/api/sets/{sid}/docs",
            data={"doc_type": "invoice"},
            files={"file": ("wrong.png", img_path.read_bytes(), "image/png")},
        )
        c.post(f"/api/sets/{sid}/runs", json={"method": "empty_mock", "ocr_engine": "mock_nd"})
        detail = c.get(f"/api/sets/{sid}").json()
        assert detail["status"] == "error"
        assert "không giống hóa đơn" in detail["err_msg"]
