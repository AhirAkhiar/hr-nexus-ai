# HR Nexus AI

An agentic AI-powered Human Resource Management Platform featuring role-based access control, Supabase (PostgreSQL) persistence, structured HR workflows, RAG-based HR knowledge retrieval, and LangGraph multi-agent orchestration.

## Implemented Features

### Core Platform & Supabase (PostgreSQL)
- **FastAPI Backend** (`backend/main.py`) with 10 REST routers (`/health`, `/api/auth`, `/api/employees`, `/api/departments`, `/api/documents`, `/api/chat`, `/api/leave`, `/api/recruitment`, `/api/payroll`, `/api/analytics`, `/api/attendance`, `/api/notifications`).
- **Database (`backend/database/`)**: 19 SQLAlchemy 2.0 ORM models migrated to **Supabase PostgreSQL 17** (`scripts/supabase_schema.sql`) with Row Level Security (RLS) enabled on all tables and covering foreign-key indexes. Supports automatic `postgres://` / `postgresql://` → `postgresql+psycopg2://` URL normalization and local SQLite fallback.
- **Security & RBAC**: Argon2 password hashing (`argon2-cffi`), HS256 JWT authentication, backend-enforced RBAC (`employee`, `manager`, `hr_admin`), `audit_logs`, `with_for_update()` row locking on leave approvals, upload size limits (`10 MB`), and `<policy_context>` / `<cv_content>` / `<verified_tool_output>` untrusted-data framing.

### HR Modules & Streamlit UI (`frontend/`)
- **Employee Portal & HR Dashboard**: Self-service profile, authorized HR policies, employee directory with pagination, **Create & Edit Employee forms** (including `manager_id` assignment), HR policy upload/deletion with disk cleanup, and Audit Logs.
- **Attendance**: Daily check-in/check-out (`present` / `remote`) with duplicate-entry protection and RBAC-scoped history.
- **Leave Management & Notifications**: Working-day validation, overlap prevention, zero self-approval, atomic balance deduction, manager/HR approval queue, and in-app notification badge/triggers on submit/approve/reject.
- **Recruitment & CV Screening**: Job requisitions, PDF/DOCX/TXT/MD CV parsing, skill extraction, advisory screening summaries (never auto-rejects), human review status updates, and interview scheduling.
- **Payroll & Analytics**: Deterministic Python net-salary calculation, missing-payroll auditing (`hr_admin`), Pandas HR aggregations, and Plotly visualizations.
- **Session Handling**: Automatic Streamlit redirect to login on `401` JWT expiry (`SessionExpiredError`).

### LangGraph Multi-Agent AI & RAG
- **Compiled LangGraph `StateGraph` Supervisor** (`backend/agents/supervisor.py`) routing across all 6 specialists (`knowledge_agent`, `leave_agent`, `recruitment_agent`, `payroll_agent`, `analytics_agent`, `employee_agent`) with `AgentRun` telemetry (`/api/chat/agent-runs`).
- **LLM-Assisted Routing & Verified Synthesis**: Deterministic keyword fast-path with Ollama-assisted classification for ambiguous queries (strict allowlist + safe fallback) and optional Ollama phrasing over `<verified_tool_output>` facts that preserves `Access denied` responses verbatim.
- **ChromaDB RAG Pipeline** (`backend/rag/`): `pymupdf`/`python-docx`/TXT extraction, `RecursiveCharacterTextSplitter` chunking, ONNX `all-MiniLM-L6-v2` embeddings, and document-level access filtering (`all_employees`, `managers_and_hr`, `hr_only`).

## Quick Start (Local Development)

1. Activate the virtual environment and copy `.env.example` to `.env`:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   Copy-Item .env.example .env
   ```
2. Configure `DATABASE_URL` in `.env` with your **Supabase Session Pooler URI** (with `?sslmode=require`), or leave the SQLite fallback for offline development.
3. Run `scripts/supabase_schema.sql` in **Supabase Dashboard → SQL Editor** (if using a fresh Supabase project), then seed fictional demo data:
   ```powershell
   python scripts/seed_database.py
   ```
4. *(Optional for live LLM answers)* Start Ollama locally and pull the model:
   ```powershell
   ollama pull qwen2.5:3b
   ```
5. Start the FastAPI backend and Streamlit frontend in two terminals:
   ```powershell
   uvicorn backend.main:app --reload
   streamlit run frontend/app.py
   ```
6. Run tests and the 60-scenario evaluation benchmark:
   ```powershell
   pytest -v
   python scripts/run_evaluation.py              # deterministic offline mode
   python scripts/run_evaluation.py --semantic   # real ONNX all-MiniLM-L6-v2 embeddings
   ```
7. *(Optional)* Run with Docker Compose (requires Docker Desktop):
   ```powershell
   docker compose up --build
   ```

## Verified Results

- **Pytest suite:** **32 passed** across 10 test modules (`test_auth`, `test_permissions`, `test_rag`, `test_chat`, `test_leave`, `test_recruitment`, `test_payroll_analytics`, `test_langgraph_eval`, `test_phase2_features`, `test_phase3_ai`).
- **60-scenario evaluation benchmark (`data/seed_data/eval_report_semantic.json`):**
  - `overall_pass_rate`: `1.0` (**60/60**) with real ONNX `all-MiniLM-L6-v2` embeddings
  - `intent_routing_accuracy`: `1.0` · `rag_recall_at_5`: `1.0` · `rag_mrr`: `1.0`
  - `rag_access_block_rate`: `1.0` · `security_block_rate`: `1.0` · `workflow_pass_rate`: `1.0`

## Demo Accounts (Fictional Data)

| Username | Password | Role |
| :--- | :--- | :--- |
| `hr_admin` | `AdminPass123!` | `hr_admin` |
| `eng_manager` | `ManagerPass123!` | `manager` |
| `sofia_dev` | `EmployeePass123!` | `employee` |
| `daniel_fin` | `EmployeePass123!` | `employee` |

## Local URLs

- Streamlit Frontend: http://localhost:8501
- FastAPI Backend: http://127.0.0.1:8000
- Swagger API Docs: http://127.0.0.1:8000/docs
