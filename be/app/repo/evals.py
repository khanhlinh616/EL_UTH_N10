"""Repository for EvalRecord entities."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db import EvalRecord


class EvalRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, **kwargs) -> EvalRecord:
        rec = EvalRecord(**kwargs)
        self.db.add(rec)
        self.db.flush()
        return rec

    def list_all(self, split: str | None = None) -> list[EvalRecord]:
        stmt = select(EvalRecord)
        if split:
            stmt = stmt.where(EvalRecord.split == split)
        stmt = stmt.order_by(EvalRecord.created_at.desc(), EvalRecord.id.desc())
        return list(self.db.scalars(stmt).all())
