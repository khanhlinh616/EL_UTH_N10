"""Tests for D1-D3 deployment protections, Alembic SQLite migration, and cleanup."""

import importlib.util
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.core.db import make_engine, make_session_factory
from app.ext.c import increment_llm_daily_count
from app.main import create_app
from app.models.db import Doc, DocSet
from app.svc.auth import create_access_token, create_user_account
from fastapi.testclient import TestClient
from PIL import Image


def _load_cleanup_module():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "cleanup.py"
    spec = importlib.util.spec_from_file_location("cleanup_script", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_alembic_upgrade_head_sqlite(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "mig.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("CK_DB_URL", db_url)

    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "be" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    assert db_file.is_file()
    engine = make_engine(db_url)
    try:
        with engine.connect() as conn:
            tables = {
                row[0]
                for row in conn.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        assert {"sets", "docs", "runs", "fields", "items", "issues", "evals", "users"} <= tables
    finally:
        engine.dispose()


def test_prod_protections_healthz_docs_upload_limit_rate_limit_and_llm_cap(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("CK_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("CK_LLM_KEY", "dummy-test-key")

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'prod.db').as_posix()}"

    cfg = Settings(
        db_url=db_url,
        data_dir=data_dir,
        max_file_mb=1,
        env="prod",
        domain="example.com",
        rate_limit_per_min=6,
        max_jobs=1,
        llm_daily_max=1,
        jwt_secret="test-jwt-secret-key-at-least-32-chars",
    )
    app = create_app(cfg)
    with app.state.session_factory() as db:
        user = create_user_account(db, "prod_tester", "password123")
    tok = create_access_token(user, cfg)
    try:
        with TestClient(app) as client:
            client.headers.update({"Authorization": f"Bearer {tok}"})
            hz = client.get("/healthz", headers={"Origin": "https://example.com"})
            assert hz.status_code == 200
            assert hz.json() == {"status": "ok"}
            assert hz.headers.get("access-control-allow-origin") == "https://example.com"

            hz_bad = client.get("/healthz", headers={"Origin": "http://localhost:5173"})
            assert "access-control-allow-origin" not in hz_bad.headers

            assert client.get("/docs").status_code == 404
            assert client.get("/redoc").status_code == 404
            assert client.get("/openapi.json").status_code == 404

            # Set created (1/6 rate limit)
            r_set = client.post("/api/sets", json={"name": "prod-test"})
            assert r_set.status_code == 201
            set_id = r_set.json()["id"]

            # Valid tiny PNG upload succeeds (2/6 rate limit)
            buf = BytesIO()
            Image.new("RGB", (64, 64), "white").save(buf, format="PNG")
            r_ok = client.post(
                f"/api/sets/{set_id}/docs",
                data={"doc_type": "invoice"},
                files={"file": ("ok.png", buf.getvalue(), "image/png")},
            )
            assert r_ok.status_code == 201

            # Oversized upload (>1MB) returns 413 FILE_TOO_BIG (3/6 rate limit)
            big_payload = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 128)
            r_big = client.post(
                f"/api/sets/{set_id}/docs",
                data={"doc_type": "packing_list"},
                files={"file": ("big.pdf", big_payload, "application/pdf")},
            )
            assert r_big.status_code == 413
            assert r_big.json()["code"] == "FILE_TOO_BIG"

            # Daily LLM cap reached locks Method C in capabilities & start_run
            increment_llm_daily_count(data_dir)
            r_cap = client.get("/api/capabilities")  # 4/6
            assert r_cap.status_code == 200
            c_cap = r_cap.json()["methods"]["C"]
            assert c_cap["available"] is False
            assert c_cap["code"] == "LLM_DAILY_LIMIT"

            r_run = client.post(
                f"/api/sets/{set_id}/runs", json={"method": "C"}
            )  # 5/6
            assert r_run.status_code == 429
            assert r_run.json()["code"] == "LLM_DAILY_LIMIT"

            # 6th request succeeds, 7th triggers RATE_LIMITED 429
            assert client.get("/api/sets").status_code == 200  # 6/6
            r_limited = client.get("/api/sets")  # 7/6 -> 429
            assert r_limited.status_code == 429
            body = r_limited.json()
            assert body["code"] == "RATE_LIMITED"
            assert body["message"] and body["fix"]
    finally:
        app.state.engine.dispose()


def test_cleanup_removes_expired_sets_and_files(tmp_path: Path) -> None:
    cleanup_mod = _load_cleanup_module()
    uploads = tmp_path / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{(tmp_path / 'cleanup.db').as_posix()}"

    app = create_app(Settings(db_url=db_url, data_dir=tmp_path))
    app.state.engine.dispose()

    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    old_file = uploads / "old.pdf"
    new_file = uploads / "new.pdf"
    old_file.write_bytes(b"old")
    new_file.write_bytes(b"new")

    engine = make_engine(db_url)
    sf = make_session_factory(engine)
    try:
        with sf() as db:
            old_set = DocSet(name="old", created_at=now - timedelta(days=40))
            new_set = DocSet(name="new", created_at=now - timedelta(days=2))
            db.add_all([old_set, new_set])
            db.flush()
            db.add_all(
                [
                    Doc(
                        set_id=old_set.id,
                        doc_type="invoice",
                        orig_name="old.pdf",
                        file_path=str(old_file),
                        mime_type="application/pdf",
                        file_hash="a" * 64,
                    ),
                    Doc(
                        set_id=new_set.id,
                        doc_type="invoice",
                        orig_name="new.pdf",
                        file_path=str(new_file),
                        mime_type="application/pdf",
                        file_hash="b" * 64,
                    ),
                ]
            )
            db.commit()
    finally:
        engine.dispose()

    dry_sets, dry_files = cleanup_mod.cleanup_old_sets(
        db_url=db_url, retention_days=30, dry_run=True, now=now
    )
    assert (dry_sets, dry_files) == (1, 1)
    assert old_file.is_file() and new_file.is_file()

    del_sets, del_files = cleanup_mod.cleanup_old_sets(
        db_url=db_url, retention_days=30, dry_run=False, now=now
    )
    assert (del_sets, del_files) == (1, 1)
    assert not old_file.exists()
    assert new_file.is_file()
