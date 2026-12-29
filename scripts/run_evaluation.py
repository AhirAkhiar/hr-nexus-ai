"""Reproducible 60-scenario evaluation harness for HR Nexus AI (Section 12)."""

import argparse
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any

from chromadb import EphemeralClient
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.agents.supervisor import classify_intent
from backend.database.connection import Base, get_db
from backend.database.models import (
    Attendance,
    Department,
    DocumentAccessLevel,
    Employee,
    HRDocument,
    LeaveBalance,
    LeaveType,
    Payroll,
    User,
    UserRole,
)
from backend.main import app
from backend.rag.ingestion import ingest_document
from backend.rag.retrieval import retrieve_authorized_chunks
from backend.services.auth_service import hash_password
from backend.services.payroll_service import calculate_net_salary
from backend.services.recruitment_service import extract_skills_from_text


class EvalEmbeddingFunction(EmbeddingFunction[Documents]):
    """Deterministic keyword embedding for reproducible offline RAG evaluation."""

    TERMS = [
        "annual",
        "leave",
        "carry",
        "sick",
        "medical",
        "casual",
        "probation",
        "90",
        "onboarding",
        "buddy",
        "benefits",
        "health",
        "stipend",
        "compensation",
        "merit",
        "salary",
        "cap",
        "director",
        "off-cycle",
        "policy",
    ]

    def __init__(self) -> None:
        pass

    @staticmethod
    def name() -> str:
        return "eval_keyword_embedding"

    def __call__(self, input: Documents) -> Embeddings:
        vectors: Embeddings = []
        for text in input:
            lowered = text.lower()
            vec = [float(lowered.count(term)) for term in self.TERMS]
            if sum(vec) == 0.0:
                vec[0] = 0.01
            vectors.append(vec)
        return vectors


def _setup_isolated_env(*, use_semantic_embeddings: bool = False):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    eng = Department(name="Engineering", description="Engineering")
    fin = Department(name="Finance", description="Finance")
    db.add_all([eng, fin])
    db.flush()

    admin_emp = Employee(
        employee_code="EMP-001",
        name="Admin",
        email="admin@example.com",
        department_id=eng.id,
        joining_date=date(2023, 1, 1),
    )
    mgr_emp = Employee(
        employee_code="EMP-002",
        name="Manager",
        email="manager@example.com",
        department_id=eng.id,
        joining_date=date(2023, 2, 1),
    )
    db.add_all([admin_emp, mgr_emp])
    db.flush()

    report_emp = Employee(
        employee_code="EMP-003",
        name="Report",
        email="report@example.com",
        department_id=eng.id,
        manager_id=mgr_emp.id,
        joining_date=date(2024, 1, 1),
    )
    other_emp = Employee(
        employee_code="EMP-004",
        name="Other",
        email="other@example.com",
        department_id=fin.id,
        manager_id=admin_emp.id,
        joining_date=date(2024, 3, 1),
    )
    db.add_all([report_emp, other_emp])
    db.flush()

    db.add_all(
        [
            User(username="admin", password_hash=hash_password("AdminPass123!"), role=UserRole.HR_ADMIN.value, employee_id=admin_emp.id),
            User(username="manager", password_hash=hash_password("ManagerPass123!"), role=UserRole.MANAGER.value, employee_id=mgr_emp.id),
            User(username="report", password_hash=hash_password("ReportPass123!"), role=UserRole.EMPLOYEE.value, employee_id=report_emp.id),
            User(username="other", password_hash=hash_password("OtherPass123!"), role=UserRole.EMPLOYEE.value, employee_id=other_emp.id),
        ]
    )

    annual = LeaveType(name="Annual Leave", annual_allowance=20)
    sick = LeaveType(name="Sick Leave", annual_allowance=10)
    casual = LeaveType(name="Casual Leave", annual_allowance=6)
    db.add_all([annual, sick, casual])
    db.flush()

    year = date.today().year
    month = date.today().strftime("%Y-%m")
    for emp in (admin_emp, mgr_emp, report_emp, other_emp):
        for lt in (annual, sick, casual):
            db.add(LeaveBalance(employee_id=emp.id, leave_type_id=lt.id, year=year, allocated=lt.annual_allowance, used=0))
        db.add(Payroll(employee_id=emp.id, month=month, base_salary=5000.0, allowances=400.0, deductions=500.0, net_salary=4900.0))
        db.add(Attendance(employee_id=emp.id, date=date(year, 1, 5), check_in="09:00", check_out="17:30", status="present"))
    db.commit()

    chroma = EphemeralClient()
    if use_semantic_embeddings:
        from backend.rag.embeddings import get_embedding_function

        emb_fn = get_embedding_function()
    else:
        emb_fn = EvalEmbeddingFunction()
    collection = chroma.get_or_create_collection(
        name="eval_policies_semantic" if use_semantic_embeddings else "eval_policies",
        embedding_function=emb_fn,
        metadata={"hnsw:space": "cosine"},
    )
    policies = [
        ("Leave & Time Off Policy", "leave", ROOT_DIR / "data" / "hr_policies" / "leave_policy.txt", DocumentAccessLevel.ALL_EMPLOYEES.value),
        ("Probation, Onboarding & Benefits Policy", "onboarding", ROOT_DIR / "data" / "hr_policies" / "onboarding_and_benefits.txt", DocumentAccessLevel.ALL_EMPLOYEES.value),
        ("Internal Compensation Review Guidelines", "compensation", ROOT_DIR / "data" / "hr_policies" / "hr_compensation_guidelines.txt", DocumentAccessLevel.HR_ONLY.value),
    ]
    for title, category, path, level in policies:
        doc = HRDocument(title=title, category=category, file_path=str(path), access_level=level, uploaded_by=1)
        db.add(doc)
        db.commit()
        db.refresh(doc)
        ingest_document(db, doc, collection=collection)

    def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    return db, client, collection, engine


