from datetime import date

from fastapi.testclient import TestClient

from tests.conftest import login_headers
from tests.test_rag import _make_test_collection


def test_leave_balances_and_rbac(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    resp = client.get("/api/leave/balances", headers=emp_headers)
    assert resp.status_code == 200
    balances = resp.json()
    assert len(balances) == 3
    annual = next(b for b in balances if b["leave_type_name"] == "Annual Leave")
    assert annual["allocated"] == 20
    assert annual["remaining"] == 20

    # Employee cannot view another employee's leave balance
    forbidden = client.get("/api/leave/balances?employee_id=4", headers=emp_headers)
    assert forbidden.status_code == 403


def test_leave_validation_and_approval_workflow(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")
    other_headers = login_headers(client, "other", "OtherPass123!")

    year = date.today().year
    # 1. Invalid date range (end before start)
    bad_dates = client.post(
        "/api/leave/requests",
        headers=emp_headers,
        json={
            "leave_type_id": 1,
            "start_date": f"{year}-12-23",
            "end_date": f"{year}-12-21",
        },
    )
    assert bad_dates.status_code == 400

    # 2. Weekend-only range rejected (2026-12-12 is Saturday, 2026-12-13 is Sunday)
    weekend = client.post(
        "/api/leave/requests",
        headers=emp_headers,
        json={
            "leave_type_id": 1,
            "start_date": "2026-12-12",
            "end_date": "2026-12-13",
        },
    )
    assert weekend.status_code == 400

    # 3. Valid weekday request (2026-12-21 Mon to 2026-12-23 Wed = 3 working days)
    created = client.post(
        "/api/leave/requests",
        headers=emp_headers,
        json={
            "leave_type_id": 1,
            "start_date": f"{year}-12-21",
            "end_date": f"{year}-12-23",
            "reason": "Year-end travel",
        },
    )
    assert created.status_code == 201
    req_data = created.json()
    assert req_data["status"] == "pending"
    assert req_data["days_requested"] == 3
    req_id = req_data["id"]

    # 4. Overlapping request blocked
    overlap = client.post(
        "/api/leave/requests",
        headers=emp_headers,
        json={
            "leave_type_id": 1,
            "start_date": f"{year}-12-22",
            "end_date": f"{year}-12-24",
        },
    )
    assert overlap.status_code == 409

    # 5. Employee cannot approve own request
    self_approve = client.post(
        f"/api/leave/requests/{req_id}/approve",
        headers=emp_headers,
        json={"notes": "Self-approving"},
    )
    assert self_approve.status_code == 403

    # 6. Another employee cannot approve
    other_approve = client.post(
        f"/api/leave/requests/{req_id}/approve",
        headers=other_headers,
    )
    assert other_approve.status_code == 403

    # 7. Authorized manager approves -> status becomes approved and balance deducted
    approved = client.post(
        f"/api/leave/requests/{req_id}/approve",
        headers=mgr_headers,
        json={"notes": "Approved by manager"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    balances_after = client.get("/api/leave/balances", headers=emp_headers).json()
    annual_after = next(
        b for b in balances_after if b["leave_type_name"] == "Annual Leave"
    )
    assert annual_after["used"] == 3
    assert annual_after["remaining"] == 17

    # 8. Re-deciding an already approved request fails
    re_decide = client.post(
        f"/api/leave/requests/{req_id}/reject",
        headers=admin_headers,
    )
    assert re_decide.status_code == 409


def test_manager_cannot_approve_self_or_unrelated_team(client: TestClient) -> None:
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    other_headers = login_headers(client, "other", "OtherPass123!")
    year = date.today().year

    # Manager submits own leave request
    mgr_req = client.post(
        "/api/leave/requests",
        headers=mgr_headers,
        json={
            "leave_type_id": 1,
            "start_date": f"{year}-12-14",
            "end_date": f"{year}-12-15",
        },
    )
    assert mgr_req.status_code == 201
    mgr_req_id = mgr_req.json()["id"]

    # Manager cannot self-approve
    self_approve = client.post(
        f"/api/leave/requests/{mgr_req_id}/approve",
        headers=mgr_headers,
    )
    assert self_approve.status_code == 403

    # Unrelated employee (EMP-004, reports to Admin) submits request -> Manager cannot approve
    other_req = client.post(
        "/api/leave/requests",
        headers=other_headers,
        json={
            "leave_type_id": 3,
            "start_date": f"{year}-12-16",
            "end_date": f"{year}-12-17",
        },
    )
    assert other_req.status_code == 201
    other_req_id = other_req.json()["id"]

    unauth_mgr = client.post(
        f"/api/leave/requests/{other_req_id}/approve",
        headers=mgr_headers,
    )
    assert unauth_mgr.status_code == 403


def test_supervisor_routes_leave_vs_policy_queries(
    client: TestClient, tmp_path, monkeypatch
) -> None:
    collection = _make_test_collection("supervisor_routing_test")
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
    monkeypatch.setattr(
        "backend.agents.knowledge_agent.generate_chat_completion",
        lambda _msgs: "Policy says full-time employees get 20 days of annual leave.",
    )

    admin_headers = login_headers(client, "admin", "AdminPass123!")
    emp_headers = login_headers(client, "report", "ReportPass123!")

    client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "title": "Leave Policy",
            "category": "leave",
            "access_level": "all_employees",
        },
        files={
            "file": (
                "leave.txt",
                b"Full-time employees receive 20 days of annual leave.",
                "text/plain",
            )
        },
    )

    # Personal leave balance -> leave_agent
    bal_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "How many leaves do I have?"},
    )
    assert bal_chat.status_code == 200
    assert bal_chat.json()["agent_name"] == "leave_agent"
    assert "20 day(s) remaining" in bal_chat.json()["answer"]

    # Policy question -> knowledge_agent
    pol_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "What is the annual leave policy?"},
    )
    assert pol_chat.status_code == 200
    assert pol_chat.json()["agent_name"] == "knowledge_agent"

    # Leave submission via chat -> creates pending request via leave_agent
    year = date.today().year
    apply_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={
            "message": f"Apply for casual leave from {year}-12-28 to {year}-12-29"
        },
    )
    assert apply_chat.status_code == 200
    assert apply_chat.json()["agent_name"] == "leave_agent"
    assert "pending" in apply_chat.json()["answer"].lower()
