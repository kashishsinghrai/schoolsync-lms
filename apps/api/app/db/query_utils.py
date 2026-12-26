"""Shared SQLAlchemy query helpers for safe text-pattern filtering."""

from __future__ import annotations


def escape_like_pattern(raw_query: str | None) -> str | None:
    """Escape SQL LIKE wildcards so search punctuation matches literally."""
    if raw_query is None:
        return None
    stripped = raw_query.strip()
    if not stripped:
        return None
    escaped = stripped.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
