"""Validated binary attachment storage behind a swappable adapter boundary."""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.core.errors import AppError

_STORAGE_KEY_RE = re.compile(
    r"^schools/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
    r"/users/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
    r"/([0-9a-f]{32}\.(jpg|png|pdf))$"
)

_CANONICAL_MIME_BY_EXT = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}

_ALLOWED_EXTENSIONS_BY_MIME = {
    "image/jpeg": frozenset({".jpg", ".jpeg"}),
    "image/png": frozenset({".png"}),
    "application/pdf": frozenset({".pdf"}),
}

_MIME_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
}


@dataclass(frozen=True, slots=True)
class StoredAttachment:
    """Metadata returned after storing a validated attachment binary."""

    storage_key: str
    mime_type: str
    size_bytes: int
    sha256_hex: str
    original_filename: str


@dataclass(frozen=True, slots=True)
class ParsedStorageKey:
    """Validated components decoded from an opaque attachment storage key."""

    storage_key: str
    school_id: uuid.UUID
    uploader_id: uuid.UUID
    filename: str
    mime_type: str


def _sanitize_original_filename(raw_name: str | None, fallback_ext: str) -> str:
    """Strip directory paths and control characters while keeping a readable label."""
    if not raw_name:
        return f"attachment{fallback_ext}"
    base = Path(raw_name.replace("\\", "/")).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" .")
    if not cleaned:
        return f"attachment{fallback_ext}"
    return cleaned[:160]


def detect_magic_mime(content: bytes) -> tuple[str, str]:
    """Identify attachment type strictly from binary magic headers, never user input."""
    if content.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", ".jpg")
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", ".png")
    if content.startswith(b"%PDF-"):
        return ("application/pdf", ".pdf")
    raise AppError(
        415,
        "UNSUPPORTED_MEDIA_TYPE",
        "Only JPEG, PNG, and PDF files are supported.",
    )


def validate_attachment_bytes(
    *,
    content: bytes,
    declared_mime: str | None,
    original_filename: str | None,
    max_bytes: int,
) -> tuple[str, str, str]:
    """Enforce size bounds and reject spoofed MIME headers or mismatched extensions."""
    if not content:
        raise AppError(400, "ATTACHMENT_EMPTY", "Uploaded file is empty.")
    if len(content) > max_bytes:
        raise AppError(
            413,
            "ATTACHMENT_TOO_LARGE",
            f"Attachment exceeds the {max_bytes // (1024 * 1024)} MB size limit.",
        )

    canonical_mime, canonical_ext = detect_magic_mime(content)

    if declared_mime:
        normalized_declared = declared_mime.split(";", 1)[0].strip().lower()
        normalized_declared = _MIME_ALIASES.get(normalized_declared, normalized_declared)
        if (
            normalized_declared
            and normalized_declared != "application/octet-stream"
            and normalized_declared != canonical_mime
        ):
            raise AppError(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                "File contents do not match the declared file type.",
            )

    if original_filename:
        ext = Path(original_filename).suffix.lower()
        if ext and ext not in _ALLOWED_EXTENSIONS_BY_MIME[canonical_mime]:
            raise AppError(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                "File extension does not match the actual file format.",
            )

    return canonical_mime, canonical_ext, _sanitize_original_filename(
        original_filename,
        canonical_ext,
    )


def parse_storage_key(storage_key: str) -> ParsedStorageKey:
    """Validate canonical storage key syntax to block path traversal or arbitrary reads."""
    cleaned = storage_key.strip()
    if "\x00" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise AppError(400, "INVALID_STORAGE_KEY", "Invalid attachment reference.")
    match = _STORAGE_KEY_RE.fullmatch(cleaned)
    if match is None:
        raise AppError(400, "INVALID_STORAGE_KEY", "Invalid attachment reference.")
    school_str, uploader_str, filename, ext_no_dot = match.groups()
    try:
        school_id = uuid.UUID(school_str)
        uploader_id = uuid.UUID(uploader_str)
    except ValueError as exc:
        raise AppError(400, "INVALID_STORAGE_KEY", "Invalid attachment reference.") from exc
    mime_type = _CANONICAL_MIME_BY_EXT[f".{ext_no_dot}"]
    return ParsedStorageKey(
        storage_key=cleaned,
        school_id=school_id,
        uploader_id=uploader_id,
        filename=filename,
        mime_type=mime_type,
    )


