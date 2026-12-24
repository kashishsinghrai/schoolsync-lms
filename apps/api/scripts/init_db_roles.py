"""Idempotent PostgreSQL role and database bootstrap for local/dev environments.

Creates or updates the dedicated migration owner role (e.g. ``schoolsync_migrator``)
and non-owner runtime application role (e.g. ``schoolsync_app``), ensures both the
development and separate test databases exist on the existing PostgreSQL cluster/volume,
and configures least-privilege schema grants without deleting any existing volume data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import URL, make_url

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings  # noqa: E402


def _to_psycopg_dsn(url: URL) -> str:
    """Convert a SQLAlchemy PostgreSQL URL into a raw psycopg connection string."""
    raw = url.render_as_string(hide_password=False)
    if raw.startswith("postgresql+psycopg://"):
        return raw.replace("postgresql+psycopg://", "postgresql://", 1)
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql://", 1)
    return raw


def _require_url(raw_value: str | None, env_name: str) -> URL:
    """Parse a required URL and reject unconfigured placeholder passwords."""
    if not raw_value:
        raise SystemExit(f"Missing required environment variable: {env_name}")
    parsed = make_url(raw_value)
    if not parsed.username or not parsed.password or not parsed.database:
        raise SystemExit(
            f"{env_name} must include username, password, and database name."
        )
    if parsed.password.startswith("CHANGE_ME"):
        raise SystemExit(
            f"{env_name} still uses a placeholder password; set a real local password in .env."
        )
    return parsed


def _ensure_role(conn: psycopg.Connection, role_name: str, password: str) -> None:
    """Create or update a non-superuser login role with an explicit password."""
    exists = conn.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s",
        (role_name,),
    ).fetchone()
    if exists is None:
        conn.execute(
            sql.SQL(
                "CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOINHERIT PASSWORD {}"
            ).format(sql.Identifier(role_name), sql.Literal(password))
        )
    else:
        conn.execute(
            sql.SQL(
                "ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD {}"
            ).format(sql.Identifier(role_name), sql.Literal(password))
        )


def _ensure_database(conn: psycopg.Connection, db_name: str, owner_role: str) -> None:
    """Ensure target database exists and is owned by the migrator role."""
    exists = conn.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s",
        (db_name,),
    ).fetchone()
    if exists is None:
        conn.execute(
            sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(db_name),
                sql.Identifier(owner_role),
            )
        )
    else:
        conn.execute(
            sql.SQL("ALTER DATABASE {} OWNER TO {}").format(
                sql.Identifier(db_name),
                sql.Identifier(owner_role),
            )
        )


def _configure_database_privileges(
    bootstrap_url: URL,
    db_name: str,
    migrator_role: str,
    app_role: str,
) -> None:
    """Lock down public schema and assign ownership vs non-owner runtime privileges."""
    admin_root_dsn = _to_psycopg_dsn(bootstrap_url)
    with psycopg.connect(admin_root_dsn, autocommit=True, connect_timeout=5) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(db_name))
        )
        conn.execute(
            sql.SQL("GRANT CONNECT, TEMP ON DATABASE {} TO {}").format(
                sql.Identifier(db_name),
                sql.Identifier(app_role),
            )
        )
        conn.execute(
            sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {} TO {}").format(
                sql.Identifier(db_name),
                sql.Identifier(migrator_role),
            )
        )

    db_admin_dsn = _to_psycopg_dsn(bootstrap_url.set(database=db_name))
    with psycopg.connect(db_admin_dsn, autocommit=True, connect_timeout=5) as conn:
        conn.execute(sql.SQL("REVOKE ALL ON SCHEMA public FROM PUBLIC"))
        conn.execute(
            sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(migrator_role))
        )
        conn.execute(
            sql.SQL("GRANT ALL ON SCHEMA public TO {}").format(sql.Identifier(migrator_role))
        )
        conn.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(app_role))
        )

        # Transfer ownership of any pre-existing schema objects (e.g. from earlier setups).
        existing_tables = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tableowner <> %s",
            (migrator_role,),
        ).fetchall()
        for (table_name,) in existing_tables:
            conn.execute(
                sql.SQL("ALTER TABLE public.{} OWNER TO {}").format(
                    sql.Identifier(table_name),
                    sql.Identifier(migrator_role),
                )
            )

        existing_sequences = conn.execute(
            "SELECT sequencename FROM pg_sequences "
            "WHERE schemaname = 'public' AND sequenceowner <> %s",
            (migrator_role,),
        ).fetchall()
        for (seq_name,) in existing_sequences:
            conn.execute(
                sql.SQL("ALTER SEQUENCE public.{} OWNER TO {}").format(
                    sql.Identifier(seq_name),
                    sql.Identifier(migrator_role),
                )
            )

        conn.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                "REVOKE ALL ON TABLES FROM PUBLIC"
            ).format(sql.Identifier(migrator_role))
        )


def main() -> None:
    """Create migrator/app roles and configure dev and test databases idempotently."""
    settings = Settings(_env_file=API_DIR / ".env")
    bootstrap_url = _require_url(
        settings.schoolsync_bootstrap_database_url,
        "SCHOOLSYNC_BOOTSTRAP_DATABASE_URL",
    )
    migration_url = _require_url(settings.migration_database_url, "MIGRATION_DATABASE_URL")
    app_url = _require_url(settings.database_url, "DATABASE_URL")

    migrator_role = migration_url.username
    migrator_password = migration_url.password
    app_role = app_url.username
    app_password = app_url.password
    assert migrator_role and migrator_password and app_role and app_password

    if migrator_role == app_role:
        raise SystemExit(
            "MIGRATION_DATABASE_URL and DATABASE_URL must use distinct database roles."
        )
    if app_role != settings.app_db_user:
        raise SystemExit(
            f"DATABASE_URL username ({app_role!r}) must match "
            f"APP_DB_USER ({settings.app_db_user!r})."
        )
    if migration_url.database != app_url.database:
        raise SystemExit(
            "MIGRATION_DATABASE_URL and DATABASE_URL must target the same development database."
        )

    target_databases = [app_url.database]

    if settings.schoolsync_test_database_url or settings.schoolsync_test_migration_database_url:
        test_app_url = _require_url(
            settings.schoolsync_test_database_url, "SCHOOLSYNC_TEST_DATABASE_URL"
        )
        test_mig_url = _require_url(
            settings.schoolsync_test_migration_database_url,
            "SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL",
        )
        if test_app_url.username != app_role or test_app_url.password != app_password:
            raise SystemExit(
                "SCHOOLSYNC_TEST_DATABASE_URL credentials must match "
                "the runtime app role in DATABASE_URL."
            )
        if (
            test_mig_url.username != migrator_role
            or test_mig_url.password != migrator_password
        ):
            raise SystemExit(
                "SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL credentials "
                "must match MIGRATION_DATABASE_URL."
            )
        if test_app_url.database != test_mig_url.database:
            raise SystemExit(
                "SCHOOLSYNC_TEST_DATABASE_URL and SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL "
                "must target the same test DB."
            )
        if test_app_url.database == app_url.database:
            raise SystemExit(
                "Test database name must be separate from development database name."
            )
        target_databases.append(test_app_url.database)

    admin_dsn = _to_psycopg_dsn(bootstrap_url)
    with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=5) as conn:
        _ensure_role(conn, migrator_role, migrator_password)
        _ensure_role(conn, app_role, app_password)
        for db_name in target_databases:
            assert db_name
            _ensure_database(conn, db_name, migrator_role)

    for db_name in target_databases:
        assert db_name
        _configure_database_privileges(bootstrap_url, db_name, migrator_role, app_role)

    db_summary = ", ".join(target_databases)
    print(f"Configured roles ({migrator_role}, {app_role}) and databases ({db_summary}).")


if __name__ == "__main__":
    main()
