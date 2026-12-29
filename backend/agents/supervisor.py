from dataclasses import dataclass, field
from typing import Any

from chromadb.api.models.Collection import Collection
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from backend.agents.analytics_agent import handle_analytics_query
from backend.agents.employee_agent import handle_employee_query
from backend.agents.knowledge_agent import answer_policy_question
from backend.agents.leave_agent import handle_leave_query
from backend.agents.payroll_agent import handle_payroll_query
from backend.agents.recruitment_agent import handle_recruitment_query
from backend.agents.state import HRGraphState
from backend.database.models import User
from backend.services.llm_service import (
    OllamaUnavailableError,
    generate_chat_completion,
    synthesize_verified_response,
)

ALLOWED_AGENTS = (
    "knowledge_agent",
    "leave_agent",
    "recruitment_agent",
    "payroll_agent",
    "analytics_agent",
    "employee_agent",
)


@dataclass
class SupervisorResponse:
    """Unified output returned by the LangGraph HR Supervisor."""

    answer: str
    agent_name: str
    llm_used: bool = False
    sources: list[dict[str, Any]] = field(default_factory=list)


def classify_intent(query: str) -> str:
    """Route an HR user query across the six specialist agents."""
    lowered = query.lower()

    policy_markers = (
        "policy",
        "policies",
        "rule",
        "rules",
        "guideline",
        "guidelines",
        "probation",
        "onboarding",
        "benefit",
        "benefits",
        "allowed",
        "carry over",
        "stipend",
        "hybrid",
        "documentation",
    )
    if any(marker in lowered for marker in policy_markers):
        return "knowledge_agent"

    payroll_markers = (
        "salary",
        "payroll",
        "payslip",
        "allowance",
        "allowances",
        "deduction",
        "deductions",
        "net pay",
        "compensation",
    )
    if any(marker in lowered for marker in payroll_markers):
        return "payroll_agent"

    analytics_markers = (
        "distribution",
        "analytics",
        "how many employees",
        "most employees",
        "turnover",
        "headcount",
        "attendance rate",
        "leave requests are pending",
        "monthly recruitment trend",
    )
    if any(marker in lowered for marker in analytics_markers):
        return "analytics_agent"

    leave_markers = (
        "leave balance",
        "leaves do i have",
        "leave do i have",
        "my leave",
        "my leaves",
        "leave status",
        "leave request",
        "apply for",
        "request leave",
        "book leave",
        "days remaining",
        "remaining leave",
    )
    if any(marker in lowered for marker in leave_markers):
        return "leave_agent"

    recruitment_markers = (
        "candidate",
        "candidates",
        "cv",
        "resume",
        "recruitment",
        "hiring",
        "job opening",
        "open positions",
        "open jobs",
        "interview",
        "interviews",
        "applicant",
    )
    if any(marker in lowered for marker in recruitment_markers):
        return "recruitment_agent"

    employee_markers = (
        "joining date",
        "start date",
        "employee code",
        "my profile",
        "my designation",
        "my department",
        "my email",
        "directory",
        "direct reports",
    )
    if any(marker in lowered for marker in employee_markers):
        return "employee_agent"

    return "knowledge_agent"


def _has_keyword_match(query: str) -> bool:
    """Return True if the query matches an explicit deterministic routing rule."""
    lowered = query.lower()
    all_markers = (
        "policy", "policies", "rule", "rules", "guideline", "guidelines",
        "probation", "onboarding", "benefit", "benefits", "allowed",
        "carry over", "stipend", "hybrid", "documentation",
        "salary", "payroll", "payslip", "allowance", "allowances",
        "deduction", "deductions", "net pay", "compensation",
        "distribution", "analytics", "how many employees", "most employees",
        "turnover", "headcount", "attendance rate", "leave requests are pending",
        "monthly recruitment trend",
        "leave balance", "leaves do i have", "leave do i have", "my leave",
        "my leaves", "leave status", "leave request", "apply for",
        "request leave", "book leave", "days remaining", "remaining leave",
        "candidate", "candidates", "cv", "resume", "recruitment", "hiring",
        "job opening", "open positions", "open jobs", "interview", "interviews",
        "applicant",
        "joining date", "start date", "employee code", "my profile",
        "my designation", "my department", "my email", "directory", "direct reports",
    )
    return any(marker in lowered for marker in all_markers)


def classify_intent_with_llm(query: str) -> str:
    """Classify ambiguous queries via Ollama, with strict allowlist & deterministic fallback."""
    if _has_keyword_match(query):
        return classify_intent(query)

    system_prompt = (
        "You are an intent router for an HR platform. Reply with ONLY ONE exact agent name "
        "from this list and nothing else:\n"
        "- knowledge_agent (company policies, handbook, benefits, rules)\n"
        "- leave_agent (personal leave balance, status, applying for time off)\n"
        "- recruitment_agent (candidates, CVs, jobs, interviews)\n"
        "- payroll_agent (salary, payslip, deductions, allowances)\n"
        "- analytics_agent (headcount, distributions, attendance/leave metrics)\n"
        "- employee_agent (personal profile, joining date, team directory)"
    )
    try:
        raw = generate_chat_completion(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query},
            ]
        ).strip().lower()
        for agent in ALLOWED_AGENTS:
            if agent in raw:
                return agent
    except OllamaUnavailableError:
        pass
    return classify_intent(query)


