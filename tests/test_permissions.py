from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_employee_only_sees_own_record(client: TestClient) -> None:
    headers = login_headers(client, "report", "ReportPass123!")

    list_resp = client.get("/api/employees", headers=headers)
    assert list_resp.status_code == 200
    codes = [emp["employee_code"] for emp in list_resp.json()]
    assert codes == ["EMP-003"]

    # Cannot inspect another employee by ID
    forbidden_resp = client.get("/api/employees/4", headers=headers)
    assert forbidden_resp.status_code == 403


def test_manager_sees_self_and_direct_reports_only(client: TestClient) -> None:
    headers = login_headers(client, "manager", "ManagerPass123!")

    list_resp = client.get("/api/employees", headers=headers)
    assert list_resp.status_code == 200
    codes = sorted(emp["employee_code"] for emp in list_resp.json())
    assert codes == ["EMP-002", "EMP-003"]

    # Cannot inspect EMP-004 (Finance Peer not managed by this manager)
    forbidden_resp = client.get("/api/employees/4", headers=headers)
    assert forbidden_resp.status_code == 403


def test_hr_admin_sees_all_and_can_create_employee(client: TestClient) -> None:
    headers = login_headers(client, "admin", "AdminPass123!")

    list_resp = client.get("/api/employees", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 4

    create_resp = client.post(
        "/api/employees",
        headers=headers,
        json={
            "employee_code": "EMP-005",
            "name": "New Hire",
            "email": "newhire@example.com",
            "department_id": 1,
            "designation": "QA Engineer",
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["employee_code"] == "EMP-005"


def test_non_admin_cannot_create_employee_or_view_audit_logs(
    client: TestClient,
) -> None:
    for username, password in [
        ("report", "ReportPass123!"),
        ("manager", "ManagerPass123!"),
    ]:
        headers = login_headers(client, username, password)
        create_resp = client.post(
            "/api/employees",
            headers=headers,
            json={
                "employee_code": "EMP-999",
                "name": "Unauthorized",
                "email": "unauth@example.com",
            },
        )
        assert create_resp.status_code == 403

        audit_resp = client.get("/api/auth/audit-logs", headers=headers)
        assert audit_resp.status_code == 403
