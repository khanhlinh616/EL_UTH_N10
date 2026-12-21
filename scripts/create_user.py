"""Create a user account interactively without exposing the password on the CLI."""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "be"))

from app.core.config import get_settings
from app.core.db import make_engine, make_session_factory
from app.core.errors import AppError
from app.repo.users import UserRepo
from app.svc.auth import create_user_account, reset_user_password, validate_password_length
from sqlalchemy import inspect


def create_user_interactive(
    username: str,
    role: str = "user",
    db_url: str | None = None,
    prompt_fn=getpass.getpass,
    reset_password: bool = False,
) -> int:
    clean_username = username.strip()
    if not clean_username:
        print("Error: --username cannot be empty.", file=sys.stderr)
        return 1

    cfg = get_settings()
    engine = make_engine(db_url or cfg.db_url)
    try:
        if not inspect(engine).has_table("users"):
            print(
                "Error: table 'users' does not exist. Run 'alembic upgrade head' first.",
                file=sys.stderr,
            )
            return 1

        sf = make_session_factory(engine)
        if reset_password:
            with sf() as db:
                if not UserRepo(db).get_by_username(clean_username):
                    print(f"Error: user '{clean_username}' does not exist.", file=sys.stderr)
                    return 1

        prompt_label = (
            "New password (8-64 chars): " if reset_password else "Password (8-64 chars): "
        )
        pw1 = prompt_fn(prompt_label)
        pw2 = prompt_fn("Confirm password: ")
        if pw1 != pw2:
            print("Error: passwords do not match.", file=sys.stderr)
            return 1

        try:
            validate_password_length(pw1)
        except AppError as exc:
            print(f"Error: {exc.message}", file=sys.stderr)
            return 1

        with sf() as db:
            try:
                if reset_password:
                    user = reset_user_password(db, clean_username, pw1)
                else:
                    user = create_user_account(db, clean_username, pw1, role=role)
            except AppError as exc:
                print(f"Error: {exc.message}", file=sys.stderr)
                return 1
        verb = "Updated password for" if reset_password else "Created user"
        print(f"{verb} '{user.username}' (id={user.id}, role={user.role}).")
        return 0
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or update a CargoLens user account.")
    parser.add_argument("--username", required=True, help="Unique username")
    parser.add_argument("--role", default="user", help="User role (default: user)")
    parser.add_argument("--db-url", default=None, help="Override CK_DB_URL")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Update password for an existing user instead of creating a new one",
    )
    args = parser.parse_args()
    return create_user_interactive(
        username=args.username,
        role=args.role,
        db_url=args.db_url,
        reset_password=args.reset_password,
    )


if __name__ == "__main__":
    raise SystemExit(main())
