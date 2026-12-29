from dataclasses import dataclass, field
from datetime import date
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import User
from backend.tools import leave_tools

ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


@dataclass
class LeaveAgentResult:
    """Output returned by the Leave Management Agent."""

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    llm_used: bool = False
    agent_name: str = "leave_agent"


def _format_balances(db: Session, current_user: User) -> str:
    balances = leave_tools.get_leave_balance(db, current_user)
    if not balances:
        return "No leave balances are configured for your employee profile this year."
    lines = ["Here is your leave balance for this year:"]
    for b in balances:
        lines.append(
            f"- **{b.leave_type_name}**: {b.remaining} day(s) remaining "
            f"({b.used} used of {b.allocated} allocated)"
        )
    return "\n".join(lines)


def _format_status(db: Session, current_user: User) -> str:
    requests = leave_tools.get_leave_status(db, current_user)
    own_requests = [
        r for r in requests if r.employee_id == current_user.employee_id
    ]
    if not own_requests:
        return "You have not submitted any leave requests yet."
    lines = ["Your recent leave requests:"]
    for r in own_requests[:5]:
        lines.append(
            f"- **#{r.id} ({r.leave_type_name})**: {r.start_date} to {r.end_date} "
            f"({r.days_requested} working day(s)) — status: **{r.status}**"
        )
    return "\n".join(lines)


def handle_leave_query(
    db: Session,
    current_user: User,
    question: str,
) -> LeaveAgentResult:
    """Handle leave balance, status, and pending leave submission queries."""
    lowered = question.lower()

    if current_user.employee_id is None:
        return LeaveAgentResult(
            answer="Your user account is not linked to an employee profile, so leave tools are unavailable."
        )

    # 1. Leave application intent with explicit YYYY-MM-DD dates
    if any(word in lowered for word in ("apply", "submit", "request", "book", "take")):
        date_matches = ISO_DATE_RE.findall(question)
        if len(date_matches) >= 2:
            try:
                start_dt = date.fromisoformat(date_matches[0])
                end_dt = date.fromisoformat(date_matches[1])
                types = leave_tools.get_leave_types(db)
                chosen_type = next(
                    (
                        lt
                        for lt in types
                        if lt.name.lower().split()[0] in lowered
                    ),
                    types[0] if types else None,
                )
                if chosen_type is None:
                    return LeaveAgentResult(
                        answer="No leave types are configured in the system yet."
                    )
                created = leave_tools.create_leave_request(
                    db,
                    current_user,
                    leave_type_id=chosen_type.id,
                    start_date=start_dt,
                    end_date=end_dt,
                    reason=question[:250],
                )
                return LeaveAgentResult(
                    answer=(
                        f"Submitted **pending** {created.leave_type_name} request **#{created.id}** "
                        f"for **{created.start_date} to {created.end_date}** "
                        f"({created.days_requested} working day(s)). "
                        "An authorized manager or HR administrator must approve it before your balance is deducted."
                    )
                )
            except (ValueError, HTTPException) as exc:
                detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
                return LeaveAgentResult(
                    answer=f"Could not submit leave request: {detail}"
                )
        elif any(word in lowered for word in ("apply", "book", "submit")):
            return LeaveAgentResult(
                answer=(
                    "To submit a leave request via chat, include the leave type and dates in `YYYY-MM-DD` format "
                    "(for example: `Apply for annual leave from 2026-12-21 to 2026-12-22`), "
                    "or use the **Leave Management** page."
                )
            )

    # 2. Leave status intent
    if any(word in lowered for word in ("status", "pending", "approved", "rejected", "history")):
        return LeaveAgentResult(answer=_format_status(db, current_user))

    # 3. Default to leave balance lookup
    try:
        return LeaveAgentResult(answer=_format_balances(db, current_user))
    except HTTPException as exc:
        return LeaveAgentResult(answer=f"Could not retrieve leave balance: {exc.detail}")
