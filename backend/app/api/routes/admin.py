from fastapi import APIRouter

from app.api.deps import AdminUserDep
from app.schemas.auth import AdminStatusResponse

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/status", response_model=AdminStatusResponse)
def admin_status(current_admin: AdminUserDep) -> AdminStatusResponse:
    """Protected endpoint accessible only to users with the admin role."""
    return AdminStatusResponse(admin_email=current_admin.email)
