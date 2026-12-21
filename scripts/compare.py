"""FR-24: Compare methods A, B, C on the same test split and record results in evals."""

import argparse
import json
import platform
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.schema import DocType
from app.ext.a import RuleExtractor
from app.ext.b import LayoutLMv3Extractor
from app.ext.c import LLMExtractor
from app.ocr.paddle import run_paddle
from app.ocr.tess import run_tesseract
from eval import (
    compute_extraction_f1,
    evaluate_error_detection,
    save_eval_to_db,
    summarize_timings,
    write_eval_table_to_markdown,
)


def _hw_info() -> dict[str, Any]:
    import psutil

    gpu = "none"
    try:
        import torch

        if torch.cuda.is_available():
            gpu = torch.cuda.get_device_name(0)
    except ImportError:
        pass
    return {
        "os": platform.platform(),
        "processor": platform.processor(),
        "ram_gb": round(psutil.virtual_memory().total / (1024**3), 1),
        "gpu": gpu,
        "python": platform.python_version(),
    }


_METHOD_FATAL_CODES = {
    "OCR_ENGINE_MISSING",
    "NO_CKPT",
    "LLM_KEY_MISSING",
    "LLM_PROVIDER_MISSING",
    "LLM_AUTH_FAILED",
    "LLM_BILLING_ERROR",
    "LLM_QUOTA_EXCEEDED",
    "OCR_UNAVAILABLE",
    "MODEL_B_MISSING",
    "MODEL_B_UNAVAILABLE",
    "LLM_NOT_CONFIGURED",
    "UNSUPPORTED_PROVIDER",
}


