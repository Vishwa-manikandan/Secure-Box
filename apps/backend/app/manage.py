"""Operator commands. Run them on the server:

python -m app.manage reset-password EMAIL
python -m app.manage test-email EMAIL
python -m app.manage sync-sheet
"""

from __future__ import annotations

import argparse
import getpass
import smtplib
import sys
from collections.abc import Sequence

from sqlalchemy import select

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import User
from app.db.session import Database
from app.services.accounts import AccountService, normalize_email
from app.services.mailer import open_mailer
from app.services.user_sheet import SheetError, open_sheet, user_rows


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


def sync_sheet(settings: Settings) -> int:
    """Write the list of accounts to the Google Sheet now, and return its length."""
    sheet = open_sheet(settings)
    if sheet is None:
        raise LookupError(
            "No Google Sheet is set. Add SECUREBOX_GOOGLE_SHEET_ID and "
            "SECUREBOX_GOOGLE_SERVICE_ACCOUNT."
        )
    database = Database(settings.database_url)
    try:
        rows = user_rows(database)
        sheet.replace(rows)
        return len(rows)
    finally:
        sheet.close()
        database.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = parser.add_subparsers(dest="command", required=True)
    reset = commands.add_parser("reset-password", help="set a new password for an account")
    reset.add_argument("email")
    commands.add_parser("sync-sheet", help="write the list of accounts to the Google Sheet now")
    check = commands.add_parser("test-email", help="send a test email now")
    check.add_argument("email")
    args = parser.parse_args(argv)

    if args.command == "test-email":
        mailer = open_mailer(Settings())
        if mailer is None:
            print("No mail server is set. Add SECUREBOX_SMTP_HOST.", file=sys.stderr)
            return 1
        try:
            mailer.deliver(args.email, "Securebox test", "Email from Securebox works.\n")
        except (OSError, smtplib.SMTPException) as error:
            print(f"The mail server refused: {error}", file=sys.stderr)
            return 1
        print("Sent.")
        return 0

    if args.command == "sync-sheet":
        try:
            total = sync_sheet(Settings())
        except (LookupError, ValueError, SheetError) as error:
            print(error, file=sys.stderr)
            return 1
        print(f"Accounts written to the sheet: {total}")
        return 0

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
