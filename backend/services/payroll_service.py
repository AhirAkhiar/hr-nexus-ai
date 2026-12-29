from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from backend.core.permissions import can_view_employee
from backend.database.models import Employee, Payroll, User, UserRole
from backend.database.schemas import EmployeeRead, PayrollCreate, PayrollRead
from backend.services.audit_service import record_audit_log
from backend.services.employee_service import serialize_employee


def calculate_net_salary(
    base_salary: float, allowances: float, deductions: float
) -> float:
    """Deterministically compute net salary in Python (never via LLM)."""
    if base_salary < 0 or allowances < 0 or deductions < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Salary components cannot be negative.",
        )
    net = round(base_salary + allowances - deductions, 2)
    if net < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deductions cannot exceed gross salary (base + allowances).",
        )
    return net


def serialize_payroll(row: Payroll) -> PayrollRead:
    """Convert Payroll ORM row into PayrollRead schema."""
    return PayrollRead(
        id=row.id,
        employee_id=row.employee_id,
        employee_name=row.employee.name,
        employee_code=row.employee.employee_code,
        month=row.month,
        base_salary=row.base_salary,
        allowances=row.allowances,
        deductions=row.deductions,
        net_salary=row.net_salary,
        notes=row.notes,
        created_at=row.created_at,
    )


def list_authorized_payroll(
    db: Session,
    current_user: User,
    *,
    month: str | None = None,
    employee_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[PayrollRead]:
    """Return payroll records scoped strictly by the caller's RBAC role."""
    if employee_id is not None:
        target_emp = db.query(Employee).filter(Employee.id == employee_id).first()
        if target_emp is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found.",
            )
        if not can_view_employee(current_user, target_emp):
            record_audit_log(
                db,
                user_id=current_user.id,
                action="unauthorized_payroll_access",
                entity_type="payroll",
                entity_id=employee_id,
                details="Blocked unauthorized payroll lookup",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this employee's payroll.",
            )

    query = db.query(Payroll).options(joinedload(Payroll.employee))
    if month:
        query = query.filter(Payroll.month == month)
    if employee_id is not None:
        query = query.filter(Payroll.employee_id == employee_id)
    elif current_user.role == UserRole.HR_ADMIN.value:
        pass
    elif current_user.role == UserRole.MANAGER.value:
        if current_user.employee_id is None:
            return []
        team_ids = [
            row[0]
            for row in db.query(Employee.id)
            .filter(
                or_(
                    Employee.id == current_user.employee_id,
                    Employee.manager_id == current_user.employee_id,
                )
            )
            .all()
        ]
        query = query.filter(Payroll.employee_id.in_(team_ids))
    else:
        if current_user.employee_id is None:
            return []
        query = query.filter(Payroll.employee_id == current_user.employee_id)

    rows = (
        query.order_by(Payroll.month.desc(), Payroll.employee_id.asc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )
    return [serialize_payroll(row) for row in rows]


def create_payroll_record(
    db: Session, current_user: User, payload: PayrollCreate
) -> PayrollRead:
    """Create a deterministic monthly payroll entry (HR Admin only)."""
    if current_user.role != UserRole.HR_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can create or modify payroll records.",
        )

    employee = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    existing = (
        db.query(Payroll)
        .filter(
            Payroll.employee_id == payload.employee_id,
            Payroll.month == payload.month,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Payroll record already exists for employee #{payload.employee_id} in {payload.month}.",
        )

    net_salary = calculate_net_salary(
        payload.base_salary, payload.allowances, payload.deductions
    )

    row = Payroll(
        employee_id=payload.employee_id,
        month=payload.month,
        base_salary=round(payload.base_salary, 2),
        allowances=round(payload.allowances, 2),
        deductions=round(payload.deductions, 2),
        net_salary=net_salary,
        notes=payload.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create_payroll",
        entity_type="payroll",
        entity_id=row.id,
        details=f"Employee {employee.employee_code}, month={row.month}, net={row.net_salary}",
    )

    loaded = (
        db.query(Payroll)
        .options(joinedload(Payroll.employee))
        .filter(Payroll.id == row.id)
        .first()
    )
    assert loaded is not None
    return serialize_payroll(loaded)


def find_missing_payroll_employees(
    db: Session, current_user: User, month: str
) -> list[EmployeeRead]:
    """Identify active employees missing a payroll record for the specified month."""
    if current_user.role != UserRole.HR_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can audit missing payroll records.",
        )

    paid_ids = {
        row[0]
        for row in db.query(Payroll.employee_id)
        .filter(Payroll.month == month)
        .all()
    }
    missing = (
        db.query(Employee)
        .options(joinedload(Employee.department))
        .filter(Employee.status == "active", ~Employee.id.in_(paid_ids))
        .order_by(Employee.employee_code.asc())
        .all()
        if paid_ids
        else db.query(Employee)
        .options(joinedload(Employee.department))
        .filter(Employee.status == "active")
        .order_by(Employee.employee_code.asc())
        .all()
    )
    return [serialize_employee(emp) for emp in missing]
