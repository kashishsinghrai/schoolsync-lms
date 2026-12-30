"""Authenticated attachment upload and IDOR-guarded content download endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status

from app.api.deps import (
    AppSettings,
    AttachmentStorageDep,
    DBSession,
    require_school_roles,
)
from app.core.errors import AppError
from app.core.network import extract_client_ip
from app.models.enums import ConsentType, UserRole
from app.models.user import User
from app.schemas.homework_doubts import AttachmentUploadResponse
from app.services.audit import record_audit_log
from app.services.consent import assert_student_consent
from app.services.homework_doubts import download_attachment_for_actor

router = APIRouter(prefix="/attachments", tags=["Attachments"])

AttachmentActor = Annotated[
    User,
    Depends(
        require_school_roles(
            UserRole.SCHOOL_ADMIN,
            UserRole.TEACHER,
            UserRole.PARENT,
            UserRole.STUDENT,
        )
    ),
]


async def _read_bounded_upload(upload: UploadFile, *, max_bytes: int) -> bytes:
    """Read uploaded bytes in chunks so oversized streams abort cleanly."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 65_536
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise AppError(
                413,
                "ATTACHMENT_TOO_LARGE",
                f"Attachment exceeds the {max_bytes // (1024 * 1024)} MB size limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=AttachmentUploadResponse,
)
async def upload_attachment_endpoint(
    file: Annotated[UploadFile, File(...)],
    request: Request,
    db: DBSession,
    app_settings: AppSettings,
    storage: AttachmentStorageDep,
    actor: AttachmentActor,
) -> AttachmentUploadResponse:
    """Validate file signature bytes and store an opaque tenant-scoped attachment."""
    if actor.school_id is None:
        raise AppError(403, "FORBIDDEN", "School-scoped permissions required.")
    if actor.role == UserRole.STUDENT:
        assert_student_consent(
            db,
            school_id=actor.school_id,
            student_id=actor.id,
            consent_type=ConsentType.DATA_PROCESSING,
        )

    raw_bytes = await _read_bounded_upload(file, max_bytes=storage.max_bytes)
    stored = storage.save_upload(
        school_id=actor.school_id,
        uploader_id=actor.id,
        declared_mime=file.content_type,
        original_filename=file.filename,
        content=raw_bytes,
    )
    record_audit_log(
        db,
        action="ATTACHMENT_UPLOADED",
        entity_type="attachment",
        entity_id=None,
        school_id=actor.school_id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request, app_settings.trusted_proxies),
        user_agent=request.headers.get("user-agent"),
        after_state={
            "storage_key": stored.storage_key,
            "mime_type": stored.mime_type,
            "size_bytes": stored.size_bytes,
        },
    )
    db.commit()

    return AttachmentUploadResponse(
        storage_key=stored.storage_key,
        mime_type=stored.mime_type,
        size_bytes=stored.size_bytes,
        sha256_hex=stored.sha256_hex,
        original_filename=stored.original_filename,
        download_path=f"/api/v1/attachments/content/{stored.storage_key}",
    )


@router.get(
    "/content/{storage_key:path}",
    status_code=status.HTTP_200_OK,
)
def download_attachment_endpoint(
    storage_key: str,
    db: DBSession,
    storage: AttachmentStorageDep,
    actor: AttachmentActor,
) -> Response:
    """Download an attachment after checking tenant isolation and participant ownership."""
    content, mime_type, safe_filename = download_attachment_for_actor(
        db,
        storage=storage,
        actor=actor,
        storage_key=storage_key,
    )
    # Serve strictly as attachment with nosniff to prevent inline browser script execution.
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="{safe_filename}"',
        },
    )
