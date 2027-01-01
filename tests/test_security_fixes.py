"""Regression tests for the security and access fixes listed in CHANGELOG.md."""

from datetime import date, timedelta
from pathlib import Path
import re

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from backend.agents.payroll_agent import handle_payroll_query
from backend.core.config import INSECURE_SECRET_KEYS, Settings
from backend.database.connection import Base
from backend.database.models import (
    Application,
    Candidate,
    Employee,
    Job,
    LeaveRequest,
    User,
    UserRole,
)
from backend.services.auth_service import create_access_token, hash_password
from tests.conftest import login_headers

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "scripts" / "supabase_schema.sql"


# --- Production secret key -------------------------------------------------


@pytest.mark.parametrize("secret", [*sorted(INSECURE_SECRET_KEYS), "", "too-short"])
@pytest.mark.parametrize("environment", ["production", "Production", "prod"])
def test_production_rejects_insecure_secret(environment: str, secret: str) -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT=environment, SECRET_KEY=secret)


def test_strong_production_and_default_development_secrets_are_accepted() -> None:
    Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY="x7Kq" * 12)
    Settings(
        _env_file=None,
        ENVIRONMENT="development",
        SECRET_KEY="dev-insecure-secret-key-change-me",
    )


# --- Row Level Security ----------------------------------------------------


def test_schema_enables_rls_on_every_model_table() -> None:
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    secured = set(re.findall(r"ALTER TABLE (\w+) ENABLE ROW LEVEL SECURITY;", sql))
    assert secured == set(Base.metadata.tables)


# --- Managers without an employee profile ----------------------------------


@pytest.fixture()
def unlinked_manager(client: TestClient, db_session: Session) -> dict[str, str]:
    db_session.add(
        User(
            username="unlinked",
            password_hash=hash_password("UnlinkedPass123!"),
            role=UserRole.MANAGER.value,
        )
    )
    db_session.commit()
    return login_headers(client, "unlinked", "UnlinkedPass123!")


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_unlinked_manager_cannot_decide_unassigned_leave(
    client: TestClient,
    db_session: Session,
    unlinked_manager: dict[str, str],
    decision: str,
) -> None:
    employee = db_session.query(Employee).filter_by(employee_code="EMP-002").one()
    assert employee.manager_id is None
    day = date.today() + timedelta(days=7)
    leave = LeaveRequest(
        employee_id=employee.id,
        leave_type_id=1,
        start_date=day,
        end_date=day,
        days_requested=1,
    )
    db_session.add(leave)
    db_session.commit()

    resp = client.post(
        f"/api/leave/requests/{leave.id}/{decision}", headers=unlinked_manager, json={}
    )
    assert resp.status_code == 403
    db_session.refresh(leave)
    assert leave.status == "pending"


def test_unlinked_manager_cannot_reach_unassigned_recruitment(
    client: TestClient, db_session: Session, unlinked_manager: dict[str, str]
) -> None:
    job = Job(title="Unassigned Role")
    candidate = Candidate(name="Test Candidate", email="candidate@example.com")
    db_session.add_all([job, candidate])
    db_session.flush()
    application = Application(candidate_id=candidate.id, job_id=job.id)
    db_session.add(application)
    db_session.commit()

    for path in ("jobs", "applications", "interviews"):
        listed = client.get(f"/api/recruitment/{path}", headers=unlinked_manager)
        assert listed.status_code == 200
        assert listed.json() == []

    update = client.patch(
        f"/api/recruitment/applications/{application.id}/status",
        headers=unlinked_manager,
        json={"status": "rejected"},
    )
    assert update.status_code == 403
    create = client.post(
        "/api/recruitment/jobs", headers=unlinked_manager, json={"title": "New Role"}
    )
    assert create.status_code == 403

    overview = client.get("/api/analytics/overview", headers=unlinked_manager).json()
    assert overview["open_positions"] == 0
    assert overview["active_applications"] == 0


# --- Session revocation and offboarding ------------------------------------


def _user_id(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/api/auth/me", headers=headers).json()["id"]


def test_admin_password_reset_revokes_existing_tokens(client: TestClient) -> None:
    admin = login_headers(client, "admin", "AdminPass123!")
    report = login_headers(client, "report", "ReportPass123!")
    reset = client.patch(
        f"/api/auth/users/{_user_id(client, report)}",
        headers=admin,
        json={"password": "ResetPass123!"},
    )
    assert reset.status_code == 200
    assert client.get("/api/auth/me", headers=report).status_code == 401
    assert client.get("/api/auth/me", headers=admin).status_code == 200


def test_self_password_change_revokes_old_token_and_returns_new_one(
    client: TestClient,
) -> None:
    old = login_headers(client, "report", "ReportPass123!")
    changed = client.post(
        "/api/auth/change-password",
        headers=old,
        json={"current_password": "ReportPass123!", "new_password": "ChangedPass1!"},
    )
    assert changed.status_code == 200
    new = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=old).status_code == 401
    assert client.get("/api/auth/me", headers=new).status_code == 200


def test_token_without_password_fingerprint_is_rejected(client: TestClient) -> None:
    token = create_access_token({"sub": "admin", "role": "hr_admin"})
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


@pytest.mark.parametrize(
    ("employee_status", "has_access"),
    [("inactive", False), ("Terminated", False), ("on_leave", True), ("active", True)],
)
def test_employee_status_controls_access(
    client: TestClient, employee_status: str, has_access: bool
) -> None:
    admin = login_headers(client, "admin", "AdminPass123!")
    report = login_headers(client, "report", "ReportPass123!")
    employee_id = client.get("/api/auth/me", headers=report).json()["employee_id"]
    updated = client.patch(
        f"/api/employees/{employee_id}", headers=admin, json={"status": employee_status}
    )
    assert updated.status_code == 200

    session = client.get("/api/auth/me", headers=report)
    login = client.post(
        "/api/auth/login", json={"username": "report", "password": "ReportPass123!"}
    )
    assert session.status_code == (200 if has_access else 403)
    assert login.status_code == (200 if has_access else 401)


def test_admin_cannot_offboard_self(client: TestClient) -> None:
    admin = login_headers(client, "admin", "AdminPass123!")
    employee_id = client.get("/api/auth/me", headers=admin).json()["employee_id"]
    resp = client.patch(
        f"/api/employees/{employee_id}", headers=admin, json={"status": "inactive"}
    )
    assert resp.status_code == 400
    assert client.get("/api/auth/me", headers=admin).status_code == 200


# --- Payroll assistant scope -----------------------------------------------


@pytest.mark.parametrize(
    "question",
    [
        "What are my allowances?",
        "Explain my allowances and deductions.",
        "Show all my payslips",
    ],
)
def test_personal_payroll_questions_are_answered(
    db_session: Session, question: str
) -> None:
    user = db_session.query(User).filter_by(username="report").one()
    answer = handle_payroll_query(db_session, user, question).answer
    assert "Salary Breakdown for Direct Report" in answer


@pytest.mark.parametrize(
    "question", ["Show all salaries", "What does everyone earn in salary?"]
)
def test_group_payroll_questions_stay_denied_for_employees(
    db_session: Session, question: str
) -> None:
    user = db_session.query(User).filter_by(username="report").one()
    answer = handle_payroll_query(db_session, user, question).answer
    assert answer.startswith("Access denied")
