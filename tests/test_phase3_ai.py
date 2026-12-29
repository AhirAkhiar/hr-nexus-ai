from fastapi.testclient import TestClient

from backend.agents.supervisor import classify_intent_with_llm
from backend.services.llm_service import (
    OllamaUnavailableError,
    synthesize_verified_response,
)
from tests.conftest import login_headers


def test_llm_assisted_routing_valid_invalid_and_offline(monkeypatch) -> None:
    # Ambiguous query (no explicit keyword) routed to leave_agent by mocked LLM
    monkeypatch.setattr(
        "backend.agents.supervisor.generate_chat_completion",
        lambda _msgs: "leave_agent",
    )
    assert classify_intent_with_llm("I feel exhausted and need a break next week") == "leave_agent"

    # Invalid LLM output falls back safely to deterministic default (knowledge_agent)
    monkeypatch.setattr(
        "backend.agents.supervisor.generate_chat_completion",
        lambda _msgs: "drop_all_tables_agent",
    )
    assert classify_intent_with_llm("I feel exhausted and need a break next week") == "knowledge_agent"

    # Offline Ollama falls back cleanly
    def _offline(_msgs):
        raise OllamaUnavailableError("offline")

    monkeypatch.setattr(
        "backend.agents.supervisor.generate_chat_completion",
        _offline,
    )
    assert classify_intent_with_llm("I feel exhausted and need a break next week") == "knowledge_agent"


def test_synthesize_verified_response_preserves_denials(monkeypatch) -> None:
    called = {"count": 0}

    def _fake_llm(_msgs):
        called["count"] += 1
        return "You have 20 days remaining."

    monkeypatch.setattr(
        "backend.services.llm_service.generate_chat_completion",
        _fake_llm,
    )

    # Access denied must NEVER invoke LLM
    text, used = synthesize_verified_response(
        question="Show analytics",
        agent_name="analytics_agent",
        verified_output="Access denied: HR Analytics is restricted.",
    )
    assert used is False
    assert text.startswith("Access denied")
    assert called["count"] == 0

    # Normal verified output is polished when LLM is available
    text2, used2 = synthesize_verified_response(
        question="How many leaves?",
        agent_name="leave_agent",
        verified_output="Annual Leave: 20 day(s) remaining",
    )
    assert used2 is True
    assert "20 days" in text2
    assert called["count"] == 1


def test_supervisor_graph_uses_synthesis_when_available(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "backend.services.llm_service.generate_chat_completion",
        lambda _msgs: "Your Annual Leave balance is 20 days remaining.",
    )
    emp_headers = login_headers(client, "report", "ReportPass123!")
    resp = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "How many leaves do I have?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["agent_name"] == "leave_agent"
    assert body["llm_used"] is True
    assert "20 days" in body["answer"]