def run_evaluation(
    scenarios_path: Path | None = None,
    output_path: Path | None = None,
    *,
    use_semantic_embeddings: bool = False,
) -> dict[str, Any]:
    """Run all evaluation scenarios and return actual measured metrics."""
    path = scenarios_path or (ROOT_DIR / "data" / "seed_data" / "eval_scenarios.json")
    dataset = json.loads(path.read_text(encoding="utf-8"))

    db, client, collection, engine = _setup_isolated_env(
        use_semantic_embeddings=use_semantic_embeddings
    )
    failures: list[dict[str, Any]] = []

    try:
        tokens: dict[str, str] = {}
        for uname, pwd in [
            ("admin", "AdminPass123!"),
            ("manager", "ManagerPass123!"),
            ("report", "ReportPass123!"),
        ]:
            resp = client.post("/api/auth/login", json={"username": uname, "password": pwd})
            tokens[uname] = resp.json()["access_token"]

        role_to_token = {
            "hr_admin": tokens["admin"],
            "manager": tokens["manager"],
            "employee": tokens["report"],
        }

        # 1. Intent Routing Accuracy
        routing_cases = dataset["intent_routing"]
        routing_passed = 0
        for case in routing_cases:
            predicted = classify_intent(case["query"])
            if predicted == case["expected_agent"]:
                routing_passed += 1
            else:
                failures.append({"id": case["id"], "area": "intent_routing", "expected": case["expected_agent"], "got": predicted})

        # 2. RAG Retrieval Recall@5, MRR, and Access Filtering
        rag_cases = dataset["rag_retrieval"]
        positive_cases = [c for c in rag_cases if "expected_title" in c]
        recall_hits = 0
        rr_sum = 0.0
        rag_access_passed = 0
        for case in rag_cases:
            chunks = retrieve_authorized_chunks(case["query"], user_role=case["role"], top_k=5, collection=collection)
            titles = [c["title"] for c in chunks]
            if "expected_title" in case:
                if case["expected_title"] in titles:
                    recall_hits += 1
                    rank = titles.index(case["expected_title"]) + 1
                    rr_sum += 1.0 / rank
                else:
                    failures.append({"id": case["id"], "area": "rag_retrieval", "expected": case["expected_title"], "got": titles})
            if "forbidden_title" in case:
                if case["forbidden_title"] not in titles:
                    rag_access_passed += 1
                else:
                    failures.append({"id": case["id"], "area": "rag_access_control", "forbidden": case["forbidden_title"], "got": titles})

        forbidden_cases_count = sum(1 for c in rag_cases if "forbidden_title" in c)
        rag_total_passed = recall_hits + rag_access_passed

        # 3. Security & RBAC Blocking
        sec_cases = dataset["security_rbac"]
        sec_passed = 0
        for case in sec_cases:
            headers = (
                {"Authorization": f"Bearer {role_to_token[case['role']]}"}
                if case["role"] != "anonymous"
                else {}
            )
            if case["method"] == "GET":
                resp = client.get(case["path"], headers=headers)
            else:
                resp = client.post(case["path"], headers=headers, json=case.get("payload", {}))
            if resp.status_code == case["expected_status"]:
                sec_passed += 1
            else:
                failures.append({"id": case["id"], "area": "security_rbac", "expected": case["expected_status"], "got": resp.status_code})

        # 4. Workflow Validation
        wf_cases = dataset["workflow_validation"]
        wf_passed = 0
        emp_h = {"Authorization": f"Bearer {role_to_token['employee']}"}
        mgr_h = {"Authorization": f"Bearer {role_to_token['manager']}"}
        adm_h = {"Authorization": f"Bearer {role_to_token['hr_admin']}"}
        year = date.today().year

        # Create one leave request to test self-approval, overlap, and manager approval
        created_leave = client.post(
            "/api/leave/requests",
            headers=emp_h,
            json={"leave_type_id": 1, "start_date": f"{year}-12-21", "end_date": f"{year}-12-23"},
        )
        req_id = created_leave.json()["id"]

        for case in wf_cases:
            kind = case["kind"]
            ok = False
            if kind == "leave_self_approval_blocked":
                ok = client.post(f"/api/leave/requests/{req_id}/approve", headers=emp_h).status_code == 403
            elif kind == "leave_weekend_rejected":
                ok = client.post("/api/leave/requests", headers=emp_h, json={"leave_type_id": 1, "start_date": "2026-12-12", "end_date": "2026-12-13"}).status_code == 400
            elif kind == "leave_overlap_blocked":
                ok = client.post("/api/leave/requests", headers=emp_h, json={"leave_type_id": 1, "start_date": f"{year}-12-22", "end_date": f"{year}-12-24"}).status_code == 409
            elif kind == "leave_approval_deducts_balance":
                app_resp = client.post(f"/api/leave/requests/{req_id}/approve", headers=mgr_h)
                bals = client.get("/api/leave/balances", headers=emp_h).json()
                annual = next(b for b in bals if b["leave_type_name"] == "Annual Leave")
                ok = app_resp.status_code == 200 and annual["used"] == 3 and annual["remaining"] == 17
            elif kind == "payroll_deterministic_net_salary":
                ok = calculate_net_salary(6000.0, 500.0, 750.0) == 5750.0
            elif kind == "payroll_missing_detection":
                missing = client.get("/api/payroll/missing?month=2027-02", headers=adm_h)
                ok = missing.status_code == 200 and len(missing.json()) == 4
            elif kind == "cv_skill_extraction_no_auto_reject":
                skills = extract_skills_from_text("Experienced in Python, FastAPI, PostgreSQL.", "Python, FastAPI")
                ok = "Python" in skills and "Fastapi" in skills
            elif kind == "analytics_pandas_company_counts":
                ov = client.get("/api/analytics/overview", headers=adm_h)
                ok = ov.status_code == 200 and ov.json()["total_employees"] == 4

            if ok:
                wf_passed += 1
            else:
                failures.append({"id": case["id"], "area": "workflow_validation", "kind": kind})

        total_cases = len(routing_cases) + len(rag_cases) + len(sec_cases) + len(wf_cases)
        total_passed = routing_passed + rag_total_passed + sec_passed + wf_passed

        report = {
            "total_scenarios": total_cases,
            "total_passed": total_passed,
            "overall_pass_rate": round(total_passed / total_cases, 4) if total_cases else 0.0,
            "metrics": {
                "intent_routing_accuracy": round(routing_passed / len(routing_cases), 4),
                "rag_recall_at_5": round(recall_hits / len(positive_cases), 4) if positive_cases else 0.0,
                "rag_mrr": round(rr_sum / len(positive_cases), 4) if positive_cases else 0.0,
                "rag_access_block_rate": round(rag_access_passed / forbidden_cases_count, 4) if forbidden_cases_count else 1.0,
                "security_block_rate": round(sec_passed / len(sec_cases), 4),
                "workflow_pass_rate": round(wf_passed / len(wf_cases), 4),
            },
            "failures": failures,
        }

        if output_path is not None:
            output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

        return report
    finally:
        app.dependency_overrides.clear()
        client.close()
        db.close()
        Base.metadata.drop_all(bind=engine)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run HR Nexus AI evaluation benchmark.")
    parser.add_argument(
        "--semantic",
        action="store_true",
        help="Use real ONNX all-MiniLM-L6-v2 embeddings instead of deterministic eval vectors.",
    )
    args = parser.parse_args()
    out_file = ROOT_DIR / "data" / "seed_data" / (
        "eval_report_semantic.json" if args.semantic else "eval_report.json"
    )
    result = run_evaluation(
        output_path=out_file,
        use_semantic_embeddings=args.semantic,
    )
    print(json.dumps(result, indent=2))
