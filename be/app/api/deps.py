"""FastAPI dependencies for DB sessions and authenticated users."""

from collections.abc import Generator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.db import User
from app.repo.users import UserRepo
from app.svc.auth import decode_access_token

_bearer = HTTPBearer(auto_error=False)


def get_db_session(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db_session),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials.strip():
        raise AppError("AUTH_REQUIRED")
    payload = decode_access_token(creds.credentials.strip(), request.app.state.settings)
    sub = payload.get("sub")
    try:
        user_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise AppError("AUTH_INVALID_TOKEN") from exc
    user = UserRepo(db).get_by_id(user_id)
    if not user:
        raise AppError("AUTH_INVALID_TOKEN")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise AppError("ADMIN_REQUIRED")
    return current_user
