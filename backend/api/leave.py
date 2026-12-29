from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.database.schemas import (
    LeaveBalanceRead,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestRead,
    LeaveTypeRead,
)
from backend.services import leave_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/leave", tags=["Leave Management"])


@router.get("/types", response_model=list[LeaveTypeRead])
def list_leave_types(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[LeaveTypeRead]:
    """Return configured leave categories."""
    return leave_service.list_leave_types(db)


@router.get("/balances", response_model=list[LeaveBalanceRead])
def get_leave_balances(
    employee_id: int | None = None,
    year: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[LeaveBalanceRead]:
    """Return leave balances for the caller (or an authorized report)."""
    return leave_service.get_leave_balances(
        db, current_user, employee_id=employee_id, year=year
    )


@router.get("/requests", response_model=list[LeaveRequestRead])
def list_leave_requests(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[LeaveRequestRead]:
    """List leave requests authorized for the caller's role."""
    return leave_service.list_leave_requests(
        db, current_user, limit=limit, offset=offset
    )


@router.post(
    "/requests",
    response_model=LeaveRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_leave_request(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LeaveRequestRead:
    """Submit a new pending leave application for the authenticated employee."""
    return leave_service.submit_leave_request(db, current_user, payload)


@router.post("/requests/{request_id}/approve", response_model=LeaveRequestRead)
def approve_leave_request(
    request_id: int,
    payload: LeaveDecisionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LeaveRequestRead:
    """Approve a pending leave request (authorized manager or HR Admin only)."""
    return leave_service.decide_leave_request(
        db,
        current_user,
        request_id,
        approve=True,
        notes=payload.notes if payload else None,
    )


@router.post("/requests/{request_id}/reject", response_model=LeaveRequestRead)
def reject_leave_request(
    request_id: int,
    payload: LeaveDecisionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> LeaveRequestRead:
    """Reject a pending leave request (authorized manager or HR Admin only)."""
    return leave_service.decide_leave_request(
        db,
        current_user,
        request_id,
        approve=False,
        notes=payload.notes if payload else None,
    )
