from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.permissions import require_roles
from backend.database.connection import get_db
from backend.database.models import User, UserRole
from backend.database.schemas import (
    DepartmentCreate,
    DepartmentRead,
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
)
from backend.services import employee_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api", tags=["Employees & Departments"])


@router.get("/departments", response_model=list[DepartmentRead])
def list_departments(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[DepartmentRead]:
    """List all organizational departments."""
    return employee_service.list_departments(db)


@router.post(
    "/departments",
    response_model=DepartmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> DepartmentRead:
    """Create a new department (HR Admin only)."""
    return employee_service.create_department(db, current_user, payload)


@router.get("/employees", response_model=list[EmployeeRead])
def list_employees(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[EmployeeRead]:
    """List employee records authorized for the authenticated user's role."""
    return employee_service.list_authorized_employees(
        db, current_user, limit=limit, offset=offset
    )


@router.get("/employees/me", response_model=EmployeeRead)
def read_my_employee_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> EmployeeRead:
    """Return the employee profile linked to the authenticated user."""
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No employee profile is linked to this user account.",
        )
    return employee_service.get_authorized_employee(
        db, current_user, current_user.employee_id
    )


@router.get("/employees/{employee_id}", response_model=EmployeeRead)
def read_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> EmployeeRead:
    """Return a single employee profile if permitted by RBAC."""
    return employee_service.get_authorized_employee(db, current_user, employee_id)


@router.post(
    "/employees",
    response_model=EmployeeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> EmployeeRead:
    """Create an employee record (HR Admin only)."""
    return employee_service.create_employee(db, current_user, payload)


@router.patch("/employees/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> EmployeeRead:
    """Update an employee record (HR Admin only)."""
    return employee_service.update_employee(db, current_user, employee_id, payload)
