"""FR-21, FR-22, FR-23: Evaluation metrics for extraction F1, error detection, and timing."""

import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.db import make_engine, make_session_factory
from app.core.norm import norm_cmp_str
from app.models.db import Base
from app.repo.evals import EvalRepo
from app.val.issue import validate_set


def values_match(pred: Any, gt: Any) -> bool:
    if pred is None or gt is None:
        return False
    if isinstance(gt, (int, float)) and not isinstance(gt, bool):
        try:
            return abs(float(pred) - float(gt)) <= 1e-3
        except (TypeError, ValueError):
            return False
    return norm_cmp_str(str(pred)) == norm_cmp_str(str(gt))


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1}


def compute_extraction_f1(records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Each record: {
        "doc_type": str,
        "template": str,
        "status": "done"|"error",
        "gt_fields": dict[str, Any],
        "pred_fields": dict[str, Any],
    }
    """
    tot_tp = tot_fp = tot_fn = 0
    error_docs = 0
    by_field: dict[str, list[int]] = {}
    by_doc_type: dict[str, list[int]] = {}
    by_template: dict[str, list[int]] = {}

    def _add(bucket: dict[str, list[int]], key: str, tp: int, fp: int, fn: int) -> None:
        if key not in bucket:
            bucket[key] = [0, 0, 0]
        bucket[key][0] += tp
        bucket[key][1] += fp
        bucket[key][2] += fn

    for rec in records:
        dtype = rec["doc_type"]
        tpl = rec.get("template", "unknown")
        gt_fields = rec["gt_fields"]
        is_err = rec.get("status") == "error"
        if is_err:
            error_docs += 1
            pred_fields = {k: None for k in gt_fields}
        else:
            pred_fields = rec.get("pred_fields", {})

        all_keys = set(gt_fields.keys()) | set(pred_fields.keys())
        for k in all_keys:
            gt_v = gt_fields.get(k)
            pred_v = pred_fields.get(k)
            tp = fp = fn = 0
            if pred_v is not None and gt_v is not None and values_match(pred_v, gt_v):
                tp = 1
            else:
                if pred_v is not None:
                    fp = 1
                if gt_v is not None:
                    fn = 1
            tot_tp += tp
            tot_fp += fp
            tot_fn += fn
            _add(by_field, k, tp, fp, fn)
            _add(by_doc_type, dtype, tp, fp, fn)
            _add(by_template, tpl, tp, fp, fn)

    overall = _prf(tot_tp, tot_fp, tot_fn)
    overall["error_docs"] = error_docs
    overall["by_field"] = {k: _prf(*v) for k, v in sorted(by_field.items())}
    overall["by_doc_type"] = {k: _prf(*v) for k, v in sorted(by_doc_type.items())}
    overall["by_template"] = {k: _prf(*v) for k, v in sorted(by_template.items())}
    return overall


def evaluate_error_detection(sets_eval: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Each item: {
        "is_error": bool,
        "error_labels": list[dict],
        "docs_for_val": dict[str, dict],  # input for validate_set
        "has_extract_error": bool (optional),
    }
    """
    total_injected = 0
    detected = 0
    by_code: dict[str, list[int]] = {}
    clean_total = 0
    clean_false_alarms = 0
    unmatched_issues = 0
    extract_error_sets = 0

    for item in sets_eval:
        if item.get("has_extract_error"):
            extract_error_sets += 1
            for lb in item.get("error_labels", []):
                code = lb["rule_code"]
                total_injected += 1
                by_code.setdefault(code, [0, 0])[1] += 1
            continue

        issues = validate_set(item["docs_for_val"])
        if not item["is_error"]:
            clean_total += 1
            if any(i["severity"] == "error" for i in issues):
                clean_false_alarms += 1
            unmatched_issues += len(issues)
        else:
            labels = item.get("error_labels", [])
            matched_idx: set[int] = set()
            for lb in labels:
                code = lb["rule_code"]
                total_injected += 1
                by_code.setdefault(code, [0, 0])[1] += 1
                found = False
                for idx, iss in enumerate(issues):
                    if iss["code"] == code and (
                        not lb.get("doc_type")
                        or iss.get("doc_id") == lb.get("doc_type")
                        or iss.get("doc2_id") == lb.get("doc_type")
                        or code == "DOC_MISSING"
                    ):
                        found = True
                        matched_idx.add(idx)
                        break
                if found:
                    detected += 1
                    by_code[code][0] += 1
            unmatched_issues += max(0, len(issues) - len(matched_idx))

    return {
        "total_injected": total_injected,
        "detected": detected,
        "detection_rate": (detected / total_injected) if total_injected > 0 else 0.0,
        "by_code": {
            k: {"detected": v[0], "total": v[1], "rate": (v[0] / v[1]) if v[1] > 0 else 0.0}
            for k, v in sorted(by_code.items())
        },
        "clean_total": clean_total,
        "clean_false_alarms": clean_false_alarms,
        "false_alarm_rate": (clean_false_alarms / clean_total) if clean_total > 0 else 0.0,
        "unmatched_issues": unmatched_issues,
        "extract_error_sets": extract_error_sets,
    }


def summarize_timings(
    doc_times_ms: list[float], warmup_ms: float | None = None
) -> dict[str, float | None]:
    if not doc_times_ms:
        return {
            "avg_ms": None,
            "med_ms": None,
            "min_ms": None,
            "max_ms": None,
            "warmup_ms": warmup_ms,
        }
    return {
        "avg_ms": statistics.mean(doc_times_ms),
        "med_ms": statistics.median(doc_times_ms),
        "min_ms": min(doc_times_ms),
        "max_ms": max(doc_times_ms),
        "warmup_ms": warmup_ms,
    }


def save_eval_to_db(db_url: str, **kwargs) -> int:
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    session = make_session_factory(engine)()
    try:
        rec = EvalRepo(session).create(**kwargs)
        session.commit()
        return rec.id
    finally:
        session.close()
