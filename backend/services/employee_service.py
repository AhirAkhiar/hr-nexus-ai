from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from backend.core.permissions import (
    can_manage_employees,
    can_view_employee,
    filter_authorized_employees,
)
from backend.database.models import Department, Employee, User
from backend.database.schemas import (
    DepartmentCreate,
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
)
from backend.services.audit_service import record_audit_log
from backend.services.auth_service import is_offboarded_status


def serialize_employee(employee: Employee) -> EmployeeRead:
    """Convert an Employee ORM instance into an EmployeeRead schema."""
    return EmployeeRead(
        id=employee.id,
        employee_code=employee.employee_code,
        name=employee.name,
        email=employee.email,
        phone=employee.phone,
        department_id=employee.department_id,
        manager_id=employee.manager_id,
        designation=employee.designation,
        joining_date=employee.joining_date,
        status=employee.status,
        department_name=employee.department.name if employee.department else None,
    )


def list_departments(db: Session) -> list[Department]:
    """Return all departments ordered by name."""
    return db.query(Department).order_by(Department.name.asc()).all()


def create_department(
    db: Session, current_user: User, payload: DepartmentCreate
) -> Department:
    """Create a department (HR Admin only)."""
    if not can_manage_employees(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can create departments.",
        )
    existing = db.query(Department).filter(Department.name == payload.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists.",
        )
    department = Department(name=payload.name, description=payload.description)
    db.add(department)
    db.commit()
    db.refresh(department)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create_department",
        entity_type="department",
        entity_id=department.id,
        details=f"Created department '{department.name}'",
    )
    return department


def list_authorized_employees(
    db: Session,
    current_user: User,
    *,
    limit: int = 100,
    offset: int = 0,
) -> list[EmployeeRead]:
    """Return employees visible to the authenticated user based on RBAC."""
    query = db.query(Employee).options(joinedload(Employee.department))
    scoped_query = filter_authorized_employees(query, current_user)
    employees = (
        scoped_query.order_by(Employee.id.asc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )
    return [serialize_employee(emp) for emp in employees]


def get_authorized_employee(
    db: Session, current_user: User, employee_id: int
) -> EmployeeRead:
    """Fetch a single employee if the caller is authorized to view them."""
    employee = (
        db.query(Employee)
        .options(joinedload(Employee.department))
        .filter(Employee.id == employee_id)
        .first()
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    if not can_view_employee(current_user, employee):
        record_audit_log(
            db,
            user_id=current_user.id,
            action="unauthorized_employee_access",
            entity_type="employee",
            entity_id=employee_id,
            details="Access denied by RBAC check",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this employee record.",
        )
    return serialize_employee(employee)


def _validate_employee_references(
    db: Session, department_id: int | None, manager_id: int | None
) -> None:
    """Ensure referenced department and manager exist if supplied."""
    if department_id is not None:
        dept = db.query(Department).filter(Department.id == department_id).first()
        if dept is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced department does not exist.",
            )
    if manager_id is not None:
        mgr = db.query(Employee).filter(Employee.id == manager_id).first()
        if mgr is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced manager does not exist.",
            )


def create_employee(
    db: Session, current_user: User, payload: EmployeeCreate
) -> EmployeeRead:
    """Create an employee record (HR Admin only)."""
    if not can_manage_employees(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can create employees.",
        )

    if (
        db.query(Employee)
        .filter(Employee.employee_code == payload.employee_code)
        .first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        )
    if db.query(Employee).filter(Employee.email == payload.email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee email already exists.",
        )

    _validate_employee_references(db, payload.department_id, payload.manager_id)

    employee = Employee(**payload.model_dump())
    db.add(employee)
    db.commit()
    db.refresh(employee)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create_employee",
        entity_type="employee",
        entity_id=employee.id,
        details=f"Created employee {employee.employee_code}",
    )
    return serialize_employee(employee)


def update_employee(
    db: Session,
    current_user: User,
    employee_id: int,
    payload: EmployeeUpdate,
) -> EmployeeRead:
    """Update an employee record (HR Admin only)."""
    if not can_manage_employees(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can update employee records.",
        )

    employee = (
        db.query(Employee)
        .options(joinedload(Employee.department))
        .filter(Employee.id == employee_id)
        .first()
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"] != employee.email:
        duplicate = (
            db.query(Employee).filter(Employee.email == updates["email"]).first()
        )
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee email already exists.",
            )

    if updates.get("manager_id") == employee_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An employee cannot be their own manager.",
        )

    if employee_id == current_user.employee_id and is_offboarded_status(
        updates.get("status")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot offboard your own employee record.",
        )

    _validate_employee_references(
        db, updates.get("department_id"), updates.get("manager_id")
    )

    for field, value in updates.items():
        setattr(employee, field, value)

    db.commit()
    db.refresh(employee)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update_employee",
        entity_type="employee",
        entity_id=employee.id,
        details=f"Updated fields: {', '.join(sorted(updates.keys()))}",
    )
    return serialize_employee(employee)
