from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.database.schemas import AttendanceCheckInRequest, AttendanceRead
from backend.services import attendance_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/attendance", tags=["Attendance"])


@router.get("", response_model=list[AttendanceRead])
def list_attendance(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[AttendanceRead]:
    """List authorized attendance logs for the authenticated user."""
    return attendance_service.list_authorized_attendance(
        db, current_user, limit=limit, offset=offset
    )


@router.post(
    "/check-in",
    response_model=AttendanceRead,
    status_code=status.HTTP_201_CREATED,
)
def check_in(
    payload: AttendanceCheckInRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> AttendanceRead:
    """Record today's check-in for the authenticated employee."""
    work_status = payload.status if payload else "present"
    return attendance_service.check_in_today(
        db, current_user, work_status=work_status
    )


@router.post("/check-out", response_model=AttendanceRead)
def check_out(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> AttendanceRead:
    """Record today's check-out for the authenticated employee."""
    return attendance_service.check_out_today(db, current_user)
