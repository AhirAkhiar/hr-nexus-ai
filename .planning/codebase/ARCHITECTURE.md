# Architecture

**Analysis Date:** 2026-12-29

## Pattern Overview

**Overall:** Layered Client-Server REST Architecture with a LangGraph Multi-Agent Orchestrator and Hybrid Storage (Relational + Vector).

**Key Characteristics:**
- Frontend (`frontend/`) has no direct database or LLM access; all requests go through `APIClient` over HTTP to FastAPI.
- Business logic and RBAC enforcement live in backend service modules (`backend/services/`), not in prompts or Streamlit views.
- Agent tools (`backend/tools/`) are thin wrappers over backend services so business rules are never duplicated.
- Human-in-the-loop controls prevent automated leave approval or automated candidate rejection/hiring.

## Layers

```text
Streamlit UI (frontend/)
  app.py -> sidebar.py / pages/*.py / components/chat_interface.py
    -> APIClient (frontend/api_client.py, httpx trust_env=False)
        | HTTP + Bearer JWT
        v
FastAPI API Layer (backend/main.py, backend/api/*.py)
  auth, employees, documents, chat, leave, recruitment, payroll, analytics
        | Depends(get_db), Depends(get_current_active_user / require_roles)
        v
Backend Services Layer (backend/services/*.py)
  auth_service, audit_service, employee_service, document_service,
  chat_service, leave_service, recruitment_service, payroll_service,
  analytics_service, llm_service
        |
        +--> LangGraph Supervisor (backend/agents/supervisor.py)
        |      HRGraphState -> conditional edge -> 1 of 6 specialist nodes
        |        -> backend/tools/*.py -> backend/services/*.py
        |
        +--> RAG Pipeline (backend/rag/)
        |      ingestion.py (PyMuPDF/docx/txt -> chunk -> upsert)
        |      retrieval.py (RBAC-filtered cosine search)
        |
        +--> Persistence Layer (backend/database/)
               SQLAlchemy 2.0 ORM -> SQLite (dev) / PostgreSQL 16 (Docker)
               ChromaDB PersistentClient -> ./chroma_db
               Local filesystem -> ./data/hr_policies, ./data/demo_cvs
```

## Entry Points

- **Backend API:** `backend/main.py` (`app` with `lifespan` calling `init_db()`, CORS for `localhost:8501` / `127.0.0.1:8501`, 8 routers + `/health`)
- **Frontend UI:** `frontend/app.py` (adds repo root to `sys.path`, checks `/health`, renders login or sidebar + selected page)
- **Seeding CLI:** `scripts/seed_database.py` (idempotently seeds departments, employees, users, leave types/balances, jobs/CVs, payroll, attendance, HR policies)
- **Admin CLI:** `scripts/create_admin.py` (interactive `getpass` HR Admin creation)
- **Evaluation CLI:** `scripts/run_evaluation.py` (isolated in-memory SQLite + ephemeral ChromaDB 60-scenario benchmark)

## Key Request Lifecycles

**1. Authentication:**
1. User submits credentials in Streamlit `_render_login()` → `POST /api/auth/login`.
2. `auth_service.authenticate_user()` verifies active flag and Argon2 hash; logs `login_success` / `login_failed` in `audit_logs`.
3. Returns signed HS256 JWT (`sub=username`, `role=user.role`).
4. Subsequent requests resolve `User` from DB via `get_current_user()` (identity never taken from request body or LLM).

**2. AI Chat & Multi-Agent Routing (`POST /api/chat`):**
1. `chat_service.handle_chat_message()` validates conversation ownership (`conv.user_id == current_user.id`) and saves user `Message`.
2. Invokes compiled LangGraph `hr_supervisor_graph` (`backend/agents/supervisor.py`) with `configurable={"db", "current_user", "collection"}`.
3. `_supervisor_node` calls deterministic keyword classifier `classify_intent(query)` and routes to one of:
   - `knowledge_agent` — RAG retrieval with `access_level` filter + `<policy_context>` delimiter + Ollama or offline excerpts
   - `leave_agent` — Balance/status lookup or pending `leave_request` submission (never approves)
   - `recruitment_agent` — RBAC-scoped job/candidate/interview summaries (never auto-rejects)
   - `payroll_agent` — Own salary breakdown or HR Admin missing-payroll audit
   - `analytics_agent` — Pandas-derived metrics (`team` scope for manager, `company` scope for HR Admin)
   - `employee_agent` — Own profile or authorized team directory
4. Persists assistant `Message` (with `agent_name`, `sources_json`), `AgentRun` telemetry row, and `AuditLog` entry.

**3. Leave Approval Workflow (`POST /api/leave/requests` → `/approve` | `/reject`):**
1. Employee submits dates → `leave_service.submit_leave_request()` calculates Mon–Fri working days, checks same-year rule, overlapping pending/approved requests, and available `LeaveBalance`; creates `LeaveRequest(pending)` + `Approval(pending)`.
2. Approver calls `/approve` or `/reject` → `decide_leave_request()` strictly blocks self-approval (`403`), restricts employees (`403`), restricts managers to direct reports (`403`), prevents double decisions (`409`), updates `LeaveBalance.used` atomically on approval, updates `Approval`, and writes `AuditLog`.

**4. Recruitment CV Screening (`POST /api/recruitment/applications/upload-cv`):**
1. Verifies caller is `hr_admin` or the job's `hiring_manager_id`.
2. Saves file to `DEMO_CVS_DIR`, extracts text, runs regex skill matching (`extract_skills_from_text`), and calls Ollama (with `<cv_content>` framing) or deterministic fallback.
3. Saves `Candidate` + `Application(status="received")`; only human reviewers change status via `PATCH /api/recruitment/applications/{id}/status`.

## Data Model Summary (`backend/database/models.py`)

17 ORM tables:
- Core & Security: `departments`, `employees` (self-referencing `manager_id`), `users` (1:1 optional link to `employees`), `audit_logs`
- Knowledge & Chat: `hr_documents`, `conversations`, `messages`, `agent_runs`
- Leave & Approvals: `leave_types`, `leave_balances` (unique employee/type/year), `leave_requests` (`end_date >= start_date` check), `approvals`
- Recruitment: `jobs` (`hiring_manager_id`), `candidates`, `applications`, `interviews`
- Compensation & Attendance: `payroll` (unique employee/month), `attendance` (unique employee/date)

## RBAC Enforcement Boundaries

| Resource / Action | `employee` | `manager` | `hr_admin` |
| :--- | :--- | :--- | :--- |
| Employees directory | Self only | Self + direct reports | All (create/update) |
| Audit logs & Agent runs | 403 | 403 | Read |
| HR Documents | `all_employees` only | `all_employees` + `managers_and_hr` (can upload same) | All levels (upload/delete) |
| Leave balances / requests | Own only (cannot approve) | Self + direct reports (no self-approval) | All (no self-approval) |
| Recruitment | 403 | Assigned jobs (`hiring_manager_id`) | All jobs/apps/interviews |
| Payroll | Own only | Own + direct reports (read only) | All (create + missing check) |
| Analytics | 403 | `team` scope | `company` scope |
