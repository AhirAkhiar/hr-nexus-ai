from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_payroll_rbac_and_deterministic_calculation(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")

    # Employee sees only their own payroll (employee_id=3)
    emp_resp = client.get("/api/payroll", headers=emp_headers)
    assert emp_resp.status_code == 200
    rows = emp_resp.json()
    assert len(rows) == 1
    assert rows[0]["employee_code"] == "EMP-003"
    assert rows[0]["net_salary"] == rows[0]["base_salary"] + rows[0]["allowances"] - rows[0]["deductions"]

    # Employee cannot query another employee's payroll
    forbidden = client.get("/api/payroll?employee_id=4", headers=emp_headers)
    assert forbidden.status_code == 403

    # Manager cannot create payroll or audit missing payroll
    next_month = (date.today().replace(day=1) + timedelta(days=32)).strftime("%Y-%m")
    assert (
        client.post(
            "/api/payroll",
            headers=mgr_headers,
            json={
                "employee_id": 3,
                "month": next_month,
                "base_salary": 5000.0,
                "allowances": 300.0,
                "deductions": 400.0,
            },
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/payroll/missing?month={next_month}", headers=mgr_headers).status_code
        == 403
    )

    # HR Admin detects all 4 active employees missing payroll for next month
    missing_before = client.get(
        f"/api/payroll/missing?month={next_month}", headers=admin_headers
    )
    assert missing_before.status_code == 200
    assert len(missing_before.json()) == 4

    # HR Admin creates deterministic payroll record for EMP-003
    created = client.post(
        "/api/payroll",
        headers=admin_headers,
        json={
            "employee_id": 3,
            "month": next_month,
            "base_salary": 6200.0,
            "allowances": 450.0,
            "deductions": 850.0,
        },
    )
    assert created.status_code == 201
    assert created.json()["net_salary"] == 5800.0

    missing_after = client.get(
        f"/api/payroll/missing?month={next_month}", headers=admin_headers
    )
    assert len(missing_after.json()) == 3


def test_analytics_rbac_and_pandas_aggregations(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")

    # Employee blocked from company/team analytics
    assert client.get("/api/analytics/overview", headers=emp_headers).status_code == 403

    # Manager gets team-scoped analytics (self + 1 direct report = 2 employees)
    mgr_resp = client.get("/api/analytics/overview", headers=mgr_headers)
    assert mgr_resp.status_code == 200
    mgr_data = mgr_resp.json()
    assert mgr_data["scope"] == "team"
    assert mgr_data["total_employees"] == 2
    assert mgr_data["attendance_rate_pct"] == 100.0

    # HR Admin gets company-scoped analytics (4 employees across 2 departments)
    admin_resp = client.get("/api/analytics/overview", headers=admin_headers)
    assert admin_resp.status_code == 200
    admin_data = admin_resp.json()
    assert admin_data["scope"] == "company"
    assert admin_data["total_employees"] == 4
    dept_counts = {
        d["department"]: d["count"] for d in admin_data["department_distribution"]
    }
    assert dept_counts == {"Engineering": 3, "Finance": 1}


def test_supervisor_routes_employee_payroll_and_analytics_agents(
    client: TestClient,
) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    admin_headers = login_headers(client, "admin", "AdminPass123!")

    # 1. Employee Agent
    emp_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "What is my joining date?"},
    )
    assert emp_chat.status_code == 200
    assert emp_chat.json()["agent_name"] == "employee_agent"
    assert "2024-01-01" in emp_chat.json()["answer"]

    # 2. Payroll Agent (own salary breakdown)
    pay_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "Explain my salary breakdown."},
    )
    assert pay_chat.status_code == 200
    assert pay_chat.json()["agent_name"] == "payroll_agent"
    assert "Net Salary" in pay_chat.json()["answer"]

    # 3. Analytics Agent blocked for employee, allowed for HR Admin
    emp_analytics_chat = client.post(
        "/api/chat",
        headers=emp_headers,
        json={"message": "Show employee distribution."},
    )
    assert emp_analytics_chat.status_code == 200
    assert emp_analytics_chat.json()["agent_name"] == "analytics_agent"
    assert "Access denied" in emp_analytics_chat.json()["answer"]

    admin_analytics_chat = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"message": "How many employees work in Engineering?"},
    )
    assert admin_analytics_chat.status_code == 200
    assert admin_analytics_chat.json()["agent_name"] == "analytics_agent"
    assert "3" in admin_analytics_chat.json()["answer"]
