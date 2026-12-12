"""Service layer for document sets and file uploads (FR-01, FR-02)."""

import hashlib
import io
import uuid
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.schema import DocType, SetStatus
from app.models.db import Doc, DocSet
from app.repo.sets import SetRepo

_EXT_MAP = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}


def _detect_and_validate_file(
    content: bytes, settings: Settings
) -> tuple[str, int, list[dict]]:
    max_bytes = settings.max_file_mb * 1024 * 1024
    if len(content) == 0:
        raise AppError(400, "EMPTY_FILE", "Uploaded file is empty")
    if len(content) > max_bytes:
        raise AppError(
            413,
            "FILE_TOO_LARGE",
            f"File exceeds maximum allowed size of {settings.max_file_mb} MB",
        )

    if content.startswith(b"%PDF-"):
        try:
            reader = PdfReader(io.BytesIO(content))
            num_pages = len(reader.pages)
        except Exception as exc:
            raise AppError(400, "CORRUPT_FILE", f"Invalid or corrupt PDF: {exc}") from exc
        if num_pages < 1:
            raise AppError(400, "CORRUPT_FILE", "PDF has no pages")
        if num_pages > settings.max_pages:
            raise AppError(
                400,
                "TOO_MANY_PAGES",
                f"PDF exceeds maximum allowed pages ({settings.max_pages})",
            )
        sizes = []
        for p in reader.pages:
            box = p.mediabox
            sizes.append({"w": float(box.width), "h": float(box.height)})
        return "application/pdf", num_pages, sizes

    if content.startswith(b"\x89PNG\r\n\x1a\n") or content.startswith(b"\xff\xd8\xff"):
        mime = "image/png" if content.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
            with Image.open(io.BytesIO(content)) as img:
                w, h = img.size
        except Exception as exc:
            raise AppError(400, "CORRUPT_FILE", f"Invalid or corrupt image: {exc}") from exc
        return mime, 1, [{"w": float(w), "h": float(h)}]

    raise AppError(
        400,
        "INVALID_FILE_TYPE",
        "Only PDF, PNG, and JPG files are supported (verified by file content)",
    )


def create_set(db: Session, name: str | None = None) -> DocSet:
    repo = SetRepo(db)
    doc_set = repo.create(name=name.strip() if name else None)
    db.commit()
    db.refresh(doc_set)
    return doc_set


def upload_doc(
    db: Session,
    set_id: int,
    doc_type: str,
    orig_name: str,
    content: bytes,
    settings: Settings | None = None,
) -> Doc:
    cfg = settings or get_settings()
    try:
        dtype = DocType(doc_type)
    except ValueError as exc:
        raise AppError(400, "INVALID_DOC_TYPE", f"Unsupported doc_type: {doc_type}") from exc

    repo = SetRepo(db)
    doc_set = repo.get(set_id)
    if not doc_set:
        raise AppError(404, "SET_NOT_FOUND", f"Document set {set_id} not found")

    if doc_set.status not in (SetStatus.NEW.value, SetStatus.ERROR.value):
        raise AppError(
            409,
            "INVALID_STATE",
            f"Cannot upload documents when set status is '{doc_set.status}'",
        )

    if any(d.doc_type == dtype.value for d in doc_set.docs):
        raise AppError(
            409,
            "DUPLICATE_DOC_TYPE",
            f"Set already has a document of type '{dtype.value}'",
        )

    mime, page_count, page_sizes = _detect_and_validate_file(content, cfg)
    file_hash = hashlib.sha256(content).hexdigest()

    uploads_dir = Path(cfg.data_dir) / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex}{_EXT_MAP[mime]}"
    dest_path = uploads_dir / safe_filename
    dest_path.write_bytes(content)

    display_name = Path(orig_name or safe_filename).name
    doc = repo.add_doc(
        set_id=set_id,
        doc_type=dtype.value,
        orig_name=display_name,
        file_path=str(dest_path),
        mime_type=mime,
        file_hash=file_hash,
        page_count=page_count,
        page_sizes=page_sizes,
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_sets(
    db: Session, status: str | None = None, limit: int = 20, offset: int = 0
) -> tuple[list[dict], int]:
    repo = SetRepo(db)
    sets, total = repo.list_sets(status=status, limit=limit, offset=offset)
    issue_counts = repo.count_open_issues([s.id for s in sets])
    items = [
        {
            "id": s.id,
            "name": s.name,
            "status": s.status,
            "doc_count": len(s.docs),
            "open_issues": issue_counts.get(s.id, 0),
            "err_step": s.err_step,
            "err_msg": s.err_msg,
            "created_at": s.created_at,
        }
        for s in sets
    ]
    return items, total
