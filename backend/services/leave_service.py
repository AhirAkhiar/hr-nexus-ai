from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from backend.core.permissions import can_view_employee, is_assigned_manager
from backend.database.models import (
    Approval,
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    User,
    UserRole,
)
from backend.database.schemas import (
    LeaveBalanceRead,
    LeaveRequestCreate,
    LeaveRequestRead,
)
from backend.services.audit_service import record_audit_log
from backend.services.notification_service import (
    notify_approvers_for_employee,
    notify_employee,
)


def calculate_working_days(start_date: date, end_date: date) -> int:
    """Count weekdays (Mon-Fri) between start_date and end_date inclusive."""
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be on or after start_date.",
        )

    days = 0
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)

    if days == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected date range contains no working days (Mon-Fri).",
        )
    return days


def serialize_leave_request(req: LeaveRequest) -> LeaveRequestRead:
    """Serialize a LeaveRequest ORM object into LeaveRequestRead."""
    return LeaveRequestRead(
        id=req.id,
        employee_id=req.employee_id,
        employee_name=req.employee.name,
        employee_code=req.employee.employee_code,
        leave_type_id=req.leave_type_id,
        leave_type_name=req.leave_type.name,
        start_date=req.start_date,
        end_date=req.end_date,
        days_requested=req.days_requested,
        reason=req.reason,
        status=req.status,
        approver_id=req.approver_id,
        approver_name=req.approver.name if req.approver else None,
        decision_notes=req.decision_notes,
        created_at=req.created_at,
        decided_at=req.decided_at,
    )


def list_leave_types(db: Session) -> list[LeaveType]:
    """Return all configured leave types."""
    return db.query(LeaveType).order_by(LeaveType.id.asc()).all()


def get_leave_balances(
    db: Session,
    current_user: User,
    *,
    employee_id: int | None = None,
    year: int | None = None,
) -> list[LeaveBalanceRead]:
    """Return leave balances for an authorized employee (defaults to self)."""
    target_emp_id = employee_id or current_user.employee_id
    if target_emp_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No employee profile linked to this user.",
        )

    target_emp = db.query(Employee).filter(Employee.id == target_emp_id).first()
    if target_emp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    if not can_view_employee(current_user, target_emp):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view leave balances for this employee.",
        )

    target_year = year or date.today().year
    rows = (
        db.query(LeaveBalance)
        .options(joinedload(LeaveBalance.leave_type))
        .filter(
            LeaveBalance.employee_id == target_emp_id,
            LeaveBalance.year == target_year,
        )
        .order_by(LeaveBalance.leave_type_id.asc())
        .all()
    )

    return [
        LeaveBalanceRead(
            id=row.id,
            employee_id=row.employee_id,
            leave_type_id=row.leave_type_id,
            leave_type_name=row.leave_type.name,
            year=row.year,
            allocated=row.allocated,
            used=row.used,
            remaining=max(0, row.allocated - row.used),
        )
        for row in rows
    ]


def list_leave_requests(
    db: Session,
    current_user: User,
    *,
    limit: int = 100,
    offset: int = 0,
) -> list[LeaveRequestRead]:
    """List leave requests visible to the caller's role."""
    query = db.query(LeaveRequest).options(
        joinedload(LeaveRequest.employee),
        joinedload(LeaveRequest.approver),
        joinedload(LeaveRequest.leave_type),
    )

    if current_user.role == UserRole.HR_ADMIN.value:
        scoped = query
    elif current_user.role == UserRole.MANAGER.value:
        if current_user.employee_id is None:
            return []
        subquery_emp_ids = [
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
        scoped = query.filter(LeaveRequest.employee_id.in_(subquery_emp_ids))
    else:
        if current_user.employee_id is None:
            return []
        scoped = query.filter(LeaveRequest.employee_id == current_user.employee_id)

    rows = (
        scoped.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )
    return [serialize_leave_request(row) for row in rows]


def submit_leave_request(
    db: Session,
    current_user: User,
    payload: LeaveRequestCreate,
) -> LeaveRequestRead:
    """Validate dates/balance and create a pending leave request for current_user."""
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your account is not linked to an employee profile.",
        )

    employee = (
        db.query(Employee)
        .filter(Employee.id == current_user.employee_id)
        .first()
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee profile not found.",
        )

    leave_type = (
        db.query(LeaveType).filter(LeaveType.id == payload.leave_type_id).first()
    )
    if leave_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave type not found.",
        )

    if payload.start_date.year != payload.end_date.year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leave requests cannot span across calendar years; submit separate requests per year.",
        )

    days_requested = calculate_working_days(payload.start_date, payload.end_date)

    # Check overlapping pending or approved leave requests
    overlap = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == employee.id,
            LeaveRequest.status.in_(
                [LeaveStatus.PENDING.value, LeaveStatus.APPROVED.value]
            ),
            and_(
                LeaveRequest.start_date <= payload.end_date,
                LeaveRequest.end_date >= payload.start_date,
            ),
        )
        .first()
    )
    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Dates overlap with existing {overlap.status} leave request "
                f"(#{overlap.id}: {overlap.start_date} to {overlap.end_date})."
            ),
        )

    # Verify balance for the requested year
    balance = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.employee_id == employee.id,
            LeaveBalance.leave_type_id == leave_type.id,
            LeaveBalance.year == payload.start_date.year,
        )
        .first()
    )
    if balance is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No {leave_type.name} allocation configured for {payload.start_date.year}.",
        )

    available = balance.allocated - balance.used
    if days_requested > available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient {leave_type.name} balance: requested {days_requested} "
                f"working day(s), available {available}."
            ),
        )

    leave_req = LeaveRequest(
        employee_id=employee.id,
        leave_type_id=leave_type.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        days_requested=days_requested,
        reason=payload.reason,
        status=LeaveStatus.PENDING.value,
        approver_id=employee.manager_id,
    )
    db.add(leave_req)
    db.flush()

    approval = Approval(
        requester_id=employee.id,
        approver_id=employee.manager_id,
        action_type="leave_request",
        entity_id=leave_req.id,
        status=LeaveStatus.PENDING.value,
    )
    db.add(approval)
    db.commit()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="submit_leave_request",
        entity_type="leave_request",
        entity_id=leave_req.id,
        details=f"{leave_type.name} for {days_requested} day(s) ({payload.start_date}..{payload.end_date})",
    )

    notify_approvers_for_employee(
        db,
        employee=employee,
        title=f"New Leave Request #{leave_req.id}",
        message=(
            f"{employee.name} requested {days_requested} day(s) of {leave_type.name} "
            f"({payload.start_date} to {payload.end_date})."
        ),
        category="leave",
    )

    loaded = (
        db.query(LeaveRequest)
        .options(
            joinedload(LeaveRequest.employee),
            joinedload(LeaveRequest.approver),
            joinedload(LeaveRequest.leave_type),
        )
        .filter(LeaveRequest.id == leave_req.id)
        .first()
    )
    assert loaded is not None
    return serialize_leave_request(loaded)


