"""API routes for document sets, uploads, processing runs, and manual review."""

import threading
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db_session
from app.core.errors import AppError
from app.repo.sets import SetRepo
from app.svc import pipeline as pipeline_svc
from app.svc import review as review_svc
from app.svc import sets as sets_svc

router = APIRouter(
    prefix="/api/sets",
    tags=["sets"],
    dependencies=[Depends(get_current_user)],
)


class CreateSetReq(BaseModel):
    name: str | None = None


class StartRunReq(BaseModel):
    method: str = "A"
    ocr_engine: str | None = None
    overwrite_manual: bool = False
    retry_failed_only: bool = False


class EditFieldReq(BaseModel):
    value: str | None = None


class EditItemReq(BaseModel):
    data: dict


class DecisionReq(BaseModel):
    decision: str
    note: str | None = None


def _run_in_background(
    session_factory,
    run_id: int,
    ocr_dpi: int,
    retry_failed_only: bool,
    job_semaphore: threading.Semaphore | None = None,
) -> None:
    if job_semaphore is not None:
        job_semaphore.acquire()
    try:
        db = session_factory()
        try:
            pipeline_svc.execute_run(
                db, run_id=run_id, ocr_dpi=ocr_dpi, retry_failed_only=retry_failed_only
            )
        finally:
            db.close()
    finally:
        if job_semaphore is not None:
            job_semaphore.release()


@router.post("", status_code=201)
def create_set(body: CreateSetReq, db: Session = Depends(get_db_session)):
    doc_set = sets_svc.create_set(db, name=body.name)
    return {"id": doc_set.id, "name": doc_set.name, "status": doc_set.status}


@router.get("")
def list_sets(
    status: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db_session),
):
    items, total = sets_svc.list_sets(db, status=status, limit=limit, offset=offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{set_id}")
def get_set(set_id: int, db: Session = Depends(get_db_session)):
    return review_svc.get_set_detail(db, set_id)


@router.post("/{set_id}/docs", status_code=201)
async def upload_doc(
    set_id: int,
    request: Request,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db_session),
):
    settings = request.app.state.settings
    max_bytes = settings.max_file_mb * 1024 * 1024
    chunks: list[bytes] = []
    total_read = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise AppError(
                "FILE_TOO_BIG",
                name=Path(file.filename or "upload").name,
                max_mb=settings.max_file_mb,
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    doc = sets_svc.upload_doc(
        db=db,
        set_id=set_id,
        doc_type=doc_type,
        orig_name=file.filename or "upload",
        content=content,
        settings=settings,
    )
    return {
        "id": doc.id,
        "set_id": doc.set_id,
        "doc_type": doc.doc_type,
        "orig_name": doc.orig_name,
        "mime_type": doc.mime_type,
        "page_count": doc.page_count,
    }


@router.get("/{set_id}/docs/{doc_id}/file")
def get_doc_file(set_id: int, doc_id: int, db: Session = Depends(get_db_session)):
    doc = SetRepo(db).get_doc(doc_id)
    if not doc or doc.set_id != set_id:
        raise AppError("DOC_NOT_FOUND", detail=f"set={set_id}, doc={doc_id}")
    path = Path(doc.file_path)
    if not path.is_file():
        raise AppError("FILE_NOT_FOUND", detail=f"Missing file: {path}")
    return FileResponse(
        path=path,
        media_type=doc.mime_type,
        filename=doc.orig_name,
        content_disposition_type="inline",
    )


@router.post("/{set_id}/runs", status_code=202)
def start_run(
    set_id: int,
    body: StartRunReq,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
):
    run = pipeline_svc.start_run(
        db=db,
        set_id=set_id,
        method=body.method,
        ocr_engine=body.ocr_engine,
        overwrite_manual=body.overwrite_manual,
        settings=request.app.state.settings,
    )
    background_tasks.add_task(
        _run_in_background,
        request.app.state.session_factory,
        run.id,
        request.app.state.settings.ocr_dpi,
        body.retry_failed_only,
        getattr(request.app.state, "job_semaphore", None),
    )
    return {
        "run_id": run.id,
        "set_id": set_id,
        "method": run.method,
        "ocr_engine": run.ocr_engine,
        "status": run.status,
    }


@router.patch("/{set_id}/fields/{field_id}")
def edit_field(
    set_id: int,
    field_id: int,
    body: EditFieldReq,
    db: Session = Depends(get_db_session),
):
    field = review_svc.edit_field(db, set_id, field_id, body.value)
    return {
        "id": field.id,
        "key": field.key,
        "val_model": field.val_model,
        "val_cur": field.val_cur,
        "source": field.source,
    }


@router.post("/{set_id}/fields/{field_id}/restore")
def restore_field(
    set_id: int,
    field_id: int,
    db: Session = Depends(get_db_session),
):
    field = review_svc.restore_field(db, set_id, field_id)
    return {
        "id": field.id,
        "key": field.key,
        "val_model": field.val_model,
        "val_cur": field.val_cur,
        "source": field.source,
    }


@router.patch("/{set_id}/items/{item_id}")
def update_item(
    set_id: int,
    item_id: int,
    body: EditItemReq,
    db: Session = Depends(get_db_session),
):
    item = review_svc.update_item(db, set_id, item_id, body.data)
    return {
        "id": item.id,
        "row_idx": item.row_idx,
        "data_model": item.data_model_json,
        "data_cur": item.data_cur_json,
        "source": item.source,
    }


@router.post("/{set_id}/decision")
def decide_set(
    set_id: int,
    body: DecisionReq,
    db: Session = Depends(get_db_session),
):
    return review_svc.decide_set(db, set_id, body.decision, body.note)


@router.post("/{set_id}/reopen")
def reopen_set(set_id: int, db: Session = Depends(get_db_session)):
    return review_svc.reopen_set(db, set_id)
