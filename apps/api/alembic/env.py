"""Alembic environment configured to run schema migrations as the table-owner role.

Connects via MIGRATION_DATABASE_URL (or SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL when
`-x db=test` is passed) so the non-owner runtime role never owns tables or triggers.
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app import models  # noqa: F401
from app.core.config import settings
from app.db.base import Base

config = context.config
x_args = context.get_x_argument(as_dictionary=True)
target_db = x_args.get("db", "dev")
if target_db == "test":
    migration_url = settings.schoolsync_test_migration_database_url
    env_hint = "SCHOOLSYNC_TEST_MIGRATION_DATABASE_URL"
else:
    migration_url = settings.migration_database_url
    env_hint = "MIGRATION_DATABASE_URL"

if not migration_url:
    raise RuntimeError(
        f"{env_hint} must be set to run Alembic migrations as the table owner."
    )
config.set_main_option("sqlalchemy.url", migration_url.replace("%", "%%"))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in offline mode using only the configured URL."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode against the configured PostgreSQL engine."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
