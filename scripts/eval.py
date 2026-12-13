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


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def normalized_similarity(pred: Any, gt: Any) -> float:
    """1 - normalized Levenshtein distance in [0.0, 1.0]."""
    if pred is None or gt is None:
        return 0.0
    if values_match(pred, gt):
        return 1.0
    s_pred = norm_cmp_str(str(pred))
    s_gt = norm_cmp_str(str(gt))
    max_len = max(len(s_pred), len(s_gt))
    if max_len == 0:
        return 1.0
    return max(0.0, 1.0 - _levenshtein(s_pred, s_gt) / max_len)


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
    exact_docs = 0
    gt_non_null = 0
    pred_null_on_gt = 0
    sim_sum = 0.0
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
        doc_exact = not is_err
        for k in all_keys:
            gt_v = gt_fields.get(k)
            pred_v = pred_fields.get(k)
            tp = fp = fn = 0
            if gt_v is not None:
                gt_non_null += 1
                if pred_v is None:
                    pred_null_on_gt += 1
                sim_sum += normalized_similarity(pred_v, gt_v)
            if pred_v is not None and gt_v is not None and values_match(pred_v, gt_v):
                tp = 1
            else:
                if pred_v is not None or gt_v is not None:
                    doc_exact = False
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
        if doc_exact:
            exact_docs += 1

    overall = _prf(tot_tp, tot_fp, tot_fn)
    by_field_prf = {k: _prf(*v) for k, v in sorted(by_field.items())}
    macro_f1 = (
        sum(v["f1"] for v in by_field_prf.values()) / len(by_field_prf)
        if by_field_prf
        else 0.0
    )
    overall["macro_f1"] = macro_f1
    overall["doc_exact_match"] = exact_docs / len(records) if records else 0.0
    overall["null_rate"] = pred_null_on_gt / gt_non_null if gt_non_null > 0 else 0.0
    overall["avg_similarity"] = sim_sum / gt_non_null if gt_non_null > 0 else 0.0
    overall["error_docs"] = error_docs
    overall["by_field"] = by_field_prf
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

    err_tp = detected
    err_fp = unmatched_issues
    err_fn = max(0, total_injected - detected)
    err_prf = _prf(err_tp, err_fp, err_fn)

    return {
        "total_injected": total_injected,
        "detected": detected,
        "detection_rate": (detected / total_injected) if total_injected > 0 else 0.0,
        "err_precision": err_prf["precision"],
        "err_recall": err_prf["recall"],
        "err_f1": err_prf["f1"],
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
            "p95_ms": None,
            "min_ms": None,
            "max_ms": None,
            "docs_per_sec": None,
            "warmup_ms": warmup_ms,
        }
    sorted_t = sorted(doc_times_ms)
    p95_idx = min(len(sorted_t) - 1, int(0.95 * (len(sorted_t) - 1) + 0.9999))
    avg = statistics.mean(doc_times_ms)
    return {
        "avg_ms": avg,
        "med_ms": statistics.median(doc_times_ms),
        "p95_ms": sorted_t[p95_idx],
        "min_ms": min(doc_times_ms),
        "max_ms": max(doc_times_ms),
        "docs_per_sec": (1000.0 / avg) if avg > 0 else None,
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


def write_eval_table_to_markdown(
    rows: list[dict[str, Any]],
    md_path: Path = Path("docs/evaluation.md"),
) -> None:
    """Write or update the comparison table block in docs/evaluation.md."""
    header = (
        "| Phương pháp | OCR | Tập | F1 | Precision | Recall | "
        "Phát hiện lỗi | TB (ms) | Trạng thái |\n"
        "|---|---|---|---:|---:|---:|---:|---:|---|"
    )
    lines = ["<!-- EVAL_TABLE_START -->", header]
    for r in rows:
        f1 = f"{r['f1']:.3f}" if r.get("f1") is not None else "-"
        prec = f"{r['precision']:.3f}" if r.get("precision") is not None else "-"
        rec = f"{r['recall']:.3f}" if r.get("recall") is not None else "-"
        det = f"{r['err_det_rate'] * 100:.1f}%" if r.get("err_det_rate") is not None else "-"
        avg_ms = f"{r['avg_ms']:.1f}" if r.get("avg_ms") is not None else "-"
        status = "Đã chạy" if r.get("status") == "done" else f"Không chạy: {r.get('note') or ''}"
        lines.append(
            f"| {r['method']} | {r['ocr_engine']} | {r['split']} | "
            f"{f1} | {prec} | {rec} | {det} | {avg_ms} | {status} |"
        )
    lines.append("<!-- EVAL_TABLE_END -->")
    block = "\n".join(lines)

    existing = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
    start_tag = "<!-- EVAL_TABLE_START -->"
    end_tag = "<!-- EVAL_TABLE_END -->"
    if start_tag in existing and end_tag in existing:
        before = existing.split(start_tag, 1)[0].rstrip()
        after = existing.split(end_tag, 1)[1].lstrip()
        updated = f"{before}\n{block}\n{after}".rstrip() + "\n"
    else:
        updated = existing.rstrip() + f"\n\n## Bảng so sánh phương pháp\n\n{block}\n"
    md_path.write_text(updated, encoding="utf-8")
