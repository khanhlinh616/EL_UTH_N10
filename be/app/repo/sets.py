"""Repository for DocSet and Doc entities."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.db import Doc, DocSet, Issue


class SetRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, name: str | None = None) -> DocSet:
        doc_set = DocSet(name=name, status="new")
        self.db.add(doc_set)
        self.db.flush()
        return doc_set

    def get(self, set_id: int) -> DocSet | None:
        stmt = (
            select(DocSet)
            .where(DocSet.id == set_id)
            .options(selectinload(DocSet.docs), selectinload(DocSet.runs))
        )
        return self.db.scalar(stmt)

    def list_sets(
        self, status: str | None = None, limit: int = 20, offset: int = 0
    ) -> tuple[list[DocSet], int]:
        base = select(DocSet)
        count_stmt = select(func.count(DocSet.id))
        if status:
            base = base.where(DocSet.status == status)
            count_stmt = count_stmt.where(DocSet.status == status)
        total = self.db.scalar(count_stmt) or 0
        stmt = (
            base.order_by(DocSet.created_at.desc(), DocSet.id.desc())
            .limit(limit)
            .offset(offset)
            .options(selectinload(DocSet.docs))
        )
        return list(self.db.scalars(stmt).all()), total

    def count_open_issues(self, set_ids: list[int]) -> dict[int, int]:
        if not set_ids:
            return {}
        stmt = (
            select(Issue.set_id, func.count(Issue.id))
            .where(Issue.set_id.in_(set_ids), Issue.status == "open")
            .group_by(Issue.set_id)
        )
        return dict(self.db.execute(stmt).all())

    def set_status(
        self,
        doc_set: DocSet,
        status: str,
        note: str | None = None,
        err_step: str | None = None,
        err_msg: str | None = None,
    ) -> DocSet:
        doc_set.status = status
        if note is not None:
            doc_set.note = note
        doc_set.err_step = err_step
        doc_set.err_msg = err_msg
        if status == "confirmed":
            doc_set.confirmed_at = datetime.now(UTC)
        elif status == "review":
            doc_set.confirmed_at = None
        self.db.flush()
        return doc_set

    def add_doc(
        self,
        set_id: int,
        doc_type: str,
        orig_name: str,
        file_path: str,
        mime_type: str,
        file_hash: str,
        page_count: int = 1,
        page_sizes: list[dict] | None = None,
    ) -> Doc:
        doc = Doc(
            set_id=set_id,
            doc_type=doc_type,
            orig_name=orig_name,
            file_path=file_path,
            mime_type=mime_type,
            file_hash=file_hash,
            page_count=page_count,
            page_sizes_json=page_sizes,
            status="new",
        )
        self.db.add(doc)
        self.db.flush()
        return doc

    def get_doc(self, doc_id: int) -> Doc | None:
        return self.db.get(Doc, doc_id)

    def find_cached_ocr(self, file_hash: str, ocr_engine: str) -> Doc | None:
        stmt = (
            select(Doc)
            .where(
                Doc.file_hash == file_hash,
                Doc.ocr_engine == ocr_engine,
                Doc.ocr_json.is_not(None),
            )
            .limit(1)
        )
        return self.db.scalar(stmt)

    def save_ocr(
        self, doc: Doc, ocr_engine: str, ocr_json: dict, ocr_ms: float
    ) -> Doc:
        doc.ocr_engine = ocr_engine
        doc.ocr_json = ocr_json
        doc.ocr_ms = ocr_ms
        doc.status = "ocr_done"
        doc.err_msg = None
        self.db.flush()
        return doc
