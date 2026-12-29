from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import login_headers
from tests.test_rag import _make_test_collection


def test_attendance_check_in_out_and_rbac(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    other_headers = login_headers(client, "other", "OtherPass123!")

    # Cannot check out before checking in
    assert client.post("/api/attendance/check-out", headers=emp_headers).status_code == 404

    # Check in as remote
    ci = client.post(
        "/api/attendance/check-in",
        headers=emp_headers,
        json={"status": "remote"},
    )
    assert ci.status_code == 201
    assert ci.json()["status"] == "remote"
    assert ci.json()["check_in"] is not None

    # Duplicate check-in blocked
    assert (
        client.post(
            "/api/attendance/check-in",
            headers=emp_headers,
            json={"status": "present"},
        ).status_code
        == 409
    )

    # Check out succeeds, duplicate check-out blocked
    co = client.post("/api/attendance/check-out", headers=emp_headers)
    assert co.status_code == 200
    assert co.json()["check_out"] is not None
    assert client.post("/api/attendance/check-out", headers=emp_headers).status_code == 409

    # Manager sees self + direct report (report=EMP-003); unrelated employee (other=EMP-004) cannot see report's new row
    other_logs = client.get("/api/attendance", headers=other_headers).json()
    assert all(row["employee_id"] == 4 for row in other_logs)

    mgr_logs = client.get("/api/attendance", headers=mgr_headers).json()
    assert any(row["employee_id"] == 3 and row["status"] == "remote" for row in mgr_logs)


def test_notifications_on_leave_workflow_and_isolation(client: TestClient) -> None:
    emp_headers = login_headers(client, "report", "ReportPass123!")
    mgr_headers = login_headers(client, "manager", "ManagerPass123!")
    other_headers = login_headers(client, "other", "OtherPass123!")
    year = date.today().year

    # Submit leave request -> manager receives unread notification
    created = client.post(
        "/api/leave/requests",
        headers=emp_headers,
        json={
            "leave_type_id": 1,
            "start_date": f"{year}-12-21",
            "end_date": f"{year}-12-22",
            "reason": "Family event",
        },
    )
    assert created.status_code == 201
    req_id = created.json()["id"]

    mgr_unread = client.get("/api/notifications/unread-count", headers=mgr_headers).json()
    assert mgr_unread["unread_count"] == 1

    mgr_notifs = client.get("/api/notifications", headers=mgr_headers).json()
    assert len(mgr_notifs) == 1
    notif_id = mgr_notifs[0]["id"]

    # Another employee cannot mark manager's notification as read
    assert (
        client.post(f"/api/notifications/{notif_id}/read", headers=other_headers).status_code
        == 403
    )

    # Manager marks notification read
    assert (
        client.post(f"/api/notifications/{notif_id}/read", headers=mgr_headers).status_code
        == 200
    )
    assert (
        client.get("/api/notifications/unread-count", headers=mgr_headers).json()["unread_count"]
        == 0
    )

    # Manager approves -> employee receives notification
    approved = client.post(
        f"/api/leave/requests/{req_id}/approve",
        headers=mgr_headers,
        json={"notes": "Enjoy"},
    )
    assert approved.status_code == 200

    emp_notifs = client.get("/api/notifications", headers=emp_headers).json()
    assert len(emp_notifs) == 1
    assert "Approved" in emp_notifs[0]["title"]

    marked = client.post("/api/notifications/read-all", headers=emp_headers).json()
    assert marked["marked_read"] == 1


def test_document_delete_removes_disk_file_and_size_limit(
    client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    collection = _make_test_collection("phase2_docs_test")
    monkeypatch.setattr("backend.rag.ingestion.get_policy_collection", lambda: collection)
    monkeypatch.setattr("backend.rag.retrieval.get_policy_collection", lambda: collection)

    upload_dir = tmp_path / "uploads" / "policies"
    seed_dir = tmp_path / "seed_policies"
    from backend.services import document_service

    monkeypatch.setattr(
        document_service,
        "get_settings",
        lambda: type(
            "SettingsProxy",
            (),
            {
                "HR_POLICIES_DIR": str(seed_dir),
                "UPLOAD_POLICIES_DIR": str(upload_dir),
                "MAX_UPLOAD_SIZE_MB": 1,
            },
        )(),
    )

    admin_headers = login_headers(client, "admin", "AdminPass123!")

    # Oversized upload (> 1 MB) rejected with 413
    oversized = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={"title": "Too Big", "category": "policy", "access_level": "all_employees"},
        files={"file": ("big.txt", b"a" * (1024 * 1024 + 10), "text/plain")},
    )
    assert oversized.status_code == 413

    # Valid upload saved in separate upload_dir
    uploaded = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={"title": "Temp Policy", "category": "policy", "access_level": "all_employees"},
        files={"file": ("temp.txt", b"Temporary policy content for deletion test.", "text/plain")},
    )
    assert uploaded.status_code == 201
    doc_data = uploaded.json()
    saved_path = Path(doc_data["file_path"])
    assert saved_path.exists()
    assert saved_path.parent == upload_dir

    # Deleting document removes DB record AND physical file
    del_resp = client.delete(f"/api/documents/{doc_data['id']}", headers=admin_headers)
    assert del_resp.status_code == 204
    assert not saved_path.exists()


def test_employees_pagination(client: TestClient) -> None:
    admin_headers = login_headers(client, "admin", "AdminPass123!")
    page1 = client.get("/api/employees?limit=2&offset=0", headers=admin_headers).json()
    page2 = client.get("/api/employees?limit=2&offset=2", headers=admin_headers).json()
    assert len(page1) == 2
    assert len(page2) == 2
    assert page1[0]["employee_code"] != page2[0]["employee_code"]