class AttachmentStorageAdapter(ABC):
    """Abstract storage boundary so local Docker volumes swap cleanly for object storage."""

    max_bytes: int

    @abstractmethod
    def save_upload(
        self,
        *,
        school_id: uuid.UUID,
        uploader_id: uuid.UUID,
        declared_mime: str | None,
        original_filename: str | None,
        content: bytes,
    ) -> StoredAttachment:
        """Validate and persist a binary upload under an opaque tenant-scoped key."""

    @abstractmethod
    def read_bytes(self, storage_key: str) -> bytes:
        """Load attachment bytes by verified storage key."""

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """Return True if an object with this valid storage key exists."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Delete an attachment if present."""


class LocalVolumeAttachmentStorageAdapter(AttachmentStorageAdapter):
    """Local filesystem / Docker volume adapter with atomic writes and traversal confinement."""

    def __init__(self, *, base_dir: str | Path, max_bytes: int = 5_242_880) -> None:
        """Initialize the attachment root directory and enforce a positive size limit."""
        self.root_dir = Path(base_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def _resolve_target(self, parsed: ParsedStorageKey) -> Path:
        """Resolve canonical path and abort if anything escapes the configured volume root."""
        candidate = (
            self.root_dir
            / "schools"
            / str(parsed.school_id)
            / "users"
            / str(parsed.uploader_id)
            / parsed.filename
        ).resolve()
        if not candidate.is_relative_to(self.root_dir):
            raise AppError(400, "INVALID_STORAGE_KEY", "Invalid attachment reference.")
        return candidate

    def save_upload(
        self,
        *,
        school_id: uuid.UUID,
        uploader_id: uuid.UUID,
        declared_mime: str | None,
        original_filename: str | None,
        content: bytes,
    ) -> StoredAttachment:
        """Validate binary magic bytes and write atomically using an opaque UUID filename."""
        canonical_mime, canonical_ext, safe_name = validate_attachment_bytes(
            content=content,
            declared_mime=declared_mime,
            original_filename=original_filename,
            max_bytes=self.max_bytes,
        )
        object_name = f"{uuid.uuid4().hex}{canonical_ext}"
        storage_key = f"schools/{school_id}/users/{uploader_id}/{object_name}"
        parsed = parse_storage_key(storage_key)
        target = self._resolve_target(parsed)
        target.parent.mkdir(parents=True, exist_ok=True)

        tmp_path = target.with_name(f".tmp_{uuid.uuid4().hex}")
        try:
            tmp_path.write_bytes(content)
            os.replace(tmp_path, target)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

        digest = hashlib.sha256(content).hexdigest()
        return StoredAttachment(
            storage_key=storage_key,
            mime_type=canonical_mime,
            size_bytes=len(content),
            sha256_hex=digest,
            original_filename=safe_name,
        )

    def read_bytes(self, storage_key: str) -> bytes:
        """Read stored bytes or raise 404 when missing."""
        parsed = parse_storage_key(storage_key)
        target = self._resolve_target(parsed)
        if not target.is_file():
            raise AppError(404, "ATTACHMENT_NOT_FOUND", "Attachment not found.")
        return target.read_bytes()

    def exists(self, storage_key: str) -> bool:
        """Check whether the validated attachment exists in the local volume."""
        parsed = parse_storage_key(storage_key)
        target = self._resolve_target(parsed)
        return target.is_file()

    def delete(self, storage_key: str) -> None:
        """Remove an existing file safely if present."""
        parsed = parse_storage_key(storage_key)
        target = self._resolve_target(parsed)
        target.unlink(missing_ok=True)


def build_attachment_storage(app_settings: Settings) -> AttachmentStorageAdapter:
    """Instantiate the configured attachment storage backend."""
    if app_settings.attachment_storage_backend == "local_volume":
        return LocalVolumeAttachmentStorageAdapter(
            base_dir=app_settings.attachment_storage_dir,
            max_bytes=app_settings.attachment_max_bytes,
        )
    raise ValueError(
        f"Unsupported attachment storage backend: {app_settings.attachment_storage_backend}"
    )
