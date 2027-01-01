from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Query

from backend.database.models import Employee, User, UserRole


def can_view_employee(current_user: User, target_employee: Employee) -> bool:
    """Return True if the authenticated user is authorized to view the employee."""
    if current_user.role == UserRole.HR_ADMIN.value:
        return True
    if current_user.employee_id is None:
        return False
    if target_employee.id == current_user.employee_id:
        return True
    if current_user.role == UserRole.MANAGER.value:
        return target_employee.manager_id == current_user.employee_id
    return False


def is_assigned_manager(current_user: User, manager_id: int | None) -> bool:
    """Return True if the user's employee profile is the given manager.

    An account without an employee profile never matches, even when the record
    has no manager assigned (None must not equal None).
    """
    return (
        current_user.employee_id is not None
        and manager_id == current_user.employee_id
    )


def can_manage_employees(current_user: User) -> bool:
    """Only HR administrators may create or modify employee records."""
    return current_user.role == UserRole.HR_ADMIN.value


def filter_authorized_employees(query: Query, current_user: User) -> Query:
    """Scope an Employee SQLAlchemy query according to the user's RBAC role."""
    if current_user.role == UserRole.HR_ADMIN.value:
        return query
    if current_user.employee_id is None:
        return query.filter(Employee.id == -1)
    if current_user.role == UserRole.MANAGER.value:
        return query.filter(
            or_(
                Employee.id == current_user.employee_id,
                Employee.manager_id == current_user.employee_id,
            )
        )
    return query.filter(Employee.id == current_user.employee_id)


def require_roles(*allowed_roles: UserRole) -> Callable:
    """FastAPI dependency enforcing that the current user holds an allowed role."""
    from backend.services.auth_service import get_current_active_user

    allowed_values = {role.value for role in allowed_roles}

    def _role_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation.",
            )
        return current_user

    return _role_checker
