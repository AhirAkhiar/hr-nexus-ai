from collections.abc import Generator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.connection import Base, get_db
from backend.database.models import (
    Attendance,
    Department,
    Employee,
    LeaveBalance,
    LeaveType,
    Payroll,
    User,
    UserRole,
)
from backend.main import app
from backend.services.auth_service import hash_password


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated in-memory SQLite database session for each test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()

    # Seed standard fictional test fixtures
    eng = Department(name="Engineering", description="Engineering Dept")
    fin = Department(name="Finance", description="Finance Dept")
    session.add_all([eng, fin])
    session.flush()

    admin_emp = Employee(
        employee_code="EMP-001",
        name="Admin User",
        email="admin@example.com",
        department_id=eng.id,
        designation="HR Director",
        joining_date=date(2023, 1, 1),
    )
    mgr_emp = Employee(
        employee_code="EMP-002",
        name="Manager User",
        email="manager@example.com",
        department_id=eng.id,
        designation="Engineering Manager",
        joining_date=date(2023, 2, 1),
    )
    session.add_all([admin_emp, mgr_emp])
    session.flush()

    report_emp = Employee(
        employee_code="EMP-003",
        name="Direct Report",
        email="report@example.com",
        department_id=eng.id,
        manager_id=mgr_emp.id,
        designation="Developer",
        joining_date=date(2024, 1, 1),
    )
    other_emp = Employee(
        employee_code="EMP-004",
        name="Finance Peer",
        email="finance@example.com",
        department_id=fin.id,
        manager_id=admin_emp.id,
        designation="Accountant",
        joining_date=date(2024, 3, 1),
    )
    session.add_all([report_emp, other_emp])
    session.flush()

    session.add_all(
        [
            User(
                username="admin",
                password_hash=hash_password("AdminPass123!"),
                role=UserRole.HR_ADMIN.value,
                employee_id=admin_emp.id,
            ),
            User(
                username="manager",
                password_hash=hash_password("ManagerPass123!"),
                role=UserRole.MANAGER.value,
                employee_id=mgr_emp.id,
            ),
            User(
                username="report",
                password_hash=hash_password("ReportPass123!"),
                role=UserRole.EMPLOYEE.value,
                employee_id=report_emp.id,
            ),
            User(
                username="other",
                password_hash=hash_password("OtherPass123!"),
                role=UserRole.EMPLOYEE.value,
                employee_id=other_emp.id,
            ),
        ]
    )
    session.commit()

    # Seed leave types and current-year balances for all fixture employees
    annual = LeaveType(name="Annual Leave", annual_allowance=20)
    sick = LeaveType(name="Sick Leave", annual_allowance=10)
    casual = LeaveType(name="Casual Leave", annual_allowance=6)
    session.add_all([annual, sick, casual])
    session.flush()

    current_year = date.today().year
    for emp in (admin_emp, mgr_emp, report_emp, other_emp):
        for lt in (annual, sick, casual):
            session.add(
                LeaveBalance(
                    employee_id=emp.id,
                    leave_type_id=lt.id,
                    year=current_year,
                    allocated=lt.annual_allowance,
                    used=0,
                )
            )
    session.commit()

    # Seed fictional payroll and attendance records for testing
    current_month = date.today().strftime("%Y-%m")
    for emp in (admin_emp, mgr_emp, report_emp, other_emp):
        base = 5000.0 + emp.id * 500.0
        allow = 400.0
        ded = 600.0
        session.add(
            Payroll(
                employee_id=emp.id,
                month=current_month,
                base_salary=base,
                allowances=allow,
                deductions=ded,
                net_salary=round(base + allow - ded, 2),
            )
        )
        session.add(
            Attendance(
                employee_id=emp.id,
                date=date.today() - timedelta(days=1),
                check_in="09:00",
                check_out="17:30",
                status="present",
            )
        )
    session.commit()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test DB session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    """Authenticate via /api/auth/login and return Authorization headers."""
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
