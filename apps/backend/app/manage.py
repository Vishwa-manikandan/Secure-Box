"""Operator commands. Run on the server: python -m app.manage reset-password EMAIL"""

from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Sequence

from sqlalchemy import select

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import User
from app.db.session import Database
from app.services.accounts import AccountService, normalize_email


def reset_password(settings: Settings, email: str, password: str) -> None:
    """Set a new password and sign the person out everywhere."""
    database = Database(settings.database_url)
    try:
        with database.session() as session:
            user = session.scalar(select(User).where(User.email == normalize_email(email)))
            if user is None:
                raise LookupError("No account uses this email.")
            AccountService(session, settings).set_password(user, password)
    finally:
        database.engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = parser.add_subparsers(dest="command", required=True)
    reset = commands.add_parser("reset-password", help="set a new password for an account")
    reset.add_argument("email")
    args = parser.parse_args(argv)

    # Asked for, not taken as an argument, so it stays out of the shell history.
    password = getpass.getpass("New password: ")
    if password != getpass.getpass("Repeat it: "):
        print("The passwords do not match.", file=sys.stderr)
        return 1
    try:
        reset_password(Settings(), args.email, password)
    except (LookupError, ValueError, AppError) as error:
        print(error, file=sys.stderr)
        return 1
    print("Password changed. The person must sign in again on every device.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
