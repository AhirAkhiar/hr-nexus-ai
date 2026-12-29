"""Seed the database with fictional departments, employees, and demo users."""

from datetime import date, timedelta
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database.connection import SessionLocal, init_db
from backend.database.models import (
    Application,
    Attendance,
    Candidate,
    Department,
    DocumentAccessLevel,
    Employee,
    HRDocument,
    Job,
    LeaveBalance,
    LeaveType,
    Payroll,
    User,
    UserRole,
)
from backend.rag.ingestion import extract_text_from_file, ingest_document
from backend.services.auth_service import hash_password
from backend.services.recruitment_service import (
    extract_skills_from_text,
    generate_candidate_screening,
)


def seed() -> None:
    """Insert fictional demo departments, employees, and accounts idempotently."""
    init_db()
    db = SessionLocal()
    try:
        if db.query(User).first() is not None:
            print("Database already contains users. Skipping user seed.")
            seed_leave_data(db)
            seed_recruitment_data(db)
            seed_payroll_and_attendance(db)
            seed_policies(db)
            return

        eng = Department(name="Engineering", description="Software and AI Systems")
        hr = Department(name="Human Resources", description="People Operations")
        fin = Department(name="Finance", description="Accounting and Payroll")
        db.add_all([eng, hr, fin])
        db.flush()

        hr_admin_emp = Employee(
            employee_code="EMP-1001",
            name="Amina Rahman",
            email="amina.rahman@hrnexus.demo",
            phone="+1-555-0101",
            department_id=hr.id,
            designation="HR Director",
            joining_date=date(2023, 1, 15),
            status="active",
        )
        eng_mgr_emp = Employee(
            employee_code="EMP-1002",
            name="Marcus Chen",
            email="marcus.chen@hrnexus.demo",
            phone="+1-555-0102",
            department_id=eng.id,
            designation="Engineering Manager",
            joining_date=date(2023, 4, 10),
            status="active",
        )
        db.add_all([hr_admin_emp, eng_mgr_emp])
        db.flush()

        eng_emp_1 = Employee(
            employee_code="EMP-1003",
            name="Sofia Patel",
            email="sofia.patel@hrnexus.demo",
            phone="+1-555-0103",
            department_id=eng.id,
            manager_id=eng_mgr_emp.id,
            designation="Backend Engineer",
            joining_date=date(2024, 2, 1),
            status="active",
        )
        fin_emp = Employee(
            employee_code="EMP-1004",
            name="Daniel Brooks",
            email="daniel.brooks@hrnexus.demo",
            phone="+1-555-0104",
            department_id=fin.id,
            manager_id=hr_admin_emp.id,
            designation="Payroll Specialist",
            joining_date=date(2024, 6, 12),
            status="active",
        )
        db.add_all([eng_emp_1, fin_emp])
        db.flush()

        demo_users = [
            User(
                username="hr_admin",
                password_hash=hash_password("AdminPass123!"),
                role=UserRole.HR_ADMIN.value,
                employee_id=hr_admin_emp.id,
                is_active=True,
            ),
            User(
                username="eng_manager",
                password_hash=hash_password("ManagerPass123!"),
                role=UserRole.MANAGER.value,
                employee_id=eng_mgr_emp.id,
                is_active=True,
            ),
            User(
                username="sofia_dev",
                password_hash=hash_password("EmployeePass123!"),
                role=UserRole.EMPLOYEE.value,
                employee_id=eng_emp_1.id,
                is_active=True,
            ),
            User(
                username="daniel_fin",
                password_hash=hash_password("EmployeePass123!"),
                role=UserRole.EMPLOYEE.value,
                employee_id=fin_emp.id,
                is_active=True,
            ),
        ]
        db.add_all(demo_users)
        db.commit()
        print("Seeded fictional departments, employees, and demo users successfully.")

        seed_leave_data(db)
        seed_recruitment_data(db)
        seed_payroll_and_attendance(db)
        seed_policies(db)
    finally:
        db.close()


def seed_leave_data(db) -> None:
    """Seed standard leave types and current-year balances idempotently."""
    starter_types = [
        ("Annual Leave", 20),
        ("Sick Leave", 10),
        ("Casual Leave", 6),
    ]
    leave_types: list[LeaveType] = []
    for name, allowance in starter_types:
        lt = db.query(LeaveType).filter(LeaveType.name == name).first()
        if lt is None:
            lt = LeaveType(name=name, annual_allowance=allowance)
            db.add(lt)
            db.flush()
        leave_types.append(lt)

    current_year = date.today().year
    employees = db.query(Employee).all()
    created_balances = 0
    for emp in employees:
        for lt in leave_types:
            existing = (
                db.query(LeaveBalance)
                .filter(
                    LeaveBalance.employee_id == emp.id,
                    LeaveBalance.leave_type_id == lt.id,
                    LeaveBalance.year == current_year,
                )
                .first()
            )
            if existing is None:
                db.add(
                    LeaveBalance(
                        employee_id=emp.id,
                        leave_type_id=lt.id,
                        year=current_year,
                        allocated=lt.annual_allowance,
                        used=0,
                    )
                )
                created_balances += 1

    db.commit()
    print(
        f"Leave data ready ({len(leave_types)} leave types, {created_balances} new balance rows for {current_year})."
    )


