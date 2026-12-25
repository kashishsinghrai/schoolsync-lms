"""Shared SQLAlchemy 2 DeclarativeBase for all ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared SQLAlchemy 2 declarative base for all future ORM models."""
