"""Create a dashboard account.

Accounts are never created by the public API, so this CLI is the way to add a person:

    pixi run -e dashboard dashboard-create-user someone@inteli.edu.br --role admin
    pixi run -e dashboard dashboard-create-user viewer@inteli.edu.br --name "Jane Doe"

The password is prompted (hidden) by default and must be at least ``MIN_PASSWORD_LENGTH``
characters. ``--password`` is accepted for scripting but is discouraged, because the value stays in
the shell history; prefer the prompt. A duplicate email is refused.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import models  # noqa: F401 - register the tables before Base.metadata.create_all
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.models import User
from app.seed import MIN_PASSWORD_LENGTH, create_user


def _prompt_password() -> str:
    while True:
        password = getpass.getpass("Password: ")
        if len(password) >= MIN_PASSWORD_LENGTH:
            return password
        print(
            f"error: password must be at least {MIN_PASSWORD_LENGTH} characters",
            file=sys.stderr,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a dashboard account.")
    parser.add_argument("email")
    parser.add_argument("--name", default="")
    parser.add_argument("--role", choices=User.ROLES, default=User.ROLE_VIEWER)
    parser.add_argument(
        "--password",
        default=None,
        help=f"discouraged: visible in your shell history; omit to be prompted (hidden, "
        f"at least {MIN_PASSWORD_LENGTH} characters)",
    )
    args = parser.parse_args()

    if args.password is not None:
        print(
            "warning: --password stays in your shell history; omit it to be prompted securely.",
            file=sys.stderr,
        )
        password = args.password
    else:
        password = _prompt_password()

    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())
    session = get_session_factory()()
    try:
        user = create_user(session, args.email, password, name=args.name, role=args.role)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        session.close()
    print(f"created {user.email} ({user.role})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
