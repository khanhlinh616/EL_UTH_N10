"""Service layer for viewing, editing, restoring, and confirming/rejecting sets (FR-14..16)."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.norm import norm_currency, norm_date, norm_number, norm_text, norm_weight
from app.core.schema import DOC_SCHEMAS, DocType, SetStatus
from app.models.db import Doc, FieldVal, ItemRow
from app.repo.runs import RunRepo
from app.repo.sets import SetRepo
from app.svc.pipeline import build_docs_data_from_run
from app.val.issue import validate_set


def get_set_detail(db: Session, set_id: int) -> dict:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")

    latest_run = run_repo.get_latest_run(set_id)
    runs = run_repo.list_runs(set_id)
    fields = run_repo.get_fields(latest_run.id) if latest_run else []
    items = run_repo.get_items(latest_run.id) if latest_run else []
    issues = run_repo.list_issues(set_id, latest_run.id if latest_run else None)

    return {
        "id": doc_set.id,
        "name": doc_set.name,
        "status": doc_set.status,
        "note": doc_set.note,
        "err_step": doc_set.err_step,
        "err_msg": doc_set.err_msg,
        "created_at": doc_set.created_at,
        "confirmed_at": doc_set.confirmed_at,
        "docs": [
            {
                "id": d.id,
                "doc_type": d.doc_type,
                "orig_name": d.orig_name,
                "mime_type": d.mime_type,
                "page_count": d.page_count,
                "page_sizes": d.page_sizes_json,
                "status": d.status,
                "err_msg": d.err_msg,
            }
            for d in doc_set.docs
        ],
        "latest_run": (
            {
                "id": latest_run.id,
                "method": latest_run.method,
                "ocr_engine": latest_run.ocr_engine,
                "device": latest_run.device,
                "ocr_ms": latest_run.ocr_ms,
                "ext_ms": latest_run.ext_ms,
                "val_ms": latest_run.val_ms,
                "total_ms": latest_run.total_ms,
                "status": latest_run.status,
                "err_step": latest_run.err_step,
                "err_msg": latest_run.err_msg,
                "created_at": latest_run.created_at,
            }
            if latest_run
            else None
        ),
        "runs": [
            {
                "id": r.id,
                "method": r.method,
                "ocr_engine": r.ocr_engine,
                "status": r.status,
                "total_ms": r.total_ms,
                "created_at": r.created_at,
            }
            for r in runs
        ],
        "fields": [
            {
                "id": f.id,
                "doc_id": f.doc_id,
                "key": f.key,
                "val_model": f.val_model,
                "val_cur": f.val_cur,
                "raw_text": f.raw_text,
                "unit": f.unit,
                "conf": f.conf,
                "bbox": f.bbox_json,
                "page": f.page,
                "source": f.source,
                "is_norm_ok": f.is_norm_ok,
            }
            for f in fields
        ],
        "items": [
            {
                "id": it.id,
                "doc_id": it.doc_id,
                "row_idx": it.row_idx,
                "data_model": it.data_model_json,
                "data_cur": it.data_cur_json,
                "source": it.source,
            }
            for it in items
        ],
        "issues": [
            {
                "id": iss.id,
                "code": iss.code,
                "severity": iss.severity,
                "doc_id": iss.doc_id,
                "doc2_id": iss.doc2_id,
                "field_key": iss.field_key,
                "row_idx": iss.row_idx,
                "val_left": iss.val_left,
                "val_right": iss.val_right,
                "message": iss.message,
                "status": iss.status,
            }
            for iss in issues
        ],
    }


def _revalidate_latest(db: Session, set_id: int, run_id: int) -> None:
    run_repo = RunRepo(db)
    docs_data = build_docs_data_from_run(db, set_id, run_id)
    issues = validate_set(docs_data)
    run_repo.replace_issues(set_id, run_id, issues)


def edit_field(db: Session, set_id: int, field_id: int, new_value: str | None) -> FieldVal:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")
    if doc_set.status not in (SetStatus.REVIEW.value, SetStatus.REJECTED.value):
        raise AppError(
            409,
            "READ_ONLY",
            f"Cannot edit fields when set status is '{doc_set.status}'",
        )

    field = db.get(FieldVal, field_id)
    if not field:
        raise AppError(404, "FIELD_NOT_FOUND", f"Field {field_id} not found")
    doc = db.get(Doc, field.doc_id)
    if not doc or doc.set_id != set_id:
        raise AppError(404, "FIELD_NOT_FOUND", f"Field {field_id} does not belong to set {set_id}")

    schema = DOC_SCHEMAS[DocType(doc.doc_type)]
    fspec = next((f for f in schema.fields if f.key == field.key), None)
    if new_value is None or (isinstance(new_value, str) and not new_value.strip()):
        norm_val_str: str | None = None
    elif fspec and fspec.dtype == "date":
        val, ok = norm_date(new_value)
        if not ok:
            raise AppError(422, "FORMAT_INVALID", f"Invalid date format for '{field.key}'")
        norm_val_str = str(val)
    elif field.key in ("total_net_wt", "total_gross_wt"):
        val, unit, ok = norm_weight(new_value)
        if not ok:
            raise AppError(422, "FORMAT_INVALID", f"Invalid weight value for '{field.key}'")
        field.unit = unit
        norm_val_str = str(val)
    elif fspec and fspec.dtype == "number":
        val, ok = norm_number(new_value)
        if not ok:
            raise AppError(422, "FORMAT_INVALID", f"Invalid numeric value for '{field.key}'")
        norm_val_str = str(val)
    elif field.key == "currency":
        norm_val_str = norm_currency(new_value)
    else:
        norm_val_str = norm_text(new_value)

    run_repo.update_field_manual(field, norm_val_str)
    _revalidate_latest(db, set_id, field.run_id)
    db.commit()
    db.refresh(field)
    return field


def restore_field(db: Session, set_id: int, field_id: int) -> FieldVal:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")
    if doc_set.status not in (SetStatus.REVIEW.value, SetStatus.REJECTED.value):
        raise AppError(409, "READ_ONLY", f"Cannot restore when set status is '{doc_set.status}'")

    field = db.get(FieldVal, field_id)
    if not field:
        raise AppError(404, "FIELD_NOT_FOUND", f"Field {field_id} not found")
    doc = db.get(Doc, field.doc_id)
    if not doc or doc.set_id != set_id:
        raise AppError(404, "FIELD_NOT_FOUND", f"Field {field_id} does not belong to set {set_id}")

    run_repo.restore_field(field)
    _revalidate_latest(db, set_id, field.run_id)
    db.commit()
    db.refresh(field)
    return field


def update_item(db: Session, set_id: int, item_id: int, data: dict) -> ItemRow:
    set_repo = SetRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")
    if doc_set.status not in (SetStatus.REVIEW.value, SetStatus.REJECTED.value):
        raise AppError(409, "READ_ONLY", f"Cannot edit items when set status is '{doc_set.status}'")

    item = db.get(ItemRow, item_id)
    if not item:
        raise AppError(404, "ITEM_NOT_FOUND", f"Item {item_id} not found")
    doc = db.get(Doc, item.doc_id)
    if not doc or doc.set_id != set_id:
        raise AppError(404, "ITEM_NOT_FOUND", f"Item {item_id} does not belong to set {set_id}")

    item.data_cur_json = dict(data)
    item.source = "manual"
    db.flush()
    _revalidate_latest(db, set_id, item.run_id)
    db.commit()
    db.refresh(item)
    return item


def decide_set(db: Session, set_id: int, decision: str, note: str | None = None) -> dict:
    set_repo = SetRepo(db)
    run_repo = RunRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")
    if doc_set.status != SetStatus.REVIEW.value:
        raise AppError(
            409,
            "INVALID_STATE",
            f"Can only confirm or reject from 'review' status (current: '{doc_set.status}')",
        )
    if decision not in (SetStatus.CONFIRMED.value, SetStatus.REJECTED.value):
        raise AppError(400, "INVALID_DECISION", f"Unsupported decision: {decision}")

    clean_note = (note or "").strip()
    if decision == SetStatus.REJECTED.value and not clean_note:
        raise AppError(422, "NOTE_REQUIRED", "A reason is required when rejecting a document set")

    if decision == SetStatus.CONFIRMED.value:
        latest_run = run_repo.get_latest_run(set_id)
        issues = run_repo.list_issues(set_id, latest_run.id if latest_run else None)
        open_errors = [i for i in issues if i.status == "open" and i.severity == "error"]
        if open_errors and not clean_note:
            raise AppError(
                422,
                "NOTE_REQUIRED",
                "A note is required when confirming a set with open errors",
            )

    set_repo.set_status(doc_set, decision, note=clean_note or None)
    db.commit()
    return {"id": doc_set.id, "status": doc_set.status, "note": doc_set.note}


def reopen_set(db: Session, set_id: int) -> dict:
    set_repo = SetRepo(db)
    doc_set = set_repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")
    if doc_set.status not in (SetStatus.CONFIRMED.value, SetStatus.REJECTED.value):
        raise AppError(
            409,
            "INVALID_STATE",
            f"Can only reopen confirmed or rejected sets (current: '{doc_set.status}')",
        )
    set_repo.set_status(doc_set, SetStatus.REVIEW.value)
    db.commit()
    return {"id": doc_set.id, "status": doc_set.status}
