"""D3: Delete uploaded files and DB records older than CK_RETENTION_DAYS."""

import argparse
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.config import get_settings
from app.core.db import make_engine, make_session_factory
from app.models.db import DocSet
from sqlalchemy import select
from sqlalchemy.orm import selectinload


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def cleanup_old_sets(
    db_url: str | None = None,
    retention_days: int | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
) -> tuple[int, int]:
    """Delete DocSet rows (and cascaded children + files) older than retention_days."""
    cfg = get_settings()
    if retention_days is not None:
        days = retention_days
    else:
        days = int(os.getenv("CK_RETENTION_DAYS", "30"))
    if days < 0:
        raise ValueError("CK_RETENTION_DAYS must be >= 0")

    ref_now = _as_utc(now or datetime.now(UTC))
    cutoff = ref_now - timedelta(days=days)

    engine = make_engine(db_url or cfg.db_url)
    session_factory = make_session_factory(engine)
    file_paths: list[Path] = []
    deleted_sets = 0

    try:
        with session_factory() as db:
            rows = (
                db.scalars(select(DocSet).options(selectinload(DocSet.docs)))
                .unique()
                .all()
            )
            expired = [row for row in rows if _as_utc(row.created_at) < cutoff]
            for row in expired:
                for doc in row.docs:
                    file_paths.append(Path(doc.file_path))
                if not dry_run:
                    db.delete(row)
                deleted_sets += 1
            if not dry_run and deleted_sets > 0:
                db.commit()
    finally:
        engine.dispose()

    deleted_files = 0
    for path in file_paths:
        if dry_run:
            if path.is_file():
                deleted_files += 1
            continue
        try:
            path.unlink()
            deleted_files += 1
        except FileNotFoundError:
            continue

    return deleted_sets, deleted_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean up expired CargoLens sets and uploads.")
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Retention days (default CK_RETENTION_DAYS or 30)",
    )
    parser.add_argument("--db-url", default=None, help="Override CK_DB_URL")
    parser.add_argument("--dry-run", action="store_true", help="Report counts without deleting")
    args = parser.parse_args()

    sets_count, files_count = cleanup_old_sets(
        db_url=args.db_url,
        retention_days=args.days,
        dry_run=args.dry_run,
    )
    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}deleted_sets={sets_count} deleted_files={files_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
