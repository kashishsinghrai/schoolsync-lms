"""Management CLI entrypoint (bootstrap-super-admin)."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from collections.abc import Sequence

from app.db.session import SessionLocal
from app.services.bootstrap import SuperAdminBootstrapError, bootstrap_super_admin


def _resolve_email(cli_email: str | None) -> str:
    """Resolve email from CLI option, env var, or interactive prompt."""
    candidate = cli_email or os.environ.get("BOOTSTRAP_SUPER_ADMIN_EMAIL") or ""
    if not candidate.strip():
        candidate = input("Super Admin email: ")
    return candidate.strip()


def _resolve_full_name(cli_name: str | None) -> str:
    """Resolve full name from CLI option, env var, or interactive prompt."""
    candidate = cli_name or os.environ.get("BOOTSTRAP_SUPER_ADMIN_NAME") or ""
    if not candidate.strip():
        candidate = input("Super Admin full name: ")
    return candidate.strip()


def _resolve_password() -> str:
    """Read password from env var or masked interactive getpass prompt with confirmation."""
    env_pw = os.environ.get("BOOTSTRAP_SUPER_ADMIN_PASSWORD")
    if env_pw is not None and env_pw != "":
        return env_pw

    password = getpass.getpass("Password (min 12 chars): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SuperAdminBootstrapError("Passwords do not match.")
    return password


def main(argv: Sequence[str] | None = None) -> int:
    """Run CLI management commands."""
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    bootstrap_parser = subparsers.add_parser(
        "bootstrap-super-admin",
        help="Create the initial platform SUPER_ADMIN account.",
    )
    bootstrap_parser.add_argument("--email", default=None, help="Super Admin email address.")
    bootstrap_parser.add_argument("--full-name", default=None, help="Super Admin display name.")

    args = parser.parse_args(argv)
    if args.command == "bootstrap-super-admin":
        try:
            email = _resolve_email(args.email)
            full_name = _resolve_full_name(args.full_name)
            password = _resolve_password()
            with SessionLocal() as db:
                user = bootstrap_super_admin(
                    db,
                    email=email,
                    full_name=full_name,
                    password=password,
                )
        except (SuperAdminBootstrapError, ValueError) as exc:
            print(f"Bootstrap failed: {exc}", file=sys.stderr)
            return 1

        print(f"Created SUPER_ADMIN account id={user.id} email={user.email}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