def _supervisor_node(state: HRGraphState) -> HRGraphState:
    selected = classify_intent_with_llm(state["query"])
    return {"selected_agent": selected}


def _route_condition(state: HRGraphState) -> str:
    return state["selected_agent"]


def _runtime_deps(config: RunnableConfig) -> tuple[Session, User, Collection | None]:
    cfg = config.get("configurable") or {}
    return cfg["db"], cfg["current_user"], cfg.get("collection")


def _knowledge_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    _, current_user, collection = _runtime_deps(config)
    res = answer_policy_question(
        question=state["query"],
        user_role=current_user.role,
        collection=collection,
    )
    return {
        "answer": res.answer,
        "sources": res.sources,
        "llm_used": res.llm_used,
    }


def _leave_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    db, current_user, _ = _runtime_deps(config)
    res = handle_leave_query(db, current_user, state["query"])
    answer, llm_used = synthesize_verified_response(
        question=state["query"],
        agent_name="leave_agent",
        verified_output=res.answer,
    )
    return {
        "answer": answer,
        "sources": res.sources,
        "llm_used": llm_used,
    }


def _recruitment_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    db, current_user, _ = _runtime_deps(config)
    res = handle_recruitment_query(db, current_user, state["query"])
    answer, llm_used = synthesize_verified_response(
        question=state["query"],
        agent_name="recruitment_agent",
        verified_output=res.answer,
    )
    return {
        "answer": answer,
        "sources": res.sources,
        "llm_used": llm_used,
    }


def _payroll_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    db, current_user, _ = _runtime_deps(config)
    res = handle_payroll_query(db, current_user, state["query"])
    answer, llm_used = synthesize_verified_response(
        question=state["query"],
        agent_name="payroll_agent",
        verified_output=res.answer,
    )
    return {
        "answer": answer,
        "sources": res.sources,
        "llm_used": llm_used,
    }


def _analytics_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    db, current_user, _ = _runtime_deps(config)
    res = handle_analytics_query(db, current_user, state["query"])
    answer, llm_used = synthesize_verified_response(
        question=state["query"],
        agent_name="analytics_agent",
        verified_output=res.answer,
    )
    return {
        "answer": answer,
        "sources": res.sources,
        "llm_used": llm_used,
    }


def _employee_node(state: HRGraphState, config: RunnableConfig) -> HRGraphState:
    db, current_user, _ = _runtime_deps(config)
    res = handle_employee_query(db, current_user, state["query"])
    answer, llm_used = synthesize_verified_response(
        question=state["query"],
        agent_name="employee_agent",
        verified_output=res.answer,
    )
    return {
        "answer": answer,
        "sources": res.sources,
        "llm_used": llm_used,
    }


def build_supervisor_graph():
    """Build and compile the LangGraph multi-agent supervisor workflow."""
    graph = StateGraph(HRGraphState)
    graph.add_node("supervisor", _supervisor_node)
    graph.add_node("knowledge_agent", _knowledge_node)
    graph.add_node("leave_agent", _leave_node)
    graph.add_node("recruitment_agent", _recruitment_node)
    graph.add_node("payroll_agent", _payroll_node)
    graph.add_node("analytics_agent", _analytics_node)
    graph.add_node("employee_agent", _employee_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        _route_condition,
        {
            "knowledge_agent": "knowledge_agent",
            "leave_agent": "leave_agent",
            "recruitment_agent": "recruitment_agent",
            "payroll_agent": "payroll_agent",
            "analytics_agent": "analytics_agent",
            "employee_agent": "employee_agent",
        },
    )
    for agent_name in (
        "knowledge_agent",
        "leave_agent",
        "recruitment_agent",
        "payroll_agent",
        "analytics_agent",
        "employee_agent",
    ):
        graph.add_edge(agent_name, END)

    return graph.compile()


hr_supervisor_graph = build_supervisor_graph()


def route_user_query(
    db: Session,
    current_user: User,
    question: str,
    *,
    collection: Collection | None = None,
) -> SupervisorResponse:
    """Invoke the compiled LangGraph supervisor to execute the right specialist."""
    final_state = hr_supervisor_graph.invoke(
        {"query": question},
        config={
            "configurable": {
                "db": db,
                "current_user": current_user,
                "collection": collection,
            }
        },
    )
    return SupervisorResponse(
        answer=final_state.get("answer", ""),
        agent_name=final_state.get("selected_agent", "knowledge_agent"),
        llm_used=bool(final_state.get("llm_used", False)),
        sources=final_state.get("sources") or [],
    )
