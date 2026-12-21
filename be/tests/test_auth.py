"""Tests for minimal account auth: create_user, JWT HS256, rate limit, and route guards."""

import importlib.util
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import bcrypt
import jwt
from app.core.config import Settings
from app.core.db import make_engine
from app.main import create_app
from app.models.db import User
from app.svc.auth import create_user_account
from fastapi.testclient import TestClient

_STRONG_SECRET = "0123456789abcdef0123456789abcdef"


def _load_create_user_module():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "create_user.py"
    spec = importlib.util.spec_from_file_location("create_user_script", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_app(tmp_path: Path, **overrides) -> tuple[object, Settings]:
    db_url = f"sqlite:///{(tmp_path / 'auth.db').as_posix()}"
    params = {
        "db_url": db_url,
        "data_dir": tmp_path,
        "jwt_secret": _STRONG_SECRET,
        "rate_limit_per_min": 100,
        "login_rate_limit_per_min": 10,
    }
    params.update(overrides)
    cfg = Settings(**params)
    return create_app(cfg), cfg


def test_create_user_script_checks_table_prompts_twice_policy_and_duplicates(
    tmp_path: Path, capsys
) -> None:
    mod = _load_create_user_module()

    # 1. Missing users table -> clear alembic instruction
    empty_db = f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"
    eng = make_engine(empty_db)
    eng.dispose()
    rc_missing = mod.create_user_interactive(
        username="alice", db_url=empty_db, prompt_fn=lambda _: "secret123"
    )
    assert rc_missing == 1
    assert "alembic upgrade head" in capsys.readouterr().err

    # 2. Initialized DB -> password mismatch, short/long password, success, duplicate
    app, cfg = _make_app(tmp_path)
    app.state.engine.dispose()

    answers_mismatch = iter(["password12", "different12"])
    assert (
        mod.create_user_interactive(
            username="alice", db_url=cfg.db_url, prompt_fn=lambda _: next(answers_mismatch)
        )
        == 1
    )
    assert "do not match" in capsys.readouterr().err

    answers_short = iter(["short7", "short7"])
    assert (
        mod.create_user_interactive(
            username="alice", db_url=cfg.db_url, prompt_fn=lambda _: next(answers_short)
        )
        == 1
    )
    capsys.readouterr()

    answers_long = iter(["x" * 65, "x" * 65])
    assert (
        mod.create_user_interactive(
            username="alice", db_url=cfg.db_url, prompt_fn=lambda _: next(answers_long)
        )
        == 1
    )
    capsys.readouterr()

    answers_ok = iter(["StrongPass9", "StrongPass9"])
    rc_ok = mod.create_user_interactive(
        username="alice", db_url=cfg.db_url, prompt_fn=lambda _: next(answers_ok)
    )
    assert rc_ok == 0
    assert "Created user 'alice'" in capsys.readouterr().out

    with app.state.session_factory() as db:
        row = db.query(User).filter(User.username == "alice").one()
        assert row.role == "user"
        assert row.password_hash != "StrongPass9"
        assert row.password_hash.startswith("$2")

    answers_dup = iter(["StrongPass9", "StrongPass9"])
    rc_dup = mod.create_user_interactive(
        username="alice", db_url=cfg.db_url, prompt_fn=lambda _: next(answers_dup)
    )
    assert rc_dup == 1
    assert "đã tồn tại" in capsys.readouterr().err

    # 3. CLI does not accept --password
    cli = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[2] / "scripts" / "create_user.py"),
            "--username",
            "bob",
            "--password",
            "StrongPass9",
        ],
        capture_output=True,
        text=True,
    )
    assert cli.returncode != 0


def test_login_errors_timing_guard_and_jwt_secret_validation(
    tmp_path: Path, monkeypatch
) -> None:
    # Weak/empty JWT secret refused (503 JWT_SECRET_MISSING)
    weak_dir = tmp_path / "weak"
    weak_dir.mkdir(exist_ok=True)
    weak_app, _ = _make_app(weak_dir, jwt_secret="too-short-secret")
    with weak_app.state.session_factory() as db:
        create_user_account(db, "alice", "StrongPass9")
    try:
        with TestClient(weak_app) as c_weak:
            r = c_weak.post(
                "/api/auth/login", json={"username": "alice", "password": "StrongPass9"}
            )
            assert r.status_code == 503
            assert r.json()["code"] == "JWT_SECRET_MISSING"
    finally:
        weak_app.state.engine.dispose()

    app, _ = _make_app(tmp_path)
    with app.state.session_factory() as db:
        create_user_account(db, "alice", "StrongPass9")

    checkpw_calls = 0
    real_checkpw = bcrypt.checkpw

    def _spy_checkpw(pw: bytes, hashed: bytes) -> bool:
        nonlocal checkpw_calls
        checkpw_calls += 1
        return real_checkpw(pw, hashed)

    monkeypatch.setattr("app.svc.auth.bcrypt.checkpw", _spy_checkpw)

    try:
        with TestClient(app) as client:
            r_unknown = client.post(
                "/api/auth/login", json={"username": "nobody", "password": "WrongPass1"}
            )
            assert checkpw_calls == 1
            r_wrong = client.post(
                "/api/auth/login", json={"username": "alice", "password": "WrongPass1"}
            )
            assert checkpw_calls == 2

            assert r_unknown.status_code == 401
            assert r_wrong.status_code == 401
            assert r_unknown.json() == r_wrong.json()
            assert r_unknown.json()["code"] == "AUTH_INVALID_CREDENTIALS"

            r_ok = client.post(
                "/api/auth/login", json={"username": "alice", "password": "StrongPass9"}
            )
            assert r_ok.status_code == 200
            body = r_ok.json()
            assert body["token_type"] == "bearer"
            assert body["user"]["username"] == "alice"
            assert body["user"]["role"] == "user"
            assert "password" not in str(body).lower()
    finally:
        app.state.engine.dispose()


