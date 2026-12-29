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


def test_list_users_rbac(client: TestClient) -> None:
    admin_headers = login_headers(client, "admin", "AdminPass123!")
    resp = client.get("/api/auth/users", headers=admin_headers)
    assert resp.status_code == 200
    users = resp.json()
    assert len(users) >= 3
    assert all("password_hash" not in u for u in users)

    report_headers = login_headers(client, "report", "ReportPass123!")
    assert client.get("/api/auth/users", headers=report_headers).status_code == 403


def test_admin_reset_user_password_and_rbac(client: TestClient) -> None:
    admin_headers = login_headers(client, "admin", "AdminPass123!")
    report_headers = login_headers(client, "report", "ReportPass123!")

    users = client.get("/api/auth/users", headers=admin_headers).json()
    report_user = next(u for u in users if u["username"] == "report")

    # Non-admin denied
    denied = client.patch(
        f"/api/auth/users/{report_user['id']}",
        headers=report_headers,
        json={"password": "NewPassword123!"},
    )
    assert denied.status_code == 403

    # HR Admin resets password
    updated = client.patch(
        f"/api/auth/users/{report_user['id']}",
        headers=admin_headers,
        json={"password": "NewPassword123!"},
    )
    assert updated.status_code == 200

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/auth/login",
        json={"username": "report", "password": "ReportPass123!"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/auth/login",
        json={"username": "report", "password": "NewPassword123!"},
    )
    assert new_login.status_code == 200


def test_self_service_change_password(client: TestClient) -> None:
    report_headers = login_headers(client, "report", "ReportPass123!")

    wrong = client.post(
        "/api/auth/change-password",
        headers=report_headers,
        json={"current_password": "WrongPassword!", "new_password": "UpdatedPass99!"},
    )
    assert wrong.status_code == 400

    same = client.post(
        "/api/auth/change-password",
        headers=report_headers,
        json={"current_password": "ReportPass123!", "new_password": "ReportPass123!"},
    )
    assert same.status_code == 400

    ok = client.post(
        "/api/auth/change-password",
        headers=report_headers,
        json={"current_password": "ReportPass123!", "new_password": "UpdatedPass99!"},
    )
    assert ok.status_code == 200

    assert (
        client.post(
            "/api/auth/login",
            json={"username": "report", "password": "UpdatedPass99!"},
        ).status_code
        == 200
    )
