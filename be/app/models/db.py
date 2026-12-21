"""SQLAlchemy 2.0 ORM models matching docs/erd.md."""

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class DocSet(Base):
    __tablename__ = "sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new", index=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    err_step: Mapped[str | None] = mapped_column(String(64), nullable=True)
    err_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    docs: Mapped[list["Doc"]] = relationship(
        back_populates="doc_set", cascade="all, delete-orphan"
    )
    runs: Mapped[list["Run"]] = relationship(
        back_populates="doc_set", cascade="all, delete-orphan"
    )
    issues: Mapped[list["Issue"]] = relationship(
        back_populates="doc_set", cascade="all, delete-orphan"
    )


class Doc(Base):
    __tablename__ = "docs"
    __table_args__ = (UniqueConstraint("set_id", "doc_type", name="uq_docs_set_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False)
    orig_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    page_sizes_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    ocr_engine: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ocr_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ocr_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    err_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    doc_set: Mapped["DocSet"] = relationship(back_populates="docs")
    fields: Mapped[list["FieldVal"]] = relationship(
        back_populates="doc", cascade="all, delete-orphan"
    )
    items: Mapped[list["ItemRow"]] = relationship(
        back_populates="doc", cascade="all, delete-orphan"
    )


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    ocr_engine: Mapped[str] = mapped_column(String(32), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    device: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ocr_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    ext_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    val_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    err_step: Mapped[str | None] = mapped_column(String(64), nullable=True)
    err_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    doc_set: Mapped["DocSet"] = relationship(back_populates="runs")
    fields: Mapped[list["FieldVal"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    items: Mapped[list["ItemRow"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    issues: Mapped[list["Issue"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class FieldVal(Base):
    __tablename__ = "fields"
    __table_args__ = (Index("ix_fields_run_doc", "run_id", "doc_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    doc_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("docs.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    val_model: Mapped[str | None] = mapped_column(Text, nullable=True)
    val_cur: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    conf: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="model")
    is_norm_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    run: Mapped["Run"] = relationship(back_populates="fields")
    doc: Mapped["Doc"] = relationship(back_populates="fields")


class ItemRow(Base):
    __tablename__ = "items"
    __table_args__ = (Index("ix_items_run_doc", "run_id", "doc_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    doc_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("docs.id", ondelete="CASCADE"), nullable=False
    )
    row_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    data_model_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    data_cur_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="model")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    run: Mapped["Run"] = relationship(back_populates="items")
    doc: Mapped["Doc"] = relationship(back_populates="items")


class Issue(Base):
    __tablename__ = "issues"
    __table_args__ = (Index("ix_issues_set_status", "set_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sets.id", ondelete="CASCADE"), nullable=False
    )
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    doc_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("docs.id", ondelete="SET NULL"), nullable=True
    )
    doc2_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("docs.id", ondelete="SET NULL"), nullable=True
    )
    field_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    row_idx: Mapped[int | None] = mapped_column(Integer, nullable=True)
    val_left: Mapped[str | None] = mapped_column(Text, nullable=True)
    val_right: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    doc_set: Mapped["DocSet"] = relationship(back_populates="issues")
    run: Mapped["Run"] = relationship(back_populates="issues")


class EvalRecord(Base):
    __tablename__ = "evals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    ocr_engine: Mapped[str] = mapped_column(String(32), nullable=False)
    split: Mapped[str] = mapped_column(String(32), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    hw_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    f1: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    err_det_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    false_alarm_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    med_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="done")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