def seed_recruitment_data(db) -> None:
    """Seed fictional recruitment jobs and demo candidate applications idempotently."""
    if db.query(Job).first() is not None:
        print("Recruitment jobs already seeded. Skipping.")
        return

    eng_dept = db.query(Department).filter(Department.name == "Engineering").first()
    hr_dept = db.query(Department).filter(Department.name == "Human Resources").first()
    eng_mgr = db.query(Employee).filter(Employee.employee_code == "EMP-1002").first()
    hr_dir = db.query(Employee).filter(Employee.employee_code == "EMP-1001").first()

    py_job = Job(
        title="Backend Python Engineer",
        department_id=eng_dept.id if eng_dept else None,
        hiring_manager_id=eng_mgr.id if eng_mgr else None,
        description="Build FastAPI services and AI agent workflows.",
        requirements="Python, FastAPI, PostgreSQL, SQLAlchemy, Docker",
        status="open",
    )
    hr_job = Job(
        title="People Operations Specialist",
        department_id=hr_dept.id if hr_dept else None,
        hiring_manager_id=hr_dir.id if hr_dir else None,
        description="Support employee onboarding, HRIS, and payroll operations.",
        requirements="HRIS, Payroll, Recruitment, SQL",
        status="open",
    )
    db.add_all([py_job, hr_job])
    db.flush()

    demo_entries = [
        (
            "Demo Candidate A",
            "candidate.a@example.com",
            "+1-555-0201",
            ROOT_DIR / "data" / "demo_cvs" / "demo_candidate_a.txt",
            py_job,
        ),
        (
            "Demo Candidate B",
            "candidate.b@example.com",
            "+1-555-0202",
            ROOT_DIR / "data" / "demo_cvs" / "demo_candidate_b.txt",
            hr_job,
        ),
    ]

    for name, email, phone, cv_path, job in demo_entries:
        if not cv_path.exists():
            continue
        cv_text = extract_text_from_file(cv_path)
        skills = extract_skills_from_text(cv_text, job.requirements)
        summary, questions = generate_candidate_screening(
            candidate_name=name, job=job, cv_text=cv_text, skills=skills
        )
        cand = Candidate(
            name=name,
            email=email,
            phone=phone,
            resume_path=str(cv_path),
            extracted_skills=json.dumps(skills),
        )
        db.add(cand)
        db.flush()
        db.add(
            Application(
                candidate_id=cand.id,
                job_id=job.id,
                status="received",
                ai_summary=summary,
                suggested_questions=json.dumps(questions),
            )
        )

    db.commit()
    print("Seeded demo recruitment positions and candidate applications.")


def seed_payroll_and_attendance(db) -> None:
    """Seed fictional payroll and attendance records idempotently."""
    employees = db.query(Employee).all()
    if not employees:
        return

    current_month = date.today().strftime("%Y-%m")
    if db.query(Payroll).first() is None:
        base_map = {
            "EMP-1001": (7500.0, 800.0, 1200.0),
            "EMP-1002": (7000.0, 600.0, 1100.0),
            "EMP-1003": (5200.0, 400.0, 750.0),
            "EMP-1004": (4800.0, 350.0, 650.0),
        }
        for emp in employees:
            base, allow, ded = base_map.get(emp.employee_code, (4500.0, 300.0, 600.0))
            db.add(
                Payroll(
                    employee_id=emp.id,
                    month=current_month,
                    base_salary=base,
                    allowances=allow,
                    deductions=ded,
                    net_salary=round(base + allow - ded, 2),
                    notes="Fictional portfolio payroll record",
                )
            )
        db.commit()
        print(f"Seeded fictional payroll records for {current_month}.")
    else:
        print("Payroll records already seeded. Skipping.")

    if db.query(Attendance).first() is None:
        today = date.today()
        statuses = ["present", "remote", "present", "present", "remote"]
        for emp in employees:
            for offset in range(1, 6):
                att_date = today - timedelta(days=offset)
                db.add(
                    Attendance(
                        employee_id=emp.id,
                        date=att_date,
                        check_in="09:00",
                        check_out="17:30",
                        status=statuses[(emp.id + offset) % len(statuses)],
                    )
                )
        db.commit()
        print("Seeded fictional attendance logs.")
    else:
        print("Attendance logs already seeded. Skipping.")


def seed_policies(db) -> None:
    """Index starter fictional HR policy files into ChromaDB idempotently."""
    if db.query(HRDocument).first() is not None:
        print("HR documents already seeded. Skipping policy ingestion.")
        return

    admin_user = db.query(User).filter(User.username == "hr_admin").first()
    uploader_id = admin_user.id if admin_user else None

    starter_docs = [
        (
            "Leave & Time Off Policy",
            "leave",
            ROOT_DIR / "data" / "hr_policies" / "leave_policy.txt",
            DocumentAccessLevel.ALL_EMPLOYEES.value,
        ),
        (
            "Probation, Onboarding & Benefits Policy",
            "onboarding",
            ROOT_DIR / "data" / "hr_policies" / "onboarding_and_benefits.txt",
            DocumentAccessLevel.ALL_EMPLOYEES.value,
        ),
        (
            "Internal Compensation Review Guidelines",
            "compensation",
            ROOT_DIR / "data" / "hr_policies" / "hr_compensation_guidelines.txt",
            DocumentAccessLevel.HR_ONLY.value,
        ),
    ]

    for title, category, path, access_level in starter_docs:
        if not path.exists():
            continue
        doc = HRDocument(
            title=title,
            category=category,
            file_path=str(path),
            access_level=access_level,
            uploaded_by=uploader_id,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        chunks = ingest_document(db, doc)
        print(f"Indexed policy '{title}' ({access_level}, {chunks} chunks).")


if __name__ == "__main__":
    seed()
