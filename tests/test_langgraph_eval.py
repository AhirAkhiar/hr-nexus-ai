from fastapi.testclient import TestClient

from backend.agents.supervisor import hr_supervisor_graph
from scripts.run_evaluation import run_evaluation
from tests.conftest import login_headers


def test_langgraph_supervisor_compiled_and_records_agent_runs(
    client: TestClient,
) -> None:
    nodes = set(hr_supervisor_graph.nodes.keys())
    for expected_node in (
        "supervisor",
        "knowledge_agent",
        "leave_agent",
        "recruitment_agent",
        "payroll_agent",
        "analytics_agent",
        "employee_agent",
    ):
        assert expected_node in nodes

    emp_headers = login_headers(client, "report", "ReportPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")

    chat_resp = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "What is my joining date?"},
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["agent_name"] == "employee_agent"

    # Regular employee cannot inspect agent telemetry
    assert client.get("/api/chat/agent-runs", headers=emp_headers).status_code == 403

    # HR Admin sees recorded LangGraph AgentRun telemetry
    runs_resp = client.get("/api/chat/agent-runs", headers=admin_headers)
    assert runs_resp.status_code == 200
    runs = runs_resp.json()
    assert len(runs) >= 1
    assert runs[0]["selected_agent"] == "employee_agent"


def test_sixty_scenario_evaluation_suite() -> None:
    report = run_evaluation()
    assert report["total_scenarios"] == 60
    assert report["total_passed"] == 60
    assert report["failures"] == []
