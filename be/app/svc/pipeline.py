"""Pipeline orchestration and state machine for FR-03."""

import time
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import DOC_TYPE_LABELS, AppError
from app.core.schema import DOC_SCHEMAS, DocType, ExtractedDoc, SetStatus
from app.ext.base import BaseExtractor
from app.ext.c import check_llm_daily_quota
from app.models.db import Run
from app.repo.runs import RunRepo
from app.repo.sets import SetRepo
from app.val.issue import validate_set

OCRRunner = Callable[[str, str, int], tuple[dict[str, Any], float]]

_OCR_RUNNERS: dict[str, OCRRunner] = {}
_EXTRACTORS: dict[str, BaseExtractor] = {}


def register_ocr_runner(name: str, runner: OCRRunner) -> None:
    _OCR_RUNNERS[name] = runner


def register_extractor(method: str, extractor: BaseExtractor) -> None:
    _EXTRACTORS[method] = extractor


def _default_ocr_engine(method: str) -> str:
    return "tesseract" if method == "A" else "paddle"


def build_docs_data_from_run(db: Session, set_id: int, run_id: int) -> dict[str, dict]:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        return {}

    fields = run_repo.get_fields(run_id)
    items = run_repo.get_items(run_id)
    docs_data: dict[str, dict] = {}
    for doc in doc_set.docs:
        doc_fields = [f for f in fields if f.doc_id == doc.id]
        doc_items = [it for it in items if it.doc_id == doc.id]
        fmap: dict[str, Any] = {}
        norm_ok: dict[str, bool] = {}
        for f in doc_fields:
            fmap[f.key] = f.val_cur
            norm_ok[f.key] = f.is_norm_ok
        imap = [{"row_idx": it.row_idx, **it.data_cur_json} for it in doc_items]
        docs_data[doc.doc_type] = {
            "doc_id": doc.id,
            "status": doc.status,
            "fields": fmap,
            "items": imap,
            "norm_ok": norm_ok,
        }
    return docs_data


def start_run(
    db: Session,
    set_id: int,
    method: str,
    ocr_engine: str | None = None,
    overwrite_manual: bool = False,
    settings: Settings | None = None,
) -> Run:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError("SET_NOT_FOUND", detail=f"set_id={set_id}")

    if doc_set.status == SetStatus.RUNNING.value:
        raise AppError("ALREADY_RUNNING")
    if doc_set.status == SetStatus.CONFIRMED.value:
        raise AppError("SET_CONFIRMED")
    if doc_set.status not in (
        SetStatus.NEW.value,
        SetStatus.ERROR.value,
        SetStatus.REVIEW.value,
        SetStatus.REJECTED.value,
    ):
        raise AppError("INVALID_STATE", detail=f"status={doc_set.status}")

    if not doc_set.docs:
        raise AppError("NO_DOCS")

    if method == "C":
        cfg = settings or get_settings()
        check_llm_daily_quota(cfg.data_dir, cfg.llm_daily_max)

    latest_run = run_repo.get_latest_run(set_id)
    if latest_run and not overwrite_manual:
        has_manual = any(f.source == "manual" for f in run_repo.get_fields(latest_run.id))
        if has_manual:
            raise AppError("MANUAL_EDITS_EXIST")

    engine_name = ocr_engine or _default_ocr_engine(method)
    set_repo.set_status(doc_set, SetStatus.RUNNING.value, err_step=None, err_msg=None)
    run = run_repo.create_run(
        set_id=set_id,
        method=method,
        ocr_engine=engine_name,
        config={"method": method, "ocr_engine": engine_name},
    )
    db.commit()
    db.refresh(run)
    return run


