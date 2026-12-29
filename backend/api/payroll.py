from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.core.permissions import require_roles
from backend.database.connection import get_db
from backend.database.models import User, UserRole
from backend.database.schemas import EmployeeRead, PayrollCreate, PayrollRead
from backend.services import payroll_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/payroll", tags=["Payroll Assistant"])


@router.get("", response_model=list[PayrollRead])
def list_payroll(
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    employee_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[PayrollRead]:
    """List authorized payroll records for the authenticated user."""
    return payroll_service.list_authorized_payroll(
        db,
        current_user,
        month=month,
        employee_id=employee_id,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=PayrollRead, status_code=status.HTTP_201_CREATED)
def create_payroll(
    payload: PayrollCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> PayrollRead:
    """Create a deterministic monthly payroll record (HR Admin only)."""
    return payroll_service.create_payroll_record(db, current_user, payload)


@router.get("/missing", response_model=list[EmployeeRead])
def list_missing_payroll(
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> list[EmployeeRead]:
    """Identify active employees missing payroll for a month (HR Admin only)."""
    return payroll_service.find_missing_payroll_employees(db, current_user, month)
