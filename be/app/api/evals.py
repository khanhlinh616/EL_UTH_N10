"""API routes for evaluation comparison records (FR-24)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.repo.evals import EvalRepo

router = APIRouter(prefix="/api/evals", tags=["evals"])


@router.get("")
def list_evals(
    split: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
):
    rows = EvalRepo(db).list_all(split=split)
    return {
        "items": [
            {
                "id": r.id,
                "method": r.method,
                "ocr_engine": r.ocr_engine,
                "split": r.split,
                "f1": r.f1,
                "precision": r.precision,
                "recall": r.recall,
                "err_det_rate": r.err_det_rate,
                "false_alarm_rate": r.false_alarm_rate,
                "avg_ms": r.avg_ms,
                "med_ms": r.med_ms,
                "min_ms": r.min_ms,
                "max_ms": r.max_ms,
                "status": r.status,
                "note": r.note,
                "config": r.config_json,
                "hw": r.hw_json,
                "details": r.details_json,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }
