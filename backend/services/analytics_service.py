from fastapi import HTTPException, status
import pandas as pd
from sqlalchemy import false
from sqlalchemy.orm import Session, joinedload

from backend.core.permissions import filter_authorized_employees
from backend.database.models import (
    Application,
    Attendance,
    Employee,
    Job,
    LeaveRequest,
    LeaveStatus,
    User,
    UserRole,
)
from backend.database.schemas import AnalyticsOverview


def get_analytics_overview(db: Session, current_user: User) -> AnalyticsOverview:
    """Compute role-scoped HR analytics using parameterized ORM queries and Pandas."""
    if current_user.role not in (UserRole.HR_ADMIN.value, UserRole.MANAGER.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="HR Analytics is restricted to HR administrators and managers.",
        )

    emp_query = filter_authorized_employees(
        db.query(Employee).options(joinedload(Employee.department)),
        current_user,
    )
    employees = emp_query.all()
    emp_ids = [e.id for e in employees]

    emp_df = pd.DataFrame(
        [
            {
                "id": e.id,
                "department": e.department.name if e.department else "Unassigned",
                "status": e.status,
            }
            for e in employees
        ]
    )

    total_employees = int(len(emp_df))
    active_employees = (
        int((emp_df["status"] == "active").sum()) if not emp_df.empty else 0
    )

    department_distribution: list[dict[str, object]] = []
    if not emp_df.empty:
        dept_counts = (
            emp_df.groupby("department", as_index=False)["id"]
            .count()
            .rename(columns={"id": "count"})
            .sort_values(by="count", ascending=False)
        )
        department_distribution = dept_counts.to_dict(orient="records")

    # Leave breakdown
    leave_rows = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.employee_id.in_(emp_ids))
        .all()
        if emp_ids
        else []
    )
    leave_df = pd.DataFrame([{"status": r.status} for r in leave_rows])
    pending_leave_requests = (
        int((leave_df["status"] == LeaveStatus.PENDING.value).sum())
        if not leave_df.empty
        else 0
    )
    leave_by_status = (
        leave_df.groupby("status", as_index=False)
        .size()
        .rename(columns={"size": "count"})
        .to_dict(orient="records")
        if not leave_df.empty
        else []
    )

    # Recruitment breakdown
    job_query = db.query(Job)
    app_query = db.query(Application)
    if current_user.role == UserRole.MANAGER.value:
        # Without an employee profile, "== None" would match unassigned jobs
        job_scope = (
            Job.hiring_manager_id == current_user.employee_id
            if current_user.employee_id is not None
            else false()
        )
        job_query = job_query.filter(job_scope)
        app_query = app_query.join(Application.job).filter(job_scope)

    jobs = job_query.all()
    apps = app_query.all()
    open_positions = sum(1 for j in jobs if j.status == "open")
    app_df = pd.DataFrame([{"status": a.status} for a in apps])
    active_applications = (
        int((~app_df["status"].isin(["rejected", "hired"])).sum())
        if not app_df.empty
        else 0
    )
    recruitment_by_status = (
        app_df.groupby("status", as_index=False)
        .size()
        .rename(columns={"size": "count"})
        .to_dict(orient="records")
        if not app_df.empty
        else []
    )

    # Attendance summary
    att_rows = (
        db.query(Attendance)
        .filter(Attendance.employee_id.in_(emp_ids))
        .all()
        if emp_ids
        else []
    )
    att_df = pd.DataFrame([{"status": a.status} for a in att_rows])
    attendance_summary = (
        att_df.groupby("status", as_index=False)
        .size()
        .rename(columns={"size": "count"})
        .to_dict(orient="records")
        if not att_df.empty
        else []
    )
    if not att_df.empty:
        attended = int(att_df["status"].isin(["present", "remote"]).sum())
        attendance_rate_pct = round((attended / len(att_df)) * 100.0, 1)
    else:
        attendance_rate_pct = 0.0

    scope_label = (
        "company" if current_user.role == UserRole.HR_ADMIN.value else "team"
    )
    return AnalyticsOverview(
        scope=scope_label,
        total_employees=total_employees,
        active_employees=active_employees,
        pending_leave_requests=pending_leave_requests,
        open_positions=open_positions,
        active_applications=active_applications,
        attendance_rate_pct=attendance_rate_pct,
        department_distribution=department_distribution,
        leave_by_status=leave_by_status,
        recruitment_by_status=recruitment_by_status,
        attendance_summary=attendance_summary,
    )