def test_protected_routes_public_routes_expired_and_alg_none_tokens(tmp_path: Path) -> None:
    app, cfg = _make_app(tmp_path, env="prod", domain="example.com")
    with app.state.session_factory() as db:
        user = create_user_account(db, "alice", "StrongPass9")

    try:
        with TestClient(app) as client:
            # Public endpoints stay accessible without token
            assert client.get("/healthz").status_code == 200
            assert client.get("/api/health").status_code == 200
            assert client.get("/api/capabilities").status_code == 200

            # CORS allows Authorization header
            preflight = client.options(
                "/api/sets",
                headers={
                    "Origin": "https://example.com",
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "Authorization",
                },
            )
            assert preflight.status_code == 200
            allow_hdrs = preflight.headers.get("access-control-allow-headers", "").lower()
            assert "authorization" in allow_hdrs

            # Protected endpoints reject missing token with 401
            for method, path in (
                ("GET", "/api/auth/me"),
                ("GET", "/api/rules"),
                ("GET", "/api/metrics"),
                ("GET", "/api/sets"),
                ("POST", "/api/sets"),
                ("GET", "/api/sets/1"),
                ("GET", "/api/sets/1/docs/1/file"),
            ):
                r = client.request(method, path)
                assert r.status_code == 401, (method, path, r.status_code)
                assert r.json()["code"] == "AUTH_REQUIRED"

            # Expired token -> 401 AUTH_INVALID_TOKEN
            expired = jwt.encode(
                {
                    "sub": str(user.id),
                    "exp": datetime.now(UTC) - timedelta(minutes=5),
                },
                cfg.jwt_secret,
                algorithm="HS256",
            )
            r_exp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
            assert r_exp.status_code == 401
            assert r_exp.json()["code"] == "AUTH_INVALID_TOKEN"

            # Tampered / non-HS256 token rejected
            alg_none = jwt.encode({"sub": str(user.id)}, None, algorithm="none")
            r_none = client.get("/api/sets", headers={"Authorization": f"Bearer {alg_none}"})
            assert r_none.status_code == 401
            assert r_none.json()["code"] == "AUTH_INVALID_TOKEN"

            # Valid login token -> 200 on protected routes
            tok = client.post(
                "/api/auth/login", json={"username": "alice", "password": "StrongPass9"}
            ).json()["access_token"]
            hdr = {"Authorization": f"Bearer {tok}"}
            assert client.get("/api/auth/me", headers=hdr).json()["username"] == "alice"
            assert client.get("/api/rules", headers=hdr).status_code == 200
            assert client.get("/api/metrics", headers=hdr).status_code == 200
            assert client.get("/api/sets", headers=hdr).status_code == 200
    finally:
        app.state.engine.dispose()


def test_login_rate_limit_enforced(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path, login_rate_limit_per_min=3, rate_limit_per_min=60)
    try:
        with TestClient(app) as client:
            for _ in range(3):
                r = client.post(
                    "/api/auth/login", json={"username": "nobody", "password": "WrongPass1"}
                )
                assert r.status_code == 401
            r_blocked = client.post(
                "/api/auth/login", json={"username": "nobody", "password": "WrongPass1"}
            )
            assert r_blocked.status_code == 429
            assert r_blocked.json()["code"] == "RATE_LIMITED"
    finally:
        app.state.engine.dispose()


