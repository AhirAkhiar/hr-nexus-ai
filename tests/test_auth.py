from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_login_json_and_me(client: TestClient) -> None:
    headers = login_headers(client, "report", "ReportPass123!")
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    data = me_resp.json()
    assert data["username"] == "report"
    assert data["role"] == "employee"
    assert data["employee"]["employee_code"] == "EMP-003"
    assert "password_hash" not in data


def test_login_oauth2_form(client: TestClient) -> None:
    response = client.post(
        "/api/auth/token",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_rejects_invalid_password(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "WrongPassword!"},
    )
    assert response.status_code == 401


def test_protected_route_requires_token(client: TestClient) -> None:
    response = client.get("/api/employees")
    assert response.status_code == 401
