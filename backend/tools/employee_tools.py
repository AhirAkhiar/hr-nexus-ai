from sqlalchemy.orm import Session

from backend.database.models import User
from backend.database.schemas import EmployeeRead
from backend.services import employee_service


def get_my_profile(db: Session, current_user: User) -> EmployeeRead | None:
    """Return the authenticated user's own employee profile."""
    if current_user.employee_id is None:
        return None
    return employee_service.get_authorized_employee(
        db, current_user, current_user.employee_id
    )


def list_authorized_directory(db: Session, current_user: User) -> list[EmployeeRead]:
    """Return employee profiles visible to the authenticated user's role."""
    return employee_service.list_authorized_employees(db, current_user)