def test_admin_only_user_management_endpoints(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    with app.state.session_factory() as db:
        create_user_account(db, "admin1", "AdminPass9", role="admin")
        create_user_account(db, "member1", "MemberPass9", role="user")

    try:
        with TestClient(app) as client:
            # 1. Unauthenticated -> 401
            assert client.get("/api/auth/users").status_code == 401
            assert (
                client.post(
                    "/api/auth/users", json={"username": "x", "password": "ValidPass9"}
                ).status_code
                == 401
            )

            # 2. Regular user -> 403 ADMIN_REQUIRED
            user_tok = client.post(
                "/api/auth/login", json={"username": "member1", "password": "MemberPass9"}
            ).json()["access_token"]
            user_hdr = {"Authorization": f"Bearer {user_tok}"}
            r_user_list = client.get("/api/auth/users", headers=user_hdr)
            assert r_user_list.status_code == 403
            assert r_user_list.json()["code"] == "ADMIN_REQUIRED"
            r_user_create = client.post(
                "/api/auth/users",
                headers=user_hdr,
                json={"username": "newop", "password": "ValidPass9"},
            )
            assert r_user_create.status_code == 403
            assert r_user_create.json()["code"] == "ADMIN_REQUIRED"

            # 3. Admin creates user, enforces validation & duplicate checks, new user logs in
            admin_tok = client.post(
                "/api/auth/login", json={"username": "admin1", "password": "AdminPass9"}
            ).json()["access_token"]
            admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

            r_bad_pw = client.post(
                "/api/auth/users",
                headers=admin_hdr,
                json={"username": "op1", "password": "short"},
            )
            assert r_bad_pw.status_code == 400
            assert r_bad_pw.json()["code"] == "PASSWORD_POLICY"

            r_bad_role = client.post(
                "/api/auth/users",
                headers=admin_hdr,
                json={"username": "op1", "password": "ValidPass9", "role": "superadmin"},
            )
            assert r_bad_role.status_code == 400
            assert r_bad_role.json()["code"] == "INVALID_ROLE"

            r_created = client.post(
                "/api/auth/users",
                headers=admin_hdr,
                json={"username": "op1", "password": "ValidPass9", "role": "user"},
            )
            assert r_created.status_code == 201
            created = r_created.json()
            assert created["username"] == "op1"
            assert created["role"] == "user"
            assert "password" not in str(created).lower()

            r_dup = client.post(
                "/api/auth/users",
                headers=admin_hdr,
                json={"username": "op1", "password": "ValidPass9"},
            )
            assert r_dup.status_code == 409
            assert r_dup.json()["code"] == "USER_EXISTS"

            r_list = client.get("/api/auth/users", headers=admin_hdr)
            assert r_list.status_code == 200
            usernames = [u["username"] for u in r_list.json()["items"]]
            assert usernames == ["admin1", "member1", "op1"]
            assert "password_hash" not in str(r_list.json())

            r_new_login = client.post(
                "/api/auth/login", json={"username": "op1", "password": "ValidPass9"}
            )
            assert r_new_login.status_code == 200
    finally:
        app.state.engine.dispose()


def test_change_password_api_and_cli_reset_password(tmp_path: Path, capsys) -> None:
    app, cfg = _make_app(tmp_path)
    with app.state.session_factory() as db:
        create_user_account(db, "alice", "OldStrong9")

    try:
        with TestClient(app) as client:
            # Unauthenticated change-password -> 401
            assert (
                client.post(
                    "/api/auth/change-password",
                    json={"current_password": "OldStrong9", "new_password": "NewStrong9!"},
                ).status_code
                == 401
            )

            tok = client.post(
                "/api/auth/login", json={"username": "alice", "password": "OldStrong9"}
            ).json()["access_token"]
            hdr = {"Authorization": f"Bearer {tok}"}

            # Wrong current password -> 400 AUTH_WRONG_CURRENT_PASSWORD
            r_wrong = client.post(
                "/api/auth/change-password",
                headers=hdr,
                json={"current_password": "WrongOld9", "new_password": "NewStrong9!"},
            )
            assert r_wrong.status_code == 400
            assert r_wrong.json()["code"] == "AUTH_WRONG_CURRENT_PASSWORD"

            # Same password -> 400 PASSWORD_SAME_AS_OLD
            r_same = client.post(
                "/api/auth/change-password",
                headers=hdr,
                json={"current_password": "OldStrong9", "new_password": "OldStrong9"},
            )
            assert r_same.status_code == 400
            assert r_same.json()["code"] == "PASSWORD_SAME_AS_OLD"

            # Weak new password -> 400 PASSWORD_POLICY
            r_weak = client.post(
                "/api/auth/change-password",
                headers=hdr,
                json={"current_password": "OldStrong9", "new_password": "short"},
            )
            assert r_weak.status_code == 400
            assert r_weak.json()["code"] == "PASSWORD_POLICY"

            # Valid password change -> 200; old fails login, new succeeds
            r_ok = client.post(
                "/api/auth/change-password",
                headers=hdr,
                json={"current_password": "OldStrong9", "new_password": "NewStrong9!"},
            )
            assert r_ok.status_code == 200
            assert (
                client.post(
                    "/api/auth/login", json={"username": "alice", "password": "OldStrong9"}
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/auth/login", json={"username": "alice", "password": "NewStrong9!"}
                ).status_code
                == 200
            )
    finally:
        app.state.engine.dispose()

    # CLI --reset-password
    mod = _load_create_user_module()
    assert (
        mod.create_user_interactive(
            username="nobody",
            db_url=cfg.db_url,
            prompt_fn=lambda _: "ResetPass9!",
            reset_password=True,
        )
        == 1
    )
    assert "does not exist" in capsys.readouterr().err

    answers = iter(["ResetPass9!", "ResetPass9!"])
    assert (
        mod.create_user_interactive(
            username="alice",
            db_url=cfg.db_url,
            prompt_fn=lambda _: next(answers),
            reset_password=True,
        )
        == 0
    )
    assert "Updated password for 'alice'" in capsys.readouterr().out