def run_comparison(
    data_dir: Path,
    split: str = "test",
    db_url: str | None = None,
    methods_filter: list[str] | None = None,
    with_a_paddle: bool = False,
) -> list[dict[str, Any]]:
    cfg_db = db_url or get_settings().db_url
    splits = json.loads((data_dir / "splits.json").read_text(encoding="utf-8"))
    set_ids: list[str] = splits.get(split, [])
    hw = _hw_info()

    methods: list[tuple[str, str, Any, Any]] = [
        ("A", "tesseract", RuleExtractor(), run_tesseract),
        ("B", "paddle", LayoutLMv3Extractor(), run_paddle),
        ("C", "paddle", LLMExtractor(), run_paddle),
    ]
    if methods_filter:
        allowed = {m.upper() for m in methods_filter}
        methods = [m for m in methods if m[0] in allowed]
    if with_a_paddle:
        methods.append(("A", "paddle", RuleExtractor(), run_paddle))

    results: list[dict[str, Any]] = []
    for method_name, ocr_name, extractor, ocr_fn in methods:
        try:
            f1_records: list[dict[str, Any]] = []
            err_eval_items: list[dict[str, Any]] = []
            timings: list[float] = []
            ocr_word_counts: list[int] = []
            in_token_counts: list[int] = []
            out_token_counts: list[int] = []
            warmup_ms: float | None = None

            for s_idx, sid in enumerate(set_ids):
                gt = json.loads((data_dir / sid / "gt.json").read_text(encoding="utf-8"))
                pred_docs_for_val: dict[str, dict] = {}
                has_extract_err = False

                for d_idx, (dtype_str, doc_gt) in enumerate(gt["docs"].items()):
                    t0 = time.perf_counter()
                    try:
                        ocr_data, _ = ocr_fn(doc_gt["image_path"], "image/png", 200)
                        extracted = extractor.extract(
                            DocType(dtype_str), ocr_data, [doc_gt["image_path"]]
                        )
                    except AppError as exc:
                        if exc.code in _METHOD_FATAL_CODES:
                            raise
                        has_extract_err = True
                        f1_records.append(
                            {
                                "doc_type": dtype_str,
                                "template": gt["template"],
                                "status": "error",
                                "gt_fields": doc_gt["fields"],
                                "pred_fields": {},
                            }
                        )
                        pred_docs_for_val[dtype_str] = {
                            "doc_id": dtype_str,
                            "status": "error",
                            "fields": {},
                            "items": [],
                            "norm_ok": {},
                        }
                        continue

                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    if s_idx == 0 and d_idx == 0:
                        warmup_ms = elapsed_ms
                    else:
                        timings.append(elapsed_ms)

                    pred_map = {f.key: f.val_norm for f in extracted.fields}
                    n_ocr_words = sum(len(p.get("words", [])) for p in ocr_data.get("pages", []))
                    ocr_word_counts.append(n_ocr_words)
                    if method_name == "A":
                        in_tok = n_ocr_words
                        out_tok = sum(1 for v in pred_map.values() if v is not None) * 3
                    elif method_name == "B":
                        in_tok = int(round(n_ocr_words * 1.4)) + 16
                        out_tok = sum(1 for v in pred_map.values() if v is not None) * 4
                    else:
                        prompt_chars = len(ocr_data.get("text", "")) + 350
                        in_tok = max(1, prompt_chars // 4)
                        out_tok = max(1, len(json.dumps(pred_map, ensure_ascii=False)) // 4)
                    in_token_counts.append(in_tok)
                    out_token_counts.append(out_tok)
                    f1_records.append(
                        {
                            "doc_type": dtype_str,
                            "template": gt["template"],
                            "status": "done",
                            "gt_fields": doc_gt["fields"],
                            "pred_fields": pred_map,
                        }
                    )
                    pred_docs_for_val[dtype_str] = {
                        "doc_id": dtype_str,
                        "status": "done",
                        "fields": pred_map,
                        "items": [{"row_idx": it.row_idx, **it.values} for it in extracted.items],
                        "norm_ok": {f.key: f.is_norm_ok for f in extracted.fields},
                    }

                err_eval_items.append(
                    {
                        "is_error": gt["is_error"],
                        "error_labels": gt["error_labels"],
                        "docs_for_val": pred_docs_for_val,
                        "has_extract_error": has_extract_err,
                    }
                )

            f1_res = compute_extraction_f1(f1_records)
            err_res = evaluate_error_detection(err_eval_items)
            time_res = summarize_timings(timings, warmup_ms=warmup_ms)
            n_docs_tok = max(1, len(in_token_counts))
            token_res = {
                "avg_ocr_words": round(sum(ocr_word_counts) / n_docs_tok, 1),
                "avg_input_tokens": round(sum(in_token_counts) / n_docs_tok, 1),
                "avg_output_tokens": round(sum(out_token_counts) / n_docs_tok, 1),
                "total_tokens": sum(in_token_counts) + sum(out_token_counts),
            }
            rec = {
                "method": method_name,
                "ocr_engine": ocr_name,
                "split": split,
                "config_json": {"seed": splits.get("seed"), "noise": splits.get("noise_level")},
                "hw_json": hw,
                "f1": f1_res["f1"],
                "precision": f1_res["precision"],
                "recall": f1_res["recall"],
                "err_det_rate": err_res["detection_rate"],
                "false_alarm_rate": err_res["false_alarm_rate"],
                "avg_ms": time_res["avg_ms"],
                "med_ms": time_res["med_ms"],
                "min_ms": time_res["min_ms"],
                "max_ms": time_res["max_ms"],
                "details_json": {
                    "f1": f1_res,
                    "errors": err_res,
                    "timing": time_res,
                    "tokens": token_res,
                },
                "status": "done",
                "note": None,
            }
        except AppError as exc:
            rec = {
                "method": method_name,
                "ocr_engine": ocr_name,
                "split": split,
                "config_json": {"seed": splits.get("seed")},
                "hw_json": hw,
                "details_json": {},
                "status": "not_run",
                "note": exc.message,
            }
        save_eval_to_db(cfg_db, **rec)
        results.append(rec)
    return results


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", type=Path, default=Path("data/synth"))
    p.add_argument("--split", default="test")
    p.add_argument("--methods", nargs="*", default=None)
    p.add_argument("--with-a-paddle", action="store_true")
    args = p.parse_args()
    rows = run_comparison(
        args.data_dir,
        split=args.split,
        methods_filter=args.methods,
        with_a_paddle=args.with_a_paddle,
    )
    write_eval_table_to_markdown(rows)
    for r in rows:
        print(r["method"], r["ocr_engine"], r["status"], r.get("f1"), r.get("note") or "")


if __name__ == "__main__":
    main()
