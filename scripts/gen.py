"""FR-17, FR-18, FR-19: Deterministic synthetic logistics dataset generator."""

import argparse
import json
import random
import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.schema import DocType, RuleCode
from app.val.issue import validate_set

TEMPLATES = ["tpl_0", "tpl_1", "tpl_2", "tpl_3"]
UNSEEN_TEST_TEMPLATES = ["tpl_3"]

_COMPANIES = [
    "Vina Logistics JSC",
    "Pacific Freight Co Ltd",
    "Delta Cargo Group",
    "Saigon Export Corp",
    "EuroTrade GmbH",
    "Nordic Import AB",
    "Atlas Maritime SA",
    "Mekong Trading Co",
]
_PORTS = ["Ho Chi Minh", "Hai Phong", "Rotterdam", "Hamburg", "Singapore", "Busan", "Tokyo"]
_ITEMS = [
    ("Steel Bolt M10", "pcs", 4.5, 0.25),
    ("Copper Cable 2mm", "m", 12.0, 0.4),
    ("Aluminum Bracket", "pcs", 8.2, 0.6),
    ("Plastic Valve V2", "pcs", 15.5, 0.35),
    ("Rubber Gasket", "pcs", 2.0, 0.1),
]

_TPL_LABELS = {
    "tpl_0": {
        "invoice_no": "Invoice No:",
        "packing_list_no": "Packing List No:",
        "bl_no": "B/L No:",
        "issue_date": "Date:",
        "seller": "Seller:",
        "buyer": "Buyer:",
        "shipper": "Shipper:",
        "consignee": "Consignee:",
        "po_no": "PO No:",
        "currency": "Currency:",
        "total_amount": "Total Amount:",
        "total_packages": "Total Packages:",
        "total_qty": "Total Qty:",
        "total_net_wt": "Total Net Wt:",
        "total_gross_wt": "Total Gross Wt:",
        "port_loading": "Port of Loading:",
        "port_discharge": "Port of Discharge:",
        "vessel_voyage": "Vessel / Voyage:",
        "goods_desc": "Goods Description:",
    },
    "tpl_1": {
        "invoice_no": "Inv #:",
        "packing_list_no": "PL #:",
        "bl_no": "Bill of Lading #:",
        "issue_date": "Issue Date:",
        "seller": "Exporter:",
        "buyer": "Importer:",
        "shipper": "Exporter:",
        "consignee": "Consignee:",
        "po_no": "Purchase Order:",
        "currency": "Curr:",
        "total_amount": "Grand Total:",
        "total_packages": "Packages:",
        "total_qty": "Total Quantity:",
        "total_net_wt": "Net Weight:",
        "total_gross_wt": "Gross Weight:",
        "port_loading": "POL:",
        "port_discharge": "POD:",
        "vessel_voyage": "Vessel:",
        "goods_desc": "Description:",
    },
    "tpl_2": {
        "invoice_no": "Commercial Inv No:",
        "packing_list_no": "P/L Ref:",
        "bl_no": "B/L Ref:",
        "issue_date": "Dated:",
        "seller": "From:",
        "buyer": "To:",
        "shipper": "Shipper:",
        "consignee": "Notify / Consignee:",
        "po_no": "Order Ref:",
        "currency": "ISO Currency:",
        "total_amount": "Invoice Total:",
        "total_packages": "No. of Pkgs:",
        "total_qty": "Sum Qty:",
        "total_net_wt": "Net Wt (kg):",
        "total_gross_wt": "Gross Wt (kg):",
        "port_loading": "Loading Port:",
        "port_discharge": "Discharge Port:",
        "vessel_voyage": "Carrier:",
        "goods_desc": "Cargo:",
    },
    "tpl_3": {
        "invoice_no": "Document No:",
        "packing_list_no": "List ID:",
        "bl_no": "Waybill No:",
        "issue_date": "Doc Date:",
        "seller": "Vendor:",
        "buyer": "Customer:",
        "shipper": "Consignor:",
        "consignee": "Receiver:",
        "po_no": "PO Ref:",
        "currency": "Currency Code:",
        "total_amount": "Amount Due:",
        "total_packages": "Cartons:",
        "total_qty": "Units:",
        "total_net_wt": "Total Net:",
        "total_gross_wt": "Total Gross:",
        "port_loading": "Origin Port:",
        "port_discharge": "Dest Port:",
        "vessel_voyage": "Ship / Voy:",
        "goods_desc": "Commodity:",
    },
}


