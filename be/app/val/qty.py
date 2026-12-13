"""FR-10: Cross-document quantity and package count validation."""

from app.core.norm import norm_cmp_str
from app.core.schema import RULE_SEVERITY, DocType, RuleCode


def _to_float(val: object) -> float | None:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        try:
            return float(val)
        except ValueError:
            return None
    return None


def check_quantities(docs_data: dict[str, dict], qty_tol: float = 0.0) -> list[dict]:
    issues: list[dict] = []
    inv = docs_data.get(DocType.INVOICE.value)
    pl = docs_data.get(DocType.PACKING_LIST.value)
    bl = docs_data.get(DocType.BILL_OF_LADING.value)

    if inv and pl and inv.get("status") != "error" and pl.get("status") != "error":
        inv_items = inv.get("items", [])
        pl_items = pl.get("items", [])

        inv_units = {
            norm_cmp_str(it.get("unit")) for it in inv_items if it.get("unit")
        }
        pl_units = {
            norm_cmp_str(it.get("unit")) for it in pl_items if it.get("unit")
        }
        unit_mismatch = bool(inv_units and pl_units and inv_units != pl_units)

        if unit_mismatch:
            issues.append(
                {
                    "code": RuleCode.UNIT_MISMATCH.value,
                    "severity": RULE_SEVERITY[RuleCode.UNIT_MISMATCH],
                    "doc_id": inv.get("doc_id"),
                    "doc2_id": pl.get("doc_id"),
                    "field_key": "unit",
                    "row_idx": None,
                    "val_left": ",".join(sorted(inv_units)),
                    "val_right": ",".join(sorted(pl_units)),
                    "message": "Quantity units differ between invoice and packing list",
                }
            )
        else:
            inv_map: dict[str, tuple[int, float]] = {}
            for idx, it in enumerate(inv_items):
                desc = norm_cmp_str(it.get("description"))
                q = _to_float(it.get("qty"))
                if desc and q is not None:
                    inv_map[desc] = (it.get("row_idx", idx), q)

            pl_map: dict[str, tuple[int, float]] = {}
            for idx, it in enumerate(pl_items):
                desc = norm_cmp_str(it.get("description"))
                q = _to_float(it.get("qty"))
                if desc and q is not None:
                    pl_map[desc] = (it.get("row_idx", idx), q)

            for desc, (r_idx, q_inv) in inv_map.items():
                if desc not in pl_map:
                    issues.append(
                        {
                            "code": RuleCode.QTY_MISMATCH.value,
                            "severity": RULE_SEVERITY[RuleCode.QTY_MISMATCH],
                            "doc_id": inv.get("doc_id"),
                            "doc2_id": pl.get("doc_id"),
                            "field_key": "qty",
                            "row_idx": r_idx,
                            "val_left": str(q_inv),
                            "val_right": "missing",
                            "message": f"Item '{desc}' in invoice missing from packing list",
                        }
                    )
                else:
                    _, q_pl = pl_map[desc]
                    if abs(q_inv - q_pl) > qty_tol:
                        issues.append(
                            {
                                "code": RuleCode.QTY_MISMATCH.value,
                                "severity": RULE_SEVERITY[RuleCode.QTY_MISMATCH],
                                "doc_id": inv.get("doc_id"),
                                "doc2_id": pl.get("doc_id"),
                                "field_key": "qty",
                                "row_idx": r_idx,
                                "val_left": str(q_inv),
                                "val_right": str(q_pl),
                                "message": (
                                    f"Quantity mismatch on '{desc}': "
                                    f"invoice={q_inv}, packing_list={q_pl}"
                                ),
                            }
                        )

            for desc, (r_idx, q_pl) in pl_map.items():
                if desc not in inv_map:
                    issues.append(
                        {
                            "code": RuleCode.QTY_MISMATCH.value,
                            "severity": RULE_SEVERITY[RuleCode.QTY_MISMATCH],
                            "doc_id": pl.get("doc_id"),
                            "doc2_id": inv.get("doc_id"),
                            "field_key": "qty",
                            "row_idx": r_idx,
                            "val_left": "missing",
                            "val_right": str(q_pl),
                            "message": f"Item '{desc}' in packing list missing from invoice",
                        }
                    )

    if pl and bl and pl.get("status") != "error" and bl.get("status") != "error":
        pkg_pl = _to_float(pl.get("fields", {}).get("total_packages"))
        pkg_bl = _to_float(bl.get("fields", {}).get("total_packages"))
        if pkg_pl is None or pkg_bl is None:
            missing_side = "packing_list" if pkg_pl is None else "bill_of_lading"
            issues.append(
                {
                    "code": RuleCode.UNCOMPARED.value,
                    "severity": RULE_SEVERITY[RuleCode.UNCOMPARED],
                    "doc_id": pl.get("doc_id") if pkg_pl is None else bl.get("doc_id"),
                    "doc2_id": None,
                    "field_key": "total_packages",
                    "row_idx": None,
                    "val_left": None,
                    "val_right": None,
                    "message": f"Chưa đối chiếu được: thiếu total_packages ở {missing_side}",
                }
            )
        elif abs(pkg_pl - pkg_bl) > qty_tol:
            issues.append(
                {
                    "code": RuleCode.QTY_MISMATCH.value,
                    "severity": RULE_SEVERITY[RuleCode.QTY_MISMATCH],
                    "doc_id": pl.get("doc_id"),
                    "doc2_id": bl.get("doc_id"),
                    "field_key": "total_packages",
                    "row_idx": None,
                    "val_left": str(pkg_pl),
                    "val_right": str(pkg_bl),
                    "message": (
                        f"Total packages mismatch: packing_list={pkg_pl}, "
                        f"bill_of_lading={pkg_bl}"
                    ),
                }
            )

    return issues
