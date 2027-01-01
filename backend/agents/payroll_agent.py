from dataclasses import dataclass, field
from datetime import date
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import User, UserRole
from backend.tools import payroll_tools

MONTH_RE = re.compile(r"\b(\d{4}-\d{2})\b")
# Whole words only, so "allowances" is not read as "all"; "all my ..." is a personal query.
GROUP_SCOPE_RE = re.compile(
    r"\ball\b(?!\s+(?:of\s+)?my\b)|\beveryone\b|\bteam payroll\b"
    r"|\bcompany payroll\b|\bsummary\b"
)


@dataclass
class PayrollAgentResult:
    """Output returned by the Payroll Assistant Agent."""

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    llm_used: bool = False
    agent_name: str = "payroll_agent"


def handle_payroll_query(
    db: Session,
    current_user: User,
    question: str,
) -> PayrollAgentResult:
    """Answer authorized salary breakdown and missing-payroll queries using Python tools."""
    lowered = question.lower()
    month_match = MONTH_RE.search(question)
    month_filter = month_match.group(1) if month_match else None

    if "missing" in lowered:
        target_month = month_filter or date.today().strftime("%Y-%m")
        try:
            missing = payroll_tools.get_missing_payroll(db, current_user, target_month)
        except HTTPException as exc:
            return PayrollAgentResult(answer=f"Access denied: {exc.detail}")
        if not missing:
            return PayrollAgentResult(
                answer=f"All active employees have payroll records for `{target_month}`."
            )
        lines = [f"Active employees missing payroll for `{target_month}`:"]
        for emp in missing:
            lines.append(f"- **{emp.name}** (`{emp.employee_code}`)")
        return PayrollAgentResult(answer="\n".join(lines))

    # Default: own salary breakdown (never expose other employees unless explicitly scoped & authorized)
    try:
        records = payroll_tools.get_authorized_payroll(db, current_user, month=month_filter)
    except HTTPException as exc:
        return PayrollAgentResult(answer=f"Access denied: {exc.detail}")

    if GROUP_SCOPE_RE.search(lowered):
        if current_user.role == UserRole.EMPLOYEE.value:
            return PayrollAgentResult(
                answer="Access denied: Employees can only view their own salary breakdown."
            )
        if not records:
            return PayrollAgentResult(answer="No payroll records found in your authorized scope.")
        total_net = round(sum(r.net_salary for r in records), 2)
        lines = [
            f"Authorized payroll summary ({len(records)} record(s), total net: **${total_net:,.2f}**):"
        ]
        for r in records[:8]:
            lines.append(
                f"- **{r.employee_name}** (`{r.month}`): Base ${r.base_salary:,.2f} + Allowances ${r.allowances:,.2f} "
                f"- Deductions ${r.deductions:,.2f} = **${r.net_salary:,.2f}**"
            )
        return PayrollAgentResult(answer="\n".join(lines))

    own_records = [r for r in records if r.employee_id == current_user.employee_id]
    if not own_records:
        return PayrollAgentResult(
            answer="No payroll records were found for your employee profile yet."
        )

    latest = own_records[0]
    return PayrollAgentResult(
        answer=(
            f"**Salary Breakdown for {latest.employee_name} (`{latest.month}`)**\n"
            f"- Base Salary: ${latest.base_salary:,.2f}\n"
            f"- Allowances: +${latest.allowances:,.2f}\n"
            f"- Deductions: -${latest.deductions:,.2f}\n"
            f"- **Net Salary:** **${latest.net_salary:,.2f}**"
        )
    )
