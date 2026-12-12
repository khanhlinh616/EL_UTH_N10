"""Seed sample document sets into SQLite via repository layer for FE development."""

import hashlib
import sys
import uuid
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.config import get_settings
from app.core.db import make_engine, make_session_factory
from app.models.db import Base
from app.repo.runs import RunRepo
from app.repo.sets import SetRepo
from app.svc.pipeline import build_docs_data_from_run
from app.val.issue import validate_set


def _make_sample_png(dest: Path, title: str, lines: list[str]) -> tuple[str, int, list[dict]]:
    img = Image.new("RGB", (800, 1000), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), title, fill="black")
    y = 100
    for line in lines:
        draw.text((40, y), line, fill="black")
        y += 32
    img.save(dest, format="PNG")
    raw = dest.read_bytes()
    return hashlib.sha256(raw).hexdigest(), 1, [{"w": 800.0, "h": 1000.0}]


def seed() -> None:
    cfg = get_settings()
    uploads_dir = Path(cfg.data_dir) / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    engine = make_engine(cfg.db_url)
    Base.metadata.create_all(engine)
    session = make_session_factory(engine)()

    try:
        set_repo = SetRepo(session)
        run_repo = RunRepo(session)

        # Sample 1: Review set with QTY_MISMATCH
        s1 = set_repo.create(name="LOT-2026-001 (Lệch SL)")
        inv_path = uploads_dir / f"{uuid.uuid4().hex}.png"
        h1, p1, sz1 = _make_sample_png(
            inv_path,
            "COMMERCIAL INVOICE",
            [
                "Invoice No: INV-2026-01",
                "Date: 2026-03-05",
                "Seller: Vina Logistics",
                "Total: 1000 USD",
            ],
        )
        d_inv = set_repo.add_doc(
            s1.id, "invoice", "invoice_001.png", str(inv_path), "image/png", h1, p1, sz1
        )

        pl_path = uploads_dir / f"{uuid.uuid4().hex}.png"
        h2, p2, sz2 = _make_sample_png(
            pl_path,
            "PACKING LIST",
            [
                "PL No: PL-2026-01",
                "Invoice Ref: INV-2026-01",
                "Total Pkgs: 10",
                "Gross Wt: 250 kg",
            ],
        )
        d_pl = set_repo.add_doc(
            s1.id, "packing_list", "pl_001.png", str(pl_path), "image/png", h2, p2, sz2
        )

        bl_path = uploads_dir / f"{uuid.uuid4().hex}.png"
        h3, p3, sz3 = _make_sample_png(
            bl_path,
            "BILL OF LADING",
            [
                "B/L No: BL-2026-01",
                "Port of Loading: HCM",
                "Total Pkgs: 10",
                "Gross Wt: 250 kg",
            ],
        )
        d_bl = set_repo.add_doc(
            s1.id, "bill_of_lading", "bl_001.png", str(bl_path), "image/png", h3, p3, sz3
        )

        run = run_repo.create_run(s1.id, method="A", ocr_engine="tesseract")
        inv_fields = [
            ("invoice_no", "INV-2026-01", [40, 95, 260, 125], 0.96),
            ("issue_date", "2026-03-05", [40, 128, 220, 158], 0.94),
            ("seller", "Vina Logistics", [40, 160, 260, 190], 0.91),
            ("buyer", "Euro Trade GmbH", [40, 192, 260, 222], 0.89),
            ("po_no", "PO-889", [40, 224, 180, 254], 0.92),
            ("currency", "USD", [40, 256, 140, 286], 0.99),
            ("total_amount", "1000.0", [40, 288, 190, 318], 0.95),
        ]
        for k, v, bbox, conf in inv_fields:
            run_repo.add_field(run.id, d_inv.id, k, v, raw_text=v, conf=conf, bbox=bbox, page=1)
        run_repo.add_item(
            run.id,
            d_inv.id,
            0,
            {
                "description": "Steel Bolt M10",
                "qty": 100.0,
                "unit": "pcs",
                "unit_price": 10.0,
                "amount": 1000.0,
            },
        )

        pl_fields = [
            ("packing_list_no", "PL-2026-01", [40, 95, 260, 125], 0.95),
            ("issue_date", "2026-03-05", [40, 128, 220, 158], 0.93),
            ("invoice_no", "INV-2026-01", [40, 160, 260, 190], 0.97),
            ("po_no", "PO-889", [40, 192, 180, 222], 0.90),
            ("shipper", "Vina Logistics", [40, 224, 240, 254], 0.92),
            ("consignee", "Euro Trade GmbH", [40, 256, 260, 286], 0.91),
            ("total_packages", "10.0", [40, 288, 180, 318], 0.94),
            ("total_qty", "98.0", [40, 320, 180, 350], 0.88),
            ("total_net_wt", "230.0", [40, 352, 180, 382], 0.92),
            ("total_gross_wt", "250.0", [40, 384, 180, 414], 0.93),
        ]
        for k, v, bbox, conf in pl_fields:
            run_repo.add_field(run.id, d_pl.id, k, v, raw_text=v, conf=conf, bbox=bbox, page=1)
        run_repo.add_item(
            run.id,
            d_pl.id,
            0,
            {
                "description": "Steel Bolt M10",
                "qty": 98.0,
                "unit": "pcs",
                "packages": 10.0,
                "net_wt": 230.0,
                "gross_wt": 250.0,
            },
        )

        bl_fields = [
            ("bl_no", "BL-2026-01", [40, 95, 260, 125], 0.95),
            ("issue_date", "2026-03-06", [40, 128, 220, 158], 0.94),
            ("shipper", "Vina Logistics", [40, 160, 240, 190], 0.92),
            ("consignee", "Euro Trade GmbH", [40, 192, 260, 222], 0.91),
            ("port_loading", "Ho Chi Minh", [40, 224, 240, 254], 0.90),
            ("port_discharge", "Rotterdam", [40, 256, 240, 286], 0.91),
            ("total_packages", "10.0", [40, 288, 180, 318], 0.96),
            ("total_gross_wt", "250.0", [40, 320, 180, 350], 0.95),
        ]
        for k, v, bbox, conf in bl_fields:
            run_repo.add_field(run.id, d_bl.id, k, v, raw_text=v, conf=conf, bbox=bbox, page=1)

        for d in (d_inv, d_pl, d_bl):
            d.status = "done"

        docs_data = build_docs_data_from_run(session, s1.id, run.id)
        issues = validate_set(docs_data)
        run_repo.replace_issues(s1.id, run.id, issues)
        run_repo.finish_run(run, "cpu", ocr_ms=120.0, ext_ms=35.0, val_ms=8.0, total_ms=163.0)
        set_repo.set_status(s1, "review")

        # Sample 2: New set (not processed yet)
        set_repo.create(name="LOT-2026-002 (Mới tạo)")

        session.commit()
        print("Seeded sample sets successfully.")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
