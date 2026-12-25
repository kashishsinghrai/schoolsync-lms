"""SQLAlchemy engine and scoped database session factory."""

from collections.abc import Generator

from fastapi import Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db(request: Request) -> Generator[Session]:
    """Yield a scoped SQLAlchemy session from app state and close it after request."""
    session_factory = getattr(request.app.state, "session_factory", SessionLocal)
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def verify_db_connection() -> None:
    """Execute a lightweight query to verify PostgreSQL connectivity."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def close_db_connection() -> None:
    """Dispose the SQLAlchemy engine connection pool during graceful shutdown."""
    engine.dispose()
