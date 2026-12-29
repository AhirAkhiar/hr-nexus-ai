from typing import Any, TypedDict


class HRGraphState(TypedDict, total=False):
    """Shared LangGraph state passed from the HR Supervisor to specialist nodes."""

    query: str
    selected_agent: str
    answer: str
    sources: list[dict[str, Any]]
    llm_used: bool
