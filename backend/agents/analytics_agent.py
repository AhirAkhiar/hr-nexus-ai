from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import User
from backend.tools import analytics_tools


@dataclass
class AnalyticsAgentResult:
    """Output returned by the HR Analytics Agent."""

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    llm_used: bool = False
    agent_name: str = "analytics_agent"


def handle_analytics_query(
    db: Session,
    current_user: User,
    question: str,
) -> AnalyticsAgentResult:
    """Answer authorized workforce and HR metrics queries derived from Pandas."""
    try:
        overview = analytics_tools.get_hr_analytics_overview(db, current_user)
    except HTTPException as exc:
        return AnalyticsAgentResult(answer=f"Access denied: {exc.detail}")

    lowered = question.lower()

    if "department" in lowered or "distribution" in lowered or "how many employees" in lowered:
        # Check if asking about a specific department
        for item in overview.department_distribution:
            dept_name = str(item["department"])
            if dept_name.lower() in lowered:
                return AnalyticsAgentResult(
                    answer=f"There are **{item['count']}** employee(s) in **{dept_name}** (scope: `{overview.scope}`)."
                )
        lines = [
            f"Employee distribution by department (scope: `{overview.scope}`, total: **{overview.total_employees}**):"
        ]
        for item in overview.department_distribution:
            lines.append(f"- **{item['department']}**: {item['count']} employee(s)")
        return AnalyticsAgentResult(answer="\n".join(lines))

    if "leave" in lowered or "pending" in lowered:
        lines = [
            f"Leave analytics (scope: `{overview.scope}`): **{overview.pending_leave_requests}** pending request(s)."
        ]
        for item in overview.leave_by_status:
            lines.append(f"- `{item['status']}`: {item['count']}")
        return AnalyticsAgentResult(answer="\n".join(lines))

    if "attendance" in lowered:
        return AnalyticsAgentResult(
            answer=(
                f"Attendance rate in your `{overview.scope}` scope is **{overview.attendance_rate_pct}%**."
            )
        )

    return AnalyticsAgentResult(
        answer=(
            f"**HR Analytics Overview (scope: `{overview.scope}`)**\n"
            f"- Total Employees: **{overview.total_employees}** (Active: {overview.active_employees})\n"
            f"- Pending Leave Requests: **{overview.pending_leave_requests}**\n"
            f"- Open Positions: **{overview.open_positions}** (Active Applications: {overview.active_applications})\n"
            f"- Attendance Rate: **{overview.attendance_rate_pct}%**"
        )
    )