def decide_leave_request(
    db: Session,
    current_user: User,
    request_id: int,
    *,
    approve: bool,
    notes: str | None = None,
) -> LeaveRequestRead:
    """Approve or reject a pending leave request with strict RBAC and transactional balance updates."""
    leave_req = (
        db.query(LeaveRequest)
        .options(
            joinedload(LeaveRequest.employee),
            joinedload(LeaveRequest.approver),
            joinedload(LeaveRequest.leave_type),
        )
        .filter(LeaveRequest.id == request_id)
        .first()
    )
    if leave_req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave request not found.",
        )

    # Rule: An employee must NEVER approve or reject their own request
    if current_user.employee_id == leave_req.employee_id:
        record_audit_log(
            db,
            user_id=current_user.id,
            action="self_approval_blocked",
            entity_type="leave_request",
            entity_id=leave_req.id,
            details="Blocked attempt to decide own leave request",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employees cannot approve or reject their own leave requests.",
        )

    if current_user.role == UserRole.EMPLOYEE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized managers or HR administrators can decide leave requests.",
        )

    if current_user.role == UserRole.MANAGER.value:
        if not is_assigned_manager(current_user, leave_req.employee.manager_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers may only decide leave requests for their direct reports.",
            )

    if leave_req.status != LeaveStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Leave request has already been {leave_req.status}.",
        )

    now = datetime.now(timezone.utc)
    if approve:
        balance = (
            db.query(LeaveBalance)
            .filter(
                LeaveBalance.employee_id == leave_req.employee_id,
                LeaveBalance.leave_type_id == leave_req.leave_type_id,
                LeaveBalance.year == leave_req.start_date.year,
            )
            .with_for_update()
            .first()
        )
        if balance is None or (balance.allocated - balance.used) < leave_req.days_requested:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient remaining leave balance to approve this request.",
            )
        balance.used += leave_req.days_requested
        leave_req.status = LeaveStatus.APPROVED.value
    else:
        leave_req.status = LeaveStatus.REJECTED.value

    leave_req.approver_id = current_user.employee_id
    leave_req.decision_notes = notes
    leave_req.decided_at = now

    approval = (
        db.query(Approval)
        .filter(
            Approval.action_type == "leave_request",
            Approval.entity_id == leave_req.id,
        )
        .first()
    )
    if approval is not None:
        approval.status = leave_req.status
        approval.approver_id = current_user.employee_id
        approval.notes = notes
        approval.decision_at = now

    db.commit()
    db.refresh(leave_req)

    action_name = "approve_leave_request" if approve else "reject_leave_request"
    record_audit_log(
        db,
        user_id=current_user.id,
        action=action_name,
        entity_type="leave_request",
        entity_id=leave_req.id,
        details=f"Employee {leave_req.employee.employee_code}, days={leave_req.days_requested}",
    )

    decision_label = "approved" if approve else "rejected"
    notify_employee(
        db,
        employee_id=leave_req.employee_id,
        title=f"Leave Request #{leave_req.id} {decision_label.title()}",
        message=(
            f"Your {leave_req.leave_type.name} request ({leave_req.start_date} to "
            f"{leave_req.end_date}) was {decision_label}."
            + (f" Notes: {notes}" if notes else "")
        ),
        category="leave",
    )

    loaded = (
        db.query(LeaveRequest)
        .options(
            joinedload(LeaveRequest.employee),
            joinedload(LeaveRequest.approver),
            joinedload(LeaveRequest.leave_type),
        )
        .filter(LeaveRequest.id == leave_req.id)
        .first()
    )
    assert loaded is not None
    return serialize_leave_request(loaded)
