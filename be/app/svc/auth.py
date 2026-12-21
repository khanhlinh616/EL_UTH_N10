"""Authentication service: bcrypt password hashing and HS256 JWT tokens."""

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.models.db import User
from app.repo.users import UserRepo

_MIN_PASSWORD_LEN = 8
_MAX_PASSWORD_LEN = 64
_MAX_BCRYPT_BYTES = 72
_MIN_JWT_SECRET_LEN = 32
_ALLOWED_ROLES = {"user", "admin"}
_DUMMY_HASH_BYTES = bcrypt.hashpw(b"cargolens-dummy-timing-guard", bcrypt.gensalt())


def validate_password_length(password: str) -> None:
    if (
        len(password) < _MIN_PASSWORD_LEN
        or len(password) > _MAX_PASSWORD_LEN
        or len(password.encode("utf-8")) > _MAX_BCRYPT_BYTES
    ):
        raise AppError("PASSWORD_POLICY")


def hash_password(password: str) -> str:
    validate_password_length(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    pw_bytes = password.encode("utf-8")
    if not password_hash or len(pw_bytes) > _MAX_BCRYPT_BYTES:
        bcrypt.checkpw(b"cargolens-dummy-input", _DUMMY_HASH_BYTES)
        return False
    return bcrypt.checkpw(pw_bytes, password_hash.encode("utf-8"))


def _require_jwt_secret(secret: str) -> str:
    clean = (secret or "").strip()
    if len(clean) < _MIN_JWT_SECRET_LEN:
        raise AppError("JWT_SECRET_MISSING")
    return clean


def create_access_token(user: User, cfg: Settings) -> str:
    secret = _require_jwt_secret(cfg.jwt_secret)
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=max(1, cfg.jwt_expire_min)),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, cfg: Settings) -> dict[str, Any]:
    secret = _require_jwt_secret(cfg.jwt_secret)
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError as exc:
        raise AppError("AUTH_INVALID_TOKEN", detail=str(exc)) from exc


def authenticate_user(
    db: Session,
    username: str,
    password: str,
    cfg: Settings,
) -> tuple[User, str]:
    _require_jwt_secret(cfg.jwt_secret)
    clean_username = username.strip()
    user = UserRepo(db).get_by_username(clean_username) if clean_username else None
    ok = verify_password(password, user.password_hash if user else None)
    if not user or not ok:
        raise AppError("AUTH_INVALID_CREDENTIALS")
    return user, create_access_token(user, cfg)


def create_user_account(
    db: Session,
    username: str,
    password: str,
    role: str = "user",
) -> User:
    clean_username = username.strip()
    if not clean_username or len(clean_username) > 64:
        raise AppError("INVALID_USERNAME")
    clean_role = (role or "user").strip().lower()
    if clean_role not in _ALLOWED_ROLES:
        raise AppError("INVALID_ROLE")
    repo = UserRepo(db)
    if repo.get_by_username(clean_username):
        raise AppError("USER_EXISTS", username=clean_username)
    pw_hash = hash_password(password)
    user = repo.create(username=clean_username, password_hash=pw_hash, role=clean_role)
    db.commit()
    db.refresh(user)
    return user


def change_user_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AppError("AUTH_WRONG_CURRENT_PASSWORD")
    if new_password == current_password:
        raise AppError("PASSWORD_SAME_AS_OLD")
    user.password_hash = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user


def reset_user_password(
    db: Session,
    username: str,
    new_password: str,
) -> User:
    clean_username = username.strip()
    user = UserRepo(db).get_by_username(clean_username) if clean_username else None
    if not user:
        raise AppError("USER_NOT_FOUND", username=clean_username or "(trống)")
    user.password_hash = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user
