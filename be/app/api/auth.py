"""Authentication and admin-only user management routes (no public signup)."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db_session, require_admin
from app.models.db import User
from app.repo.users import UserRepo
from app.svc.auth import authenticate_user, change_user_password, create_user_account

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginReq(BaseModel):
    username: str
    password: str


class CreateUserReq(BaseModel):
    username: str
    password: str
    role: str = "user"


class ChangePasswordReq(BaseModel):
    current_password: str
    new_password: str


def _user_dict(user: User, include_created_at: bool = False) -> dict:
    data = {
        "id": user.id,
        "username": user.username,
        "role": user.role,
    }
    if include_created_at:
        data["created_at"] = user.created_at
    return data


@router.post("/login")
def login(
    body: LoginReq,
    request: Request,
    db: Session = Depends(get_db_session),
) -> dict:
    user, token = authenticate_user(
        db=db,
        username=body.username,
        password=body.password,
        cfg=request.app.state.settings,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _user_dict(user),
    }


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    return _user_dict(current_user)


@router.post("/change-password")
def change_password(
    body: ChangePasswordReq,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> dict:
    change_user_password(
        db=db,
        user=current_user,
        current_password=body.current_password,
        new_password=body.new_password,
    )
    return {"status": "ok", "message": "Đã đổi mật khẩu thành công."}


@router.get("/users")
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db_session),
) -> dict:
    users = UserRepo(db).list_all()
    return {"items": [_user_dict(u, include_created_at=True) for u in users]}


@router.post("/users", status_code=201)
def create_user(
    body: CreateUserReq,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db_session),
) -> dict:
    user = create_user_account(
        db=db,
        username=body.username,
        password=body.password,
        role=body.role,
    )
    return _user_dict(user, include_created_at=True)
