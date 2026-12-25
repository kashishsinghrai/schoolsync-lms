"""System health-check router."""

from fastapi import APIRouter, status

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK, tags=["System"])
def health_check() -> dict[str, bool]:
    """Return service liveness matching the initial API contract."""
    return {"ok": True}
