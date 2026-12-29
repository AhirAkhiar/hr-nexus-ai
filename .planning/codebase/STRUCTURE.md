# Codebase Structure

**Analysis Date:** 2026-12-29

## Directory Layout

```text
Nova/
├── .env / .env.example          # Runtime configuration (local SQLite fallback in .env)
├── .gitignore                   # Excludes .venv, .env, *.db, chroma_db/, caches
├── docker-compose.yml           # postgres:16, ollama, backend, frontend orchestration
├── pyproject.toml               # Pytest pythonpath & testpaths
├── requirements.txt             # Python dependencies (unpinned lower bounds)
├── README.md                    # Progress summary, quick start, demo accounts
├── hr_nexus.db                  # Local SQLite database (gitignored)
├── chroma_db/                   # Local ChromaDB vector persistence (gitignored)
├── .planning/codebase/          # GSD codebase mapping documents (7 files)
│
├── backend/
│   ├── Dockerfile               # python:3.12-slim + build-essential/libpq-dev
│   ├── main.py                  # FastAPI entrypoint, CORS, lifespan init_db(), 8 routers
│   ├── core/
│   │   ├── config.py            # pydantic-settings Settings + cached get_settings()
│   │   └── permissions.py       # RBAC helpers & require_roles() dependency factory
│   ├── database/
│   │   ├── connection.py        # SQLAlchemy Base, engine, SessionLocal, get_db, init_db
│   │   ├── models.py            # 17 ORM models & 3 str Enums
│   │   └── schemas.py           # Pydantic v2 request/response DTOs
│   ├── api/                     # Thin REST route handlers (1 file per domain)
│   │   ├── auth.py              # /api/auth/* (token, login, me, users, audit-logs)
│   │   ├── employees.py         # /api/employees*, /api/departments
│   │   ├── documents.py         # /api/documents* (list, upload, delete)
│   │   ├── chat.py              # /api/chat* (status, conversations, messages, agent-runs)
│   │   ├── leave.py             # /api/leave/* (types, balances, requests, approve, reject)
│   │   ├── recruitment.py       # /api/recruitment/* (jobs, applications, upload-cv, interviews)
│   │   ├── payroll.py           # /api/payroll* (list, create, missing)
│   │   └── analytics.py         # /api/analytics/overview
│   ├── services/                # Business logic & RBAC enforcement
│   │   ├── auth_service.py      # Argon2 hashing, JWT encode/decode, get_current_user
│   │   ├── audit_service.py     # record_audit_log()
│   │   ├── employee_service.py  # Department & employee CRUD with RBAC scoping
│   │   ├── document_service.py  # Policy upload/delete + access-level checks
│   │   ├── chat_service.py      # Conversation persistence, AgentRun logging, routing call
│   │   ├── leave_service.py     # Weekday math, overlap checks, atomic approvals
│   │   ├── recruitment_service.py # CV skill regex, advisory summary, interview scheduling
│   │   ├── payroll_service.py   # Deterministic net salary math & missing payroll audit
│   │   ├── analytics_service.py # Pandas aggregations for HR KPIs
│   │   └── llm_service.py       # Ollama HTTP client (trust_env=False)
│   ├── rag/
│   │   ├── embeddings.py        # ChromaDB PersistentClient & embedding function loader
│   │   ├── ingestion.py         # PyMuPDF/python-docx/txt extraction, chunking, upsert/delete
│   │   └── retrieval.py         # RBAC-filtered ChromaDB cosine query
│   ├── tools/                   # Service-delegating tool functions for agents
│   │   ├── employee_tools.py
│   │   ├── leave_tools.py
│   │   ├── recruitment_tools.py
│   │   ├── payroll_tools.py
│   │   └── analytics_tools.py
│   └── agents/                  # LangGraph supervisor & 6 specialist agents
│       ├── state.py             # HRGraphState TypedDict
│       ├── supervisor.py        # classify_intent() & compiled StateGraph
│       ├── knowledge_agent.py   # Policy RAG + prompt-injection delimiters + offline fallback
│       ├── leave_agent.py       # Balance/status/ISO-date leave submission
│       ├── recruitment_agent.py # Role-scoped candidate/job/interview summaries
│       ├── payroll_agent.py     # Salary breakdown & missing-payroll queries
│       ├── analytics_agent.py   # Workforce distribution & KPI responses
│       └── employee_agent.py    # Self profile & authorized directory
│
├── frontend/
│   ├── Dockerfile               # python:3.12-slim running Streamlit on 8501
│   ├── app.py                   # Entrypoint, login gate, sidebar & view dispatch
│   ├── api_client.py            # APIClient wrapping all FastAPI endpoints
│   ├── components/
│   │   ├── sidebar.py           # Health badge, user/role info, nav radio, sign out
│   │   └── chat_interface.py    # Conversation selector, chat_message UI, source expanders
│   └── pages/
│       ├── employee_dashboard.py # Self profile & authorized HR policies table
│       ├── hr_dashboard.py       # Directory, Add Employee form, HR Documents upload, Audit Logs
│       ├── leave_management.py   # Balance metrics, submit form, history, approval queue
│       ├── recruitment.py        # Jobs, CV upload/screen, human review, interviews
│       ├── payroll.py            # Latest payslip, table, generate entry, missing check
│       └── analytics.py          # KPIs + Plotly bar/pie charts
│
├── data/
│   ├── hr_policies/             # 3 fictional starter policy .txt files (+ uploads)
│   ├── demo_cvs/                # 2 fictional demo CV .txt files (+ uploads)
│   └── seed_data/
│       ├── eval_scenarios.json  # 60 labeled evaluation cases
│       └── eval_report.json     # Last recorded evaluation output (60/60)
│
├── scripts/
│   ├── seed_database.py         # Idempotent full seed (users, leave, jobs/CVs, payroll, policies)
│   ├── create_admin.py          # CLI prompt to create an HR Admin account
│   └── run_evaluation.py        # Offline reproducible 60-scenario benchmark runner
│
└── tests/
    ├── conftest.py              # Isolated in-memory SQLite + StaticPool + login_headers()
    ├── test_auth.py
    ├── test_permissions.py
    ├── test_rag.py
    ├── test_chat.py
    ├── test_leave.py
    ├── test_recruitment.py
    ├── test_payroll_analytics.py
    └── test_langgraph_eval.py
```

## Where to Add New Functionality

- **New HR domain (e.g., Notifications, Performance):**
  1. Model in `backend/database/models.py` + schemas in `backend/database/schemas.py`
  2. Business rules + RBAC in `backend/services/<domain>_service.py`
  3. REST routes in `backend/api/<domain>.py` and register in `backend/main.py`
  4. Optional tool wrapper in `backend/tools/<domain>_tools.py` + agent node in `backend/agents/`
  5. Client methods in `frontend/api_client.py` + page in `frontend/pages/<domain>.py` + nav entry in `frontend/components/sidebar.py` and `frontend/app.py`
  6. Tests in `tests/test_<domain>.py`
