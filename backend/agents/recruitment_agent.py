from dataclasses import dataclass, field
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import User
from backend.tools import recruitment_tools


@dataclass
class RecruitmentAgentResult:
    """Output returned by the Recruitment Screening Agent."""

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    llm_used: bool = False
    agent_name: str = "recruitment_agent"


def handle_recruitment_query(
    db: Session,
    current_user: User,
    question: str,
) -> RecruitmentAgentResult:
    """Answer recruitment and candidate-screening queries honoring RBAC."""
    try:
        jobs = recruitment_tools.list_jobs(db, current_user)
        applications = recruitment_tools.list_applications(db, current_user)
    except HTTPException as exc:
        return RecruitmentAgentResult(
            answer=f"Access denied: {exc.detail}"
        )

    lowered = question.lower()
    query_terms = {
        tok
        for tok in re.findall(r"[a-z0-9+#.-]+", lowered)
        if len(tok) >= 3
        and tok
        not in {
            "find",
            "show",
            "list",
            "candidates",
            "candidate",
            "for",
            "the",
            "role",
            "roles",
            "position",
            "positions",
            "open",
            "job",
            "jobs",
            "who",
            "what",
            "are",
            "with",
        }
    }

    if "interview" in lowered:
        interviews = recruitment_tools.list_interviews(db, current_user)
        if not interviews:
            return RecruitmentAgentResult(
                answer="No interviews are currently scheduled in your authorized recruitment scope."
            )
        lines = ["Scheduled interviews in your scope:"]
        for iv in interviews[:5]:
            lines.append(
                f"- **{iv.candidate_name}** for *{iv.job_title}* — {iv.scheduled_at.isoformat()} ({iv.status})"
            )
        return RecruitmentAgentResult(answer="\n".join(lines))

    if any(word in lowered for word in ("position", "positions", "openings", "open jobs")) and "candidate" not in lowered:
        if not jobs:
            return RecruitmentAgentResult(
                answer="No job openings are currently assigned to your recruitment scope."
            )
        lines = ["Authorized job positions:"]
        for job in jobs:
            lines.append(
                f"- **#{job.id} {job.title}** ({job.status}) — Requirements: {job.requirements or 'Not specified'}"
            )
        return RecruitmentAgentResult(answer="\n".join(lines))

    if not applications:
        return RecruitmentAgentResult(
            answer="No candidate applications are currently available in your authorized scope."
        )

    matched_apps = []
    if query_terms:
        for app in applications:
            haystack = " ".join(
                [
                    app.job_title.lower(),
                    " ".join(s.lower() for s in app.extracted_skills),
                    (app.ai_summary or "").lower(),
                ]
            )
            if any(term in haystack for term in query_terms):
                matched_apps.append(app)

    selected_apps = matched_apps or applications
    lines = [
        "Here are the authorized candidate summaries for recruiter review (advisory only):"
    ]
    for app in selected_apps[:5]:
        skills_text = ", ".join(app.extracted_skills) if app.extracted_skills else "None extracted"
        questions_text = "; ".join(app.suggested_questions[:2]) if app.suggested_questions else "General role walkthrough"
        lines.append(
            f"\n**Candidate: {app.candidate_name}** (*{app.job_title}*, status: `{app.status}`)\n"
            f"- Documented skills: {skills_text}\n"
            f"- Summary: {app.ai_summary or 'N/A'}\n"
            f"- Suggested interview topics: {questions_text}"
        )

    return RecruitmentAgentResult(answer="\n".join(lines))
