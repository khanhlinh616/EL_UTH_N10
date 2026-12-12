"""Repository for Run, FieldVal, ItemRow, and Issue entities."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.db import FieldVal, Issue, ItemRow, Run


class RunRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_run(
        self, set_id: int, method: str, ocr_engine: str, config: dict | None = None
    ) -> Run:
        run = Run(
            set_id=set_id,
            method=method,
            ocr_engine=ocr_engine,
            config_json=config or {},
            status="running",
        )
        self.db.add(run)
        self.db.flush()
        return run

    def get_latest_run(self, set_id: int) -> Run | None:
        stmt = (
            select(Run)
            .where(Run.set_id == set_id)
            .order_by(Run.created_at.desc(), Run.id.desc())
            .limit(1)
        )
        return self.db.scalar(stmt)

    def list_runs(self, set_id: int) -> list[Run]:
        stmt = (
            select(Run)
            .where(Run.set_id == set_id)
            .order_by(Run.created_at.desc(), Run.id.desc())
        )
        return list(self.db.scalars(stmt).all())

    def finish_run(
        self,
        run: Run,
        device: str,
        ocr_ms: float,
        ext_ms: float,
        val_ms: float,
        total_ms: float,
    ) -> Run:
        run.device = device
        run.ocr_ms = ocr_ms
        run.ext_ms = ext_ms
        run.val_ms = val_ms
        run.total_ms = total_ms
        run.status = "done"
        run.err_step = None
        run.err_msg = None
        self.db.flush()
        return run

    def fail_run(self, run: Run, err_step: str, err_msg: str) -> Run:
        run.status = "error"
        run.err_step = err_step
        run.err_msg = err_msg
        self.db.flush()
        return run

    def add_field(
        self,
        run_id: int,
        doc_id: int,
        key: str,
        val_model: str | None,
        raw_text: str | None = None,
        unit: str | None = None,
        conf: float | None = None,
        bbox: list[float] | None = None,
        page: int | None = None,
        is_norm_ok: bool = True,
    ) -> FieldVal:
        field = FieldVal(
            run_id=run_id,
            doc_id=doc_id,
            key=key,
            val_model=val_model,
            val_cur=val_model,
            raw_text=raw_text,
            unit=unit,
            conf=conf,
            bbox_json=bbox,
            page=page,
            source="model",
            is_norm_ok=is_norm_ok,
        )
        self.db.add(field)
        self.db.flush()
        return field

    def get_fields(self, run_id: int, doc_id: int | None = None) -> list[FieldVal]:
        stmt = select(FieldVal).where(FieldVal.run_id == run_id)
        if doc_id is not None:
            stmt = stmt.where(FieldVal.doc_id == doc_id)
        return list(self.db.scalars(stmt.order_by(FieldVal.id.asc())).all())

    def update_field_manual(self, field: FieldVal, new_val: str | None) -> FieldVal:
        """Update val_cur and mark source='manual' while keeping val_model immutable."""
        field.val_cur = new_val
        field.source = "manual"
        field.is_norm_ok = True
        self.db.flush()
        return field

    def restore_field(self, field: FieldVal) -> FieldVal:
        """Restore val_cur back to immutable val_model."""
        field.val_cur = field.val_model
        field.source = "model"
        self.db.flush()
        return field

    def add_item(
        self, run_id: int, doc_id: int, row_idx: int, data: dict
    ) -> ItemRow:
        item = ItemRow(
            run_id=run_id,
            doc_id=doc_id,
            row_idx=row_idx,
            data_model_json=dict(data),
            data_cur_json=dict(data),
            source="model",
        )
        self.db.add(item)
        self.db.flush()
        return item

    def get_items(self, run_id: int, doc_id: int | None = None) -> list[ItemRow]:
        stmt = select(ItemRow).where(ItemRow.run_id == run_id)
        if doc_id is not None:
            stmt = stmt.where(ItemRow.doc_id == doc_id)
        return list(self.db.scalars(stmt.order_by(ItemRow.row_idx.asc())).all())

    def replace_issues(self, set_id: int, run_id: int, issues_data: list[dict]) -> list[Issue]:
        """Resolve previous open issues for this set and insert current run's issues."""
        self.db.execute(
            delete(Issue).where(Issue.set_id == set_id, Issue.run_id == run_id)
        )
        # Mark older open issues from previous runs as resolved
        prev_open = self.db.scalars(
            select(Issue).where(Issue.set_id == set_id, Issue.status == "open")
        ).all()
        for prev in prev_open:
            prev.status = "resolved"

        created: list[Issue] = []
        for item in issues_data:
            issue = Issue(
                set_id=set_id,
                run_id=run_id,
                code=item["code"],
                severity=item["severity"],
                doc_id=item.get("doc_id"),
                doc2_id=item.get("doc2_id"),
                field_key=item.get("field_key"),
                row_idx=item.get("row_idx"),
                val_left=item.get("val_left"),
                val_right=item.get("val_right"),
                message=item["message"],
                status="open",
            )
            self.db.add(issue)
            created.append(issue)
        self.db.flush()
        return created

    def list_issues(self, set_id: int, run_id: int | None = None) -> list[Issue]:
        stmt = select(Issue).where(Issue.set_id == set_id)
        if run_id is not None:
            stmt = stmt.where(Issue.run_id == run_id)
        return list(self.db.scalars(stmt.order_by(Issue.id.asc())).all())
