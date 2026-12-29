from datetime import date, datetime

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from backend.database.models import Attendance, Employee, User, UserRole
from backend.database.schemas import AttendanceRead
from backend.services.audit_service import record_audit_log


def serialize_attendance(row: Attendance) -> AttendanceRead:
    """Convert Attendance ORM object into AttendanceRead schema."""
    return AttendanceRead(
        id=row.id,
        employee_id=row.employee_id,
        employee_name=row.employee.name,
        date=row.date,
        check_in=row.check_in,
        check_out=row.check_out,
        status=row.status,
    )


def list_authorized_attendance(
    db: Session,
    current_user: User,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[AttendanceRead]:
    """List attendance records scoped by the authenticated user's RBAC role."""
    query = db.query(Attendance).options(joinedload(Attendance.employee))
    if current_user.role == UserRole.HR_ADMIN.value:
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
        query = query.filter(Attendance.employee_id.in_(team_ids))
    else:
        if current_user.employee_id is None:
            return []
        query = query.filter(Attendance.employee_id == current_user.employee_id)

    rows = (
        query.order_by(Attendance.date.desc(), Attendance.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )
    return [serialize_attendance(row) for row in rows]


def check_in_today(
    db: Session, current_user: User, *, work_status: str = "present"
) -> AttendanceRead:
    """Record daily check-in for the authenticated employee."""
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No employee profile is linked to this account.",
        )

    today = date.today()
    existing = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == current_user.employee_id,
            Attendance.date == today,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Already checked in today at {existing.check_in}.",
        )

    now_hhmm = datetime.now().strftime("%H:%M")
    record = Attendance(
        employee_id=current_user.employee_id,
        date=today,
        check_in=now_hhmm,
        check_out=None,
        status=work_status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="attendance_check_in",
        entity_type="attendance",
        entity_id=record.id,
        details=f"Checked in at {now_hhmm} ({work_status})",
    )

    loaded = (
        db.query(Attendance)
        .options(joinedload(Attendance.employee))
        .filter(Attendance.id == record.id)
        .first()
    )
    assert loaded is not None
    return serialize_attendance(loaded)


def check_out_today(db: Session, current_user: User) -> AttendanceRead:
    """Record daily check-out for the authenticated employee."""
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No employee profile is linked to this account.",
        )

    today = date.today()
    record = (
        db.query(Attendance)
        .options(joinedload(Attendance.employee))
        .filter(
            Attendance.employee_id == current_user.employee_id,
            Attendance.date == today,
        )
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No check-in record found for today. Please check in first.",
        )
    if record.check_out is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Already checked out today at {record.check_out}.",
        )

    now_hhmm = datetime.now().strftime("%H:%M")
    record.check_out = now_hhmm
    db.commit()
    db.refresh(record)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="attendance_check_out",
        entity_type="attendance",
        entity_id=record.id,
        details=f"Checked out at {now_hhmm}",
    )
    return serialize_attendance(record)