def execute_run(
    db: Session,
    run_id: int,
    ocr_dpi: int = 200,
    retry_failed_only: bool = False,
) -> Run:
    t0 = time.perf_counter()
    run = db.get(Run, run_id)
    if not run:
        raise AppError("RUN_NOT_FOUND", detail=f"run_id={run_id}")

    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(run.set_id)
    if not doc_set:
        raise AppError("SET_NOT_FOUND", detail=f"set_id={run.set_id}")

    ocr_runner = _OCR_RUNNERS.get(run.ocr_engine)
    extractor = _EXTRACTORS.get(run.method)

    total_ocr_ms = 0.0
    total_ext_ms = 0.0

    try:
        for doc in doc_set.docs:
            if retry_failed_only and doc.status == "done":
                continue

            # 1. OCR step (with cache check)
            if doc.ocr_json and doc.ocr_engine == run.ocr_engine:
                ocr_data = doc.ocr_json
            else:
                cached = set_repo.find_cached_ocr(doc.file_hash, run.ocr_engine)
                if cached and cached.ocr_json:
                    ocr_data = cached.ocr_json
                    set_repo.save_ocr(doc, run.ocr_engine, ocr_data, cached.ocr_ms or 0.0)
                else:
                    if ocr_runner is None:
                        raise AppError(
                            "OCR_ENGINE_MISSING",
                            detail=f"OCR engine '{run.ocr_engine}' not registered",
                            engine=run.ocr_engine,
                            method=run.method,
                            alt="bộ OCR khác",
                        )
                    t_ocr = time.perf_counter()
                    ocr_data, _ = ocr_runner(doc.file_path, doc.mime_type, ocr_dpi)
                    elapsed_ocr = (time.perf_counter() - t_ocr) * 1000.0
                    if not (ocr_data.get("text") or "").strip():
                        raise AppError("NO_TEXT", name=doc.orig_name, page=1)
                    total_ocr_ms += elapsed_ocr
                    set_repo.save_ocr(doc, run.ocr_engine, ocr_data, elapsed_ocr)

            # 2. Extraction step
            if extractor is None:
                raise AppError(
                    "NO_CKPT" if run.method == "B" else "PIPELINE_ERROR",
                    detail=f"Extractor for method '{run.method}' not registered",
                )
            t_ext = time.perf_counter()
            dtype = DocType(doc.doc_type)
            extracted: ExtractedDoc = extractor.extract(dtype, ocr_data, None)
            total_ext_ms += (time.perf_counter() - t_ext) * 1000.0

            req_keys = {f.key for f in DOC_SCHEMAS[dtype].fields if f.required}
            non_null_req = sum(
                1 for f in extracted.fields if f.key in req_keys and f.val_norm is not None
            )
            if req_keys and non_null_req * 2 < len(req_keys):
                raise AppError(
                    "NOT_DOC",
                    detail=(
                        f"Only {non_null_req}/{len(req_keys)} required fields "
                        f"extracted for {doc.orig_name}"
                    ),
                    name=doc.orig_name,
                    doc_label=DOC_TYPE_LABELS.get(doc.doc_type, doc.doc_type),
                )

            for f in extracted.fields:
                val_str = None if f.val_norm is None else str(f.val_norm)
                run_repo.add_field(
                    run_id=run.id,
                    doc_id=doc.id,
                    key=f.key,
                    val_model=val_str,
                    raw_text=f.raw_text,
                    unit=f.unit,
                    conf=f.conf,
                    bbox=f.bbox,
                    page=f.page,
                    is_norm_ok=f.is_norm_ok,
                )
            for it in extracted.items:
                run_repo.add_item(run_id=run.id, doc_id=doc.id, row_idx=it.row_idx, data=it.values)

            doc.status = "done"
            doc.err_msg = None
            db.flush()

        # 3. Validation step
        t_val = time.perf_counter()
        docs_data = build_docs_data_from_run(db, doc_set.id, run.id)
        issues = validate_set(docs_data)
        run_repo.replace_issues(doc_set.id, run.id, issues)
        val_ms = (time.perf_counter() - t_val) * 1000.0

        total_ms = (time.perf_counter() - t0) * 1000.0
        run_repo.finish_run(
            run,
            device="cpu",
            ocr_ms=total_ocr_ms,
            ext_ms=total_ext_ms,
            val_ms=val_ms,
            total_ms=total_ms,
        )
        set_repo.set_status(doc_set, SetStatus.REVIEW.value, err_step=None, err_msg=None)
        db.commit()
        db.refresh(run)
        return run

    except AppError as exc:
        step = "ocr" if exc.code in ("OCR_ENGINE_MISSING", "OCR_FAILED", "NO_TEXT") else "extract"
        run_repo.fail_run(run, step, exc.message)
        set_repo.set_status(doc_set, SetStatus.ERROR.value, err_step=step, err_msg=exc.message)
        db.commit()
        return run
    except Exception as exc:
        err = AppError("PIPELINE_ERROR", detail=str(exc))
        run_repo.fail_run(run, "pipeline", err.message)
        set_repo.set_status(
            doc_set, SetStatus.ERROR.value, err_step="pipeline", err_msg=err.message
        )
        db.commit()
        return run
