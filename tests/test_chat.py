from fastapi.testclient import TestClient

from backend.services.llm_service import OllamaUnavailableError
from tests.conftest import login_headers
from tests.test_rag import _make_test_collection


def test_chat_with_mocked_llm_and_conversation_isolation(
    client: TestClient, tmp_path, monkeypatch
) -> None:
    collection = _make_test_collection("chat_test")
    monkeypatch.setattr(
        "backend.rag.ingestion.get_policy_collection", lambda: collection
    )
    monkeypatch.setattr(
        "backend.rag.retrieval.get_policy_collection", lambda: collection
    )
    from backend.services import document_service

    monkeypatch.setattr(
        document_service,
        "get_settings",
        lambda: type(
            "SettingsProxy",
            (),
            {"HR_POLICIES_DIR": str(tmp_path / "policies")},
        )(),
    )

    admin_headers = login_headers(client, "admin", "AdminPass123!")
    emp_headers = login_headers(client, "report", "ReportPass123!")
    other_headers = login_headers(client, "other", "OtherPass123!")

    # Index a public leave policy
    upload_resp = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "title": "Annual Leave Policy",
            "category": "leave",
            "access_level": "all_employees",
        },
        files={
            "file": (
                "leave.txt",
                b"Employees receive 20 days of annual leave and 6 casual leave days.",
                "text/plain",
            )
        },
    )
    assert upload_resp.status_code == 201

    # Mock Ollama LLM completion
    monkeypatch.setattr(
        "backend.agents.knowledge_agent.generate_chat_completion",
        lambda messages: "According to the Annual Leave Policy, employees receive 20 days of annual leave.",
    )

    chat_resp = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "How many annual leave days do employees receive?"},
    )
    assert chat_resp.status_code == 200
    body = chat_resp.json()
    assert body["llm_used"] is True
    assert body["agent_name"] == "knowledge_agent"
    assert "20 days" in body["answer"]
    assert len(body["sources"]) >= 1
    conv_id = body["conversation_id"]

    # Owner can view messages
    msgs_resp = client.get(
        f"/api/chat/conversations/{conv_id}/messages", headers=emp_headers
    )
    assert msgs_resp.status_code == 200
    assert len(msgs_resp.json()) == 2

    # Another employee cannot read the owner's conversation
    forbidden_resp = client.get(
        f"/api/chat/conversations/{conv_id}/messages", headers=other_headers
    )
    assert forbidden_resp.status_code == 403


def test_chat_graceful_fallback_when_ollama_offline(
    client: TestClient, tmp_path, monkeypatch
) -> None:
    collection = _make_test_collection("chat_offline_test")
    monkeypatch.setattr(
        "backend.rag.ingestion.get_policy_collection", lambda: collection
    )
    monkeypatch.setattr(
        "backend.rag.retrieval.get_policy_collection", lambda: collection
    )
    from backend.services import document_service

    monkeypatch.setattr(
        document_service,
        "get_settings",
        lambda: type(
            "SettingsProxy",
            (),
            {"HR_POLICIES_DIR": str(tmp_path / "policies")},
        )(),
    )

    admin_headers = login_headers(client, "admin", "AdminPass123!")
    emp_headers = login_headers(client, "report", "ReportPass123!")

    client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "title": "Probation Policy",
            "category": "onboarding",
            "access_level": "all_employees",
        },
        files={
            "file": (
                "probation.txt",
                b"All new hires complete a 90-day probation period.",
                "text/plain",
            )
        },
    )

    def _raise_offline(_messages):
        raise OllamaUnavailableError("Connection refused")

    monkeypatch.setattr(
        "backend.agents.knowledge_agent.generate_chat_completion",
        _raise_offline,
    )

    chat_resp = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "How long is the probation period?"},
    )
    assert chat_resp.status_code == 200
    body = chat_resp.json()
    assert body["llm_used"] is False
    assert "90-day probation" in body["answer"]
    assert len(body["sources"]) >= 1
