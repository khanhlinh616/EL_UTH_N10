"""FR-13: Orchestrate all validation rules on a document set."""

from app.val.cons import check_consistency
from app.val.qty import check_quantities
from app.val.req import check_required
from app.val.wt import check_weights


def validate_set(docs_data: dict[str, dict], config: dict | None = None) -> list[dict]:
    cfg = config or {}
    issues: list[dict] = []
    issues.extend(check_required(docs_data))
    issues.extend(check_quantities(docs_data, qty_tol=float(cfg.get("qty_tol", 0.0))))
    issues.extend(
        check_weights(
            docs_data,
            wt_tol_kg=float(cfg.get("wt_tol_kg", 0.5)),
            wt_tol_pct=float(cfg.get("wt_tol_pct", 0.01)),
            wt_decimals=int(cfg.get("wt_decimals", 3)),
        )
    )
    issues.extend(check_consistency(docs_data, amt_tol=float(cfg.get("amt_tol", 0.01))))
    return issues