def _apply_noise(img: Image.Image, noise_level: str, rng: random.Random) -> Image.Image:
    if noise_level == "clean":
        return img
    out = img.copy()
    if noise_level == "medium":
        out = out.filter(ImageFilter.GaussianBlur(radius=0.5))
        contrast = ImageEnhance.Contrast(out)
        out = contrast.enhance(rng.uniform(0.85, 1.15))
    elif noise_level == "light":
        contrast = ImageEnhance.Contrast(out)
        out = contrast.enhance(rng.uniform(0.92, 1.08))

    px = out.load()
    w, h = out.size
    step = 17 if noise_level == "light" else 7
    for y in range(0, h, step):
        for x in range(0, w, step):
            delta = rng.randint(-12, 12) if noise_level == "light" else rng.randint(-25, 25)
            r, g, b = px[x, y]
            px[x, y] = (
                max(0, min(255, r + delta)),
                max(0, min(255, g + delta)),
                max(0, min(255, b + delta)),
            )
    return out


def _render_doc(
    doc_type: DocType,
    fields: dict[str, Any],
    items: list[dict[str, Any]],
    template: str,
    noise_level: str,
    rng: random.Random,
    dest_path: Path,
) -> dict[str, Any]:
    w, h = 900, 1100
    img = Image.new("RGB", (w, h), color="white")
    draw = ImageDraw.Draw(img)
    labels = _TPL_LABELS[template]

    titles = {
        DocType.INVOICE: "COMMERCIAL INVOICE",
        DocType.PACKING_LIST: "PACKING LIST",
        DocType.BILL_OF_LADING: "BILL OF LADING",
    }
    title_x = 320 if template in ("tpl_1", "tpl_3") else 50
    draw.text((title_x, 30), titles[doc_type], fill="black")

    field_bboxes: dict[str, list[float]] = {}
    y = 90
    two_col = template in ("tpl_1", "tpl_2")
    col_idx = 0

    for key, val in fields.items():
        if val is None:
            continue
        lbl = labels.get(key, f"{key}:")
        val_str = str(val)
        x_lbl = 50 if (not two_col or col_idx % 2 == 0) else 470
        x_val = x_lbl + 150
        draw.text((x_lbl, y), lbl, fill="black")
        tb = draw.textbbox((x_val, y), val_str)
        draw.text((x_val, y), val_str, fill="black")
        field_bboxes[key] = [
            float(max(0, tb[0] - 2)),
            float(max(0, tb[1] - 2)),
            float(min(w, tb[2] + 2)),
            float(min(h, tb[3] + 2)),
        ]
        if not two_col or col_idx % 2 == 1:
            y += 34
        col_idx += 1

    if two_col and col_idx % 2 == 1:
        y += 34

    if items:
        y += 20
        cols = list(items[0].keys())
        col_w = 800 // max(1, len(cols))
        for ci, col in enumerate(cols):
            draw.text((50 + ci * col_w, y), col.upper(), fill="black")
        y += 26
        draw.line([(50, y), (850, y)], fill="black", width=1)
        y += 10
        for row in items:
            for ci, col in enumerate(cols):
                draw.text((50 + ci * col_w, y), str(row.get(col, "")), fill="black")
            y += 28

    noisy = _apply_noise(img, noise_level, rng)
    noisy.save(dest_path, format="PNG")

    return {
        "doc_type": doc_type.value,
        "image_path": str(dest_path),
        "page_size": {"w": w, "h": h},
        "fields": fields,
        "field_bboxes": field_bboxes,
        "items": items,
    }


