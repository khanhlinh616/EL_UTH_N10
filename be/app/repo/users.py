"""Repository for User accounts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db import User


class UserRepo:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        return self.db.scalar(stmt)

    def list_all(self) -> list[User]:
        stmt = select(User).order_by(User.id.asc())
        return list(self.db.scalars(stmt).all())

    def create(self, username: str, password_hash: str, role: str = "user") -> User:
        user = User(username=username, password_hash=password_hash, role=role)
        self.db.add(user)
        self.db.flush()
        return user
