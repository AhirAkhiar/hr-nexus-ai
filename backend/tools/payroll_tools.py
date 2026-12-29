from sqlalchemy.orm import Session

from backend.database.models import User
from backend.database.schemas import EmployeeRead, PayrollRead
from backend.services import payroll_service


def get_authorized_payroll(
    db: Session, current_user: User, month: str | None = None
) -> list[PayrollRead]:
    """Retrieve payroll records authorized for the authenticated user."""
    return payroll_service.list_authorized_payroll(db, current_user, month=month)


def get_missing_payroll(
    db: Session, current_user: User, month: str
) -> list[EmployeeRead]:
    """Identify active employees missing payroll for a month (HR Admin only)."""
    return payroll_service.find_missing_payroll_employees(db, current_user, month)