def _generate_shipment(idx: int, rng: random.Random) -> dict[str, Any]:
    seller = rng.choice(_COMPANIES[:4])
    buyer = rng.choice(_COMPANIES[4:])
    pol = rng.choice(_PORTS[:2])
    pod = rng.choice(_PORTS[2:])
    inv_no = f"INV-2026-{idx:04d}"
    pl_no = f"PL-2026-{idx:04d}"
    bl_no = f"BL-2026-{idx:04d}"
    po_no = f"PO-{1000 + idx}"
    issue_date = f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"

    n_items = rng.randint(1, 3)
    chosen = rng.sample(_ITEMS, k=n_items)
    inv_items = []
    pl_items = []
    total_amount = 0.0
    total_qty = 0.0
    total_pkgs = 0.0
    total_net = 0.0
    total_gross = 0.0

    for desc, unit, price, unit_wt in chosen:
        qty = float(rng.randint(10, 100))
        pkgs = float(rng.randint(1, 10))
        amt = round(qty * price, 2)
        net_wt = round(qty * unit_wt, 2)
        gross_wt = round(net_wt + pkgs * 1.5, 2)

        inv_items.append(
            {
                "description": desc,
                "qty": qty,
                "unit": unit,
                "unit_price": price,
                "amount": amt,
            }
        )
        pl_items.append(
            {
                "description": desc,
                "qty": qty,
                "unit": unit,
                "packages": pkgs,
                "net_wt": net_wt,
                "gross_wt": gross_wt,
            }
        )
        total_amount = round(total_amount + amt, 2)
        total_qty += qty
        total_pkgs += pkgs
        total_net = round(total_net + net_wt, 2)
        total_gross = round(total_gross + gross_wt, 2)

    return {
        "invoice": {
            "fields": {
                "invoice_no": inv_no,
                "issue_date": issue_date,
                "seller": seller,
                "buyer": buyer,
                "po_no": po_no,
                "currency": "USD",
                "total_amount": total_amount,
            },
            "items": inv_items,
        },
        "packing_list": {
            "fields": {
                "packing_list_no": pl_no,
                "issue_date": issue_date,
                "invoice_no": inv_no,
                "po_no": po_no,
                "shipper": seller,
                "consignee": buyer,
                "total_packages": total_pkgs,
                "total_qty": total_qty,
                "total_net_wt": total_net,
                "total_gross_wt": total_gross,
            },
            "items": pl_items,
        },
        "bill_of_lading": {
            "fields": {
                "bl_no": bl_no,
                "issue_date": issue_date,
                "shipper": seller,
                "consignee": buyer,
                "port_loading": pol,
                "port_discharge": pod,
                "vessel_voyage": f"MV OCEAN {idx % 9 + 1}",
                "goods_desc": ", ".join(x["description"] for x in inv_items),
                "total_packages": total_pkgs,
                "total_gross_wt": total_gross,
            },
            "items": [],
        },
    }


