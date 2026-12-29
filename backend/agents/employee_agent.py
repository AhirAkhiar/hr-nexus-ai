from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import User, UserRole
from backend.tools import employee_tools


@dataclass
class EmployeeAgentResult:
    """Output returned by the Employee Profile & Directory Agent."""

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    llm_used: bool = False
    agent_name: str = "employee_agent"


def handle_employee_query(
    db: Session,
    current_user: User,
    question: str,
) -> EmployeeAgentResult:
    """Answer profile and authorized directory queries derived from authenticated session."""
    lowered = question.lower()
    try:
        profile = employee_tools.get_my_profile(db, current_user)
    except HTTPException as exc:
        return EmployeeAgentResult(answer=f"Access denied: {exc.detail}")

    if any(word in lowered for word in ("team", "directory", "direct reports", "employees list")):
        if current_user.role == UserRole.EMPLOYEE.value:
            return EmployeeAgentResult(
                answer="Employees may only view their own profile. Directory access is restricted to authorized managers and HR administrators."
            )
        team = employee_tools.list_authorized_directory(db, current_user)
        lines = [f"Authorized employee records ({len(team)}):"]
        for emp in team[:10]:
            lines.append(
                f"- **{emp.name}** (`{emp.employee_code}`) — {emp.designation or 'N/A'}, "
                f"{emp.department_name or 'Unassigned'}"
            )
        return EmployeeAgentResult(answer="\n".join(lines))

    if profile is None:
        return EmployeeAgentResult(
            answer="No employee profile is linked to your account."
        )

    if "joining" in lowered or "joined" in lowered or "start date" in lowered:
        return EmployeeAgentResult(
            answer=(
                f"Your joining date is **{profile.joining_date or 'not recorded'}** "
                f"({profile.designation or 'Role N/A'} in {profile.department_name or 'Unassigned'})."
            )
        )

    return EmployeeAgentResult(
        answer=(
            f"**Employee Profile — {profile.name} (`{profile.employee_code}`)**\n"
            f"- Email: {profile.email}\n"
            f"- Department: {profile.department_name or 'Unassigned'}\n"
            f"- Designation: {profile.designation or '-'}\n"
            f"- Joining Date: {profile.joining_date or '-'}\n"
            f"- Status: {profile.status}"
        )
    )
