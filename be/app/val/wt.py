"""FR-11: Cross-document and internal weight validation."""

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


def check_weights(
    docs_data: dict[str, dict],
    wt_tol_kg: float = 0.5,
    wt_tol_pct: float = 0.01,
    wt_decimals: int = 3,
) -> list[dict]:
    issues: list[dict] = []
    pl = docs_data.get(DocType.PACKING_LIST.value)
    bl = docs_data.get(DocType.BILL_OF_LADING.value)

    if pl and pl.get("status") != "error":
        pl_fields = pl.get("fields", {})
        net_tot = _to_float(pl_fields.get("total_net_wt"))
        gross_tot = _to_float(pl_fields.get("total_gross_wt"))
        if net_tot is not None and gross_tot is not None:
            if round(net_tot, wt_decimals) > round(gross_tot, wt_decimals):
                issues.append(
                    {
                        "code": RuleCode.WT_MISMATCH.value,
                        "severity": RULE_SEVERITY[RuleCode.WT_MISMATCH],
                        "doc_id": pl.get("doc_id"),
                        "doc2_id": None,
                        "field_key": "total_net_wt",
                        "row_idx": None,
                        "val_left": str(net_tot),
                        "val_right": str(gross_tot),
                        "message": (
                            f"Net weight ({net_tot} kg) exceeds gross weight ({gross_tot} kg)"
                        ),
                    }
                )

        for idx, it in enumerate(pl.get("items", [])):
            r_idx = it.get("row_idx", idx)
            net_r = _to_float(it.get("net_wt"))
            gross_r = _to_float(it.get("gross_wt"))
            if net_r is not None and gross_r is not None:
                if round(net_r, wt_decimals) > round(gross_r, wt_decimals):
                    issues.append(
                        {
                            "code": RuleCode.WT_MISMATCH.value,
                            "severity": RULE_SEVERITY[RuleCode.WT_MISMATCH],
                            "doc_id": pl.get("doc_id"),
                            "doc2_id": None,
                            "field_key": "net_wt",
                            "row_idx": r_idx,
                            "val_left": str(net_r),
                            "val_right": str(gross_r),
                            "message": (
                                f"Row {r_idx + 1}: net weight ({net_r} kg) "
                                f"exceeds gross weight ({gross_r} kg)"
                            ),
                        }
                    )

    if pl and bl and pl.get("status") != "error" and bl.get("status") != "error":
        gross_pl = _to_float(pl.get("fields", {}).get("total_gross_wt"))
        gross_bl = _to_float(bl.get("fields", {}).get("total_gross_wt"))
        if gross_pl is None or gross_bl is None:
            missing_side = "packing_list" if gross_pl is None else "bill_of_lading"
            issues.append(
                {
                    "code": RuleCode.UNCOMPARED.value,
                    "severity": RULE_SEVERITY[RuleCode.UNCOMPARED],
                    "doc_id": pl.get("doc_id") if gross_pl is None else bl.get("doc_id"),
                    "doc2_id": None,
                    "field_key": "total_gross_wt",
                    "row_idx": None,
                    "val_left": None,
                    "val_right": None,
                    "message": f"Chưa đối chiếu được: thiếu total_gross_wt ở {missing_side}",
                }
            )
        else:
            g_pl = round(gross_pl, wt_decimals)
            g_bl = round(gross_bl, wt_decimals)
            diff = abs(g_pl - g_bl)
            allowed = max(wt_tol_kg, wt_tol_pct * max(g_pl, g_bl))
            if diff > allowed:
                issues.append(
                    {
                        "code": RuleCode.WT_MISMATCH.value,
                        "severity": RULE_SEVERITY[RuleCode.WT_MISMATCH],
                        "doc_id": pl.get("doc_id"),
                        "doc2_id": bl.get("doc_id"),
                        "field_key": "total_gross_wt",
                        "row_idx": None,
                        "val_left": str(g_pl),
                        "val_right": str(g_bl),
                        "message": (
                            f"Gross weight mismatch: packing_list={g_pl} kg, "
                            f"bill_of_lading={g_bl} kg (diff={diff:.3f} kg)"
                        ),
                    }
                )

    return issues