def _inject_error(shipment: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    err_kind = rng.choice(
        ["missing_doc", "missing_req", "qty_mismatch", "wt_mismatch", "amt_mismatch", "id_mismatch"]
    )
    if err_kind == "missing_doc":
        del shipment["bill_of_lading"]
        return [
            {
                "rule_code": RuleCode.DOC_MISSING.value,
                "doc_type": "bill_of_lading",
                "field_key": "bill_of_lading",
                "before": "present",
                "after": "missing",
            }
        ]
    if err_kind == "missing_req":
        old = shipment["invoice"]["fields"]["invoice_no"]
        shipment["invoice"]["fields"]["invoice_no"] = None
        return [
            {
                "rule_code": RuleCode.REQ_MISSING.value,
                "doc_type": "invoice",
                "field_key": "invoice_no",
                "before": old,
                "after": None,
            }
        ]
    if err_kind == "qty_mismatch":
        old = shipment["packing_list"]["items"][0]["qty"]
        new_q = old + 5.0
        shipment["packing_list"]["items"][0]["qty"] = new_q
        return [
            {
                "rule_code": RuleCode.QTY_MISMATCH.value,
                "doc_type": "packing_list",
                "field_key": "qty",
                "row_idx": 0,
                "before": old,
                "after": new_q,
            }
        ]
    if err_kind == "wt_mismatch":
        old = shipment["bill_of_lading"]["fields"]["total_gross_wt"]
        new_w = round(old + 25.0, 2)
        shipment["bill_of_lading"]["fields"]["total_gross_wt"] = new_w
        return [
            {
                "rule_code": RuleCode.WT_MISMATCH.value,
                "doc_type": "bill_of_lading",
                "field_key": "total_gross_wt",
                "before": old,
                "after": new_w,
            }
        ]
    if err_kind == "amt_mismatch":
        old = shipment["invoice"]["items"][0]["amount"]
        new_a = round(old + 50.0, 2)
        shipment["invoice"]["items"][0]["amount"] = new_a
        return [
            {
                "rule_code": RuleCode.AMT_MISMATCH.value,
                "doc_type": "invoice",
                "field_key": "amount",
                "row_idx": 0,
                "before": old,
                "after": new_a,
            }
        ]

    # id_mismatch
    old = shipment["packing_list"]["fields"]["invoice_no"]
    new_id = f"{old}-ERR"
    shipment["packing_list"]["fields"]["invoice_no"] = new_id
    return [
        {
            "rule_code": RuleCode.ID_MISMATCH.value,
            "doc_type": "packing_list",
            "field_key": "invoice_no",
            "before": old,
            "after": new_id,
        }
    ]


def generate_dataset(
    out_dir: Path,
    num_sets: int = 30,
    seed: int = 42,
    noise_level: str = "light",
    error_rate: float = 0.3,
    overwrite: bool = False,
) -> dict[str, Any]:
    if num_sets < 5:
        raise ValueError("num_sets must be >= 5")
    if noise_level not in ("clean", "light", "medium"):
        raise ValueError(f"Unsupported noise_level: {noise_level}")
    if not (0.0 <= error_rate <= 1.0):
        raise ValueError("error_rate must be in [0, 1]")
    if not UNSEEN_TEST_TEMPLATES or not set(UNSEEN_TEST_TEMPLATES).issubset(set(TEMPLATES)):
        raise ValueError("UNSEEN_TEST_TEMPLATES must be a non-empty subset of TEMPLATES")

    if out_dir.exists() and any(out_dir.iterdir()):
        if not overwrite:
            raise FileExistsError(f"Output directory '{out_dir}' is not empty")
        shutil.rmtree(out_dir)

    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    seen_templates = [t for t in TEMPLATES if t not in UNSEEN_TEST_TEMPLATES]
    sets_meta: list[dict[str, Any]] = []
    err_stats: dict[str, int] = {}

    for idx in range(num_sets):
        set_id = f"set_{idx:04d}"
        set_dir = out_dir / set_id
        set_dir.mkdir(parents=True, exist_ok=True)

        # ~15% of sets use unseen test template
        is_unseen = (idx % 7 == 6) or (idx == num_sets - 1)
        tpl = rng.choice(UNSEEN_TEST_TEMPLATES) if is_unseen else rng.choice(seen_templates)

        shipment = _generate_shipment(idx, rng)
        is_error = rng.random() < error_rate
        error_labels: list[dict[str, Any]] = []
        if is_error:
            error_labels = _inject_error(shipment, rng)
            for lb in error_labels:
                err_stats[lb["rule_code"]] = err_stats.get(lb["rule_code"], 0) + 1

        docs_gt: dict[str, Any] = {}
        for dtype_str, doc_payload in shipment.items():
            dtype = DocType(dtype_str)
            img_path = set_dir / f"{dtype_str}.png"
            docs_gt[dtype_str] = _render_doc(
                doc_type=dtype,
                fields=doc_payload["fields"],
                items=doc_payload["items"],
                template=tpl,
                noise_level=noise_level,
                rng=rng,
                dest_path=img_path,
            )

        # Verify clean sets have 0 validation errors
        val_input = {
            k: {
                "doc_id": k,
                "status": "done",
                "fields": v["fields"],
                "items": v["items"],
                "norm_ok": {},
            }
            for k, v in docs_gt.items()
        }
        val_issues = validate_set(val_input)
        if not is_error and val_issues:
            raise RuntimeError(f"Clean set {set_id} failed validation: {val_issues}")

        gt_record = {
            "set_id": set_id,
            "seed": seed,
            "template": tpl,
            "noise_level": noise_level,
            "is_error": is_error,
            "error_labels": error_labels,
            "docs": docs_gt,
        }
        (set_dir / "gt.json").write_text(
            json.dumps(gt_record, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        sets_meta.append({"set_id": set_id, "template": tpl, "is_error": is_error})

    # FR-19: Split by set_id, keeping unseen templates strictly in test_unseen
    unseen_ids = [s["set_id"] for s in sets_meta if s["template"] in UNSEEN_TEST_TEMPLATES]
    seen_ids = [s["set_id"] for s in sets_meta if s["template"] not in UNSEEN_TEST_TEMPLATES]
    rng.shuffle(seen_ids)

    n_seen = len(seen_ids)
    n_train = max(1, int(n_seen * 0.7))
    n_val = max(1, int(n_seen * 0.15))
    train_ids = seen_ids[:n_train]
    val_ids = seen_ids[n_train : n_train + n_val]
    test_seen_ids = seen_ids[n_train + n_val :]

    splits = {
        "seed": seed,
        "noise_level": noise_level,
        "error_rate": error_rate,
        "unseen_templates": UNSEEN_TEST_TEMPLATES,
        "train": train_ids,
        "val": val_ids,
        "test_seen": test_seen_ids,
        "test_unseen": unseen_ids,
        "test": test_seen_ids + unseen_ids,
        "error_stats": err_stats,
    }
    (out_dir / "splits.json").write_text(
        json.dumps(splits, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return splits


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic CK15 dataset")
    parser.add_argument("--out", type=Path, default=Path("data/synth"))
    parser.add_argument("--num-sets", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--noise", choices=["clean", "light", "medium"], default="light")
    parser.add_argument("--error-rate", type=float, default=0.3)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    splits = generate_dataset(
        out_dir=args.out,
        num_sets=args.num_sets,
        seed=args.seed,
        noise_level=args.noise,
        error_rate=args.error_rate,
        overwrite=args.overwrite,
    )
    print(
        f"Generated {args.num_sets} sets in {args.out}: "
        f"train={len(splits['train'])}, val={len(splits['val'])}, "
        f"test_seen={len(splits['test_seen'])}, test_unseen={len(splits['test_unseen'])}"
    )


if __name__ == "__main__":
    main()
