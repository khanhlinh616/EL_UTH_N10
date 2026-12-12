"""FR-12: Internal invoice consistency, format validity, and common ID matching."""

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


def check_consistency(docs_data: dict[str, dict], amt_tol: float = 0.01) -> list[dict]:
    issues: list[dict] = []

    for doc_type, doc in docs_data.items():
        if doc.get("status") == "error":
            continue
        doc_id = doc.get("doc_id")
        for key, ok in doc.get("norm_ok", {}).items():
            if ok is False:
                issues.append(
                    {
                        "code": RuleCode.FORMAT_INVALID.value,
                        "severity": RULE_SEVERITY[RuleCode.FORMAT_INVALID],
                        "doc_id": doc_id,
                        "doc2_id": None,
                        "field_key": key,
                        "row_idx": None,
                        "val_left": str(doc.get("fields", {}).get(key)),
                        "val_right": None,
                        "message": f"{doc_type}: invalid format for '{key}'",
                    }
                )

    inv = docs_data.get(DocType.INVOICE.value)
    if inv and inv.get("status") != "error":
        inv_id = inv.get("doc_id")
        line_sum = 0.0
        has_all_amounts = True
        inv_items = inv.get("items", [])
        for idx, it in enumerate(inv_items):
            r_idx = it.get("row_idx", idx)
            qty = _to_float(it.get("qty"))
            price = _to_float(it.get("unit_price"))
            amt = _to_float(it.get("amount"))
            if qty is not None and price is not None and amt is not None:
                expected = qty * price
                if abs(expected - amt) > amt_tol:
                    issues.append(
                        {
                            "code": RuleCode.AMT_MISMATCH.value,
                            "severity": RULE_SEVERITY[RuleCode.AMT_MISMATCH],
                            "doc_id": inv_id,
                            "doc2_id": None,
                            "field_key": "amount",
                            "row_idx": r_idx,
                            "val_left": f"{expected:.2f}",
                            "val_right": f"{amt:.2f}",
                            "message": (
                                f"Invoice row {r_idx + 1}: qty * unit_price ({expected:.2f}) "
                                f"!= amount ({amt:.2f})"
                            ),
                        }
                    )
            if amt is not None:
                line_sum += amt
            else:
                has_all_amounts = False

        total_amt = _to_float(inv.get("fields", {}).get("total_amount"))
        if inv_items and has_all_amounts and total_amt is not None:
            if abs(line_sum - total_amt) > amt_tol:
                issues.append(
                    {
                        "code": RuleCode.TOTAL_MISMATCH.value,
                        "severity": RULE_SEVERITY[RuleCode.TOTAL_MISMATCH],
                        "doc_id": inv_id,
                        "doc2_id": None,
                        "field_key": "total_amount",
                        "row_idx": None,
                        "val_left": f"{line_sum:.2f}",
                        "val_right": f"{total_amt:.2f}",
                        "message": (
                            f"Invoice total ({total_amt:.2f}) != sum of rows ({line_sum:.2f})"
                        ),
                    }
                )

    pl = docs_data.get(DocType.PACKING_LIST.value)
    bl = docs_data.get(DocType.BILL_OF_LADING.value)

    if inv and pl and inv.get("status") != "error" and pl.get("status") != "error":
        for key in ("invoice_no", "po_no"):
            v1 = inv.get("fields", {}).get(key)
            v2 = pl.get("fields", {}).get(key)
            if v1 and v2 and norm_cmp_str(str(v1)) != norm_cmp_str(str(v2)):
                issues.append(
                    {
                        "code": RuleCode.ID_MISMATCH.value,
                        "severity": RULE_SEVERITY[RuleCode.ID_MISMATCH],
                        "doc_id": inv.get("doc_id"),
                        "doc2_id": pl.get("doc_id"),
                        "field_key": key,
                        "row_idx": None,
                        "val_left": str(v1),
                        "val_right": str(v2),
                        "message": f"{key} mismatch: invoice='{v1}', packing_list='{v2}'",
                    }
                )

    if pl and bl and pl.get("status") != "error" and bl.get("status") != "error":
        for key in ("shipper", "consignee"):
            v1 = pl.get("fields", {}).get(key)
            v2 = bl.get("fields", {}).get(key)
            if v1 and v2 and norm_cmp_str(str(v1)) != norm_cmp_str(str(v2)):
                issues.append(
                    {
                        "code": RuleCode.ID_MISMATCH.value,
                        "severity": RULE_SEVERITY[RuleCode.ID_MISMATCH],
                        "doc_id": pl.get("doc_id"),
                        "doc2_id": bl.get("doc_id"),
                        "field_key": key,
                        "row_idx": None,
                        "val_left": str(v1),
                        "val_right": str(v2),
                        "message": f"{key} mismatch: packing_list='{v1}', bill_of_lading='{v2}'",
                    }
                )

    return issues
