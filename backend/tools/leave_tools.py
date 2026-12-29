from datetime import date

from sqlalchemy.orm import Session

from backend.database.models import User
from backend.database.schemas import (
    LeaveBalanceRead,
    LeaveRequestCreate,
    LeaveRequestRead,
    LeaveTypeRead,
)
from backend.services import leave_service


def get_leave_types(db: Session) -> list[LeaveTypeRead]:
    """Retrieve configured leave types."""
    return [
        LeaveTypeRead.model_validate(lt)
        for lt in leave_service.list_leave_types(db)
    ]


def get_leave_balance(
    db: Session, current_user: User, year: int | None = None
) -> list[LeaveBalanceRead]:
    """Retrieve the authenticated employee's leave balances."""
    return leave_service.get_leave_balances(db, current_user, year=year)


def check_leave_dates(start_date: date, end_date: date) -> int:
    """Validate requested leave dates and return working-day count."""
    return leave_service.calculate_working_days(start_date, end_date)


def create_leave_request(
    db: Session,
    current_user: User,
    *,
    leave_type_id: int,
    start_date: date,
    end_date: date,
    reason: str | None = None,
) -> LeaveRequestRead:
    """Create a pending leave application for the authenticated employee."""
    payload = LeaveRequestCreate(
        leave_type_id=leave_type_id,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
    )
    return leave_service.submit_leave_request(db, current_user, payload)


def get_leave_status(db: Session, current_user: User) -> list[LeaveRequestRead]:
    """Retrieve leave requests visible to the authenticated user."""
    return leave_service.list_leave_requests(db, current_user)
