# HR Nexus AI

[![CI](https://github.com/AhirAkhiar/hr-nexus-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/AhirAkhiar/hr-nexus-ai/actions/workflows/ci.yml)

An agentic AI-powered Human Resource Management Platform built with **FastAPI**, **Next.js (Corbel UI)**, **Supabase (PostgreSQL)**, **ChromaDB RAG**, and **LangGraph** multi-agent orchestration — with strict backend RBAC, Argon2 auth, and audit logging.

---

## Highlights

- **Modern Next.js Frontend (`web/`)** — Corbel-inspired glassmorphic workspace built with Next.js 16, React, TypeScript, Tailwind CSS v4, `motion`, and `lucide-react`. Includes **Light / Dark mode** and **4 switchable color palettes** (`Mono`, `Pastel`, `Ocean`, `Sage`) persisted in `localStorage`.
- **FastAPI Backend (`backend/`)** — 10 REST routers backed by **Supabase PostgreSQL 17** (with Row Level Security and covering FK indexes) and automatic SQLite fallback for offline development.
- **Role-Based Access Control & Audit Logging** — Argon2 password hashing (`argon2-cffi`), HS256 JWT auth with session revocation on password change/reset, offboarded-user access blocking, enforced roles (`employee`, `manager`, `hr_admin`), HR-admin login credential provisioning & password reset, self-service password change, and full `audit_logs` tracking.
- **Cloud or Local AI** — Plug in **Google Gemini** (default `gemini-3.5-flash-lite`), any **OpenAI-compatible API** (OpenAI, Groq, OpenRouter), or **local Ollama** (`qwen2.5:3b`). Gracefully falls back to authorized policy excerpts when no LLM is configured.
- **LangGraph Multi-Agent Orchestration & RAG** — Compiled `StateGraph` supervisor routing across 6 specialist agents (`knowledge_agent`, `leave_agent`, `recruitment_agent`, `payroll_agent`, `analytics_agent`, `employee_agent`) over ChromaDB with ONNX `all-MiniLM-L6-v2` embeddings and document-level access filtering.
- **Legacy Streamlit UI (`frontend/`)** — Preserved alongside `web/` for convenience.

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 16 Frontend<br/>(Corbel UI / web)"] -->|REST + JWT| API["FastAPI Backend<br/>(10 routers + RBAC)"]
    API --> DB[("Supabase PostgreSQL 17<br/>(19 tables + RLS)<br/>or SQLite fallback")]
    API --> Graph["LangGraph Supervisor<br/>(StateGraph)"]
    Graph --> A1["knowledge_agent"]
    Graph --> A2["leave_agent"]
    Graph --> A3["recruitment_agent"]
    Graph --> A4["payroll_agent"]
    Graph --> A5["analytics_agent"]
    Graph --> A6["employee_agent"]
    A1 --> Chroma[("ChromaDB RAG<br/>(RBAC-filtered)")]
    Graph --> LLM["Gemini / OpenAI-compatible /<br/>Local Ollama / Excerpt Fallback"]
```

```text
Nova/
├── backend/
│   ├── agents/        # LangGraph supervisor + 6 specialist HR agents
│   ├── api/           # FastAPI routers (auth, employees, leave, attendance, recruitment, payroll, analytics, documents, notifications, chat)
│   ├── core/          # Settings, RBAC permissions, security utilities
│   ├── database/      # SQLAlchemy 2.0 ORM models (19 tables), Pydantic schemas, connection
│   ├── rag/           # PDF/DOCX/TXT/MD ingestion, chunking, ChromaDB vector store
│   ├── services/      # Business logic + Gemini / OpenAI-compatible / Ollama LLM service
│   └── main.py        # FastAPI entrypoint & CORS config
├── web/               # Next.js 16 + TypeScript + Tailwind v4 frontend (Corbel UI)
│   └── src/
│       ├── app/       # App Router layout, styles, page
│       ├── components/# hr-nexus-app.tsx & ui/corbel-styles.ts
│       └── lib/       # Typed FastAPI client (api.ts)
├── frontend/          # Streamlit frontend (optional legacy UI)
├── scripts/           # supabase_schema.sql, seed_database.py, run_evaluation.py
├── tests/             # Pytest suite (11 test modules, 68 tests)
├── .env.example       # Safe environment variable template
└── pyproject.toml     # Python tooling (ruff, mypy, pytest)
```

---

## Features

| Module | Capabilities |
| :--- | :--- |
| **Dashboard** | Animated KPI tiles, attendance gauge, department distribution bars, channel-aware role scope |
| **People** | Searchable directory, **Add / Edit employee modal**, **Create login account / reset password / change role** (`hr_admin`), **Export CSV** |
| **Leave** | Balances, apply for leave (working-day & overlap validation), no self-approval, atomic balance deduction (`with_for_update()`), manager/HR approve/reject queue |
| **Attendance** | One-click check-in (`present` / `remote`) and check-out, duplicate protection, RBAC-scoped history |
| **Hiring** | Job requisitions, PDF/DOCX/TXT/MD CV upload & skill extraction, advisory AI summaries, human status updates, **Interview scheduling & list** |
| **Payroll** | Deterministic Python net-salary calculation, `hr_admin` create payroll form, missing-payroll audit endpoint, **Export CSV** |
| **AI Chat** | Conversation history, LangGraph multi-agent routing, source citations, live **Gemini / OpenAI / Ollama** status badge |
| **Policies** | Document upload & ChromaDB indexing (10 MB limit), deletion with disk cleanup (`hr_admin`), visibility levels (`all_employees`, `managers_and_hr`, `hr_only`) |
| **Audit Log** | Security & HR event viewer for `hr_admin` backed by `/api/auth/audit-logs` |
| **Settings** | Theme & palette picker (`Mono`, `Pastel`, `Ocean`, `Sage`), **self-service Change password**, sign out |
| **Notifications** | In-app bell popover with unread count badge & mark-all-read |

---

## Quick Start

### 1. Backend (FastAPI)

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Copy env template and fill in your values
Copy-Item .env.example .env

# Seed fictional demo data (run scripts/supabase_schema.sql in Supabase first for a fresh project)
python scripts/seed_database.py

# Start FastAPI server
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (Next.js — Corbel UI)

```powershell
cd web
npm install
npm run dev
```

*(Optional legacy Streamlit UI: `streamlit run frontend/app.py` on port `8501`.)*

### 3. Local URLs

- **Next.js Frontend:** http://localhost:3000
- **FastAPI Backend:** http://127.0.0.1:8000
- **Swagger API Docs:** http://127.0.0.1:8000/docs

---

## Environment Variables

Copy `.env.example` to `.env` (never commit `.env`).

| Variable | Description |
| :--- | :--- |
| `SECRET_KEY` | Random signing secret for HS256 JWT tokens |
| `DATABASE_URL` | Supabase Session Pooler URI (`?sslmode=require`) or SQLite fallback (`sqlite:///./hr_nexus.db`) |
| `GEMINI_API_KEY` | *(Optional)* Google AI Studio key for Gemini (`x-goog-api-key` header) |
| `GEMINI_MODEL` | Default: `gemini-3.5-flash-lite` |
| `OPENAI_API_KEY` | *(Optional)* Key for OpenAI, Groq, OpenRouter, or any OpenAI-compatible endpoint |
| `OPENAI_BASE_URL` | Default: `https://api.openai.com/v1` |
| `OPENAI_MODEL` | Default: `gpt-4o-mini` |
| `OLLAMA_BASE_URL` | Local Ollama URL (default: `http://localhost:11434`) |
| `OLLAMA_MODEL` | Local Ollama model (default: `qwen2.5:3b`) |
| `NEXT_PUBLIC_API_BASE_URL` | *(Optional in `web/`)* Backend base URL (default: `http://127.0.0.1:8000`) |

**LLM Priority:** `GEMINI_API_KEY` → `OPENAI_API_KEY` → local Ollama → authorized policy excerpt fallback.

---

## Demo Accounts (Fictional Data)

| Username | Password | Role |
| :--- | :--- | :--- |
| `hr_admin` | `AdminPass123!` | `hr_admin` |
| `eng_manager` | `ManagerPass123!` | `manager` |
| `sofia_dev` | `EmployeePass123!` | `employee` |
| `daniel_fin` | `EmployeePass123!` | `employee` |

---

## Testing & Evaluation

```powershell
# Run automated backend tests
pytest -v

# Type-check Next.js frontend
cd web && npx tsc --noEmit

# Run 60-scenario AI/RAG/RBAC evaluation benchmark
python scripts/run_evaluation.py              # deterministic offline mode
python scripts/run_evaluation.py --semantic   # real ONNX all-MiniLM-L6-v2 embeddings
```

### Verified Benchmark Results (`data/seed_data/eval_report_semantic.json`)
- **Evaluation suite:** `60/60` (`overall_pass_rate: 1.0`) — `intent_routing_accuracy: 1.0`, `rag_recall_at_5: 1.0`, `rag_mrr: 1.0`, `rag_access_block_rate: 1.0`, `security_block_rate: 1.0`, `workflow_pass_rate: 1.0`
- **Pytest:** `68 passed` across 11 test modules (including `test_auth.py`, `test_security_fixes.py`, and `test_phase3_ai.py`).
- **CI:** Automated backend (`pytest`) and frontend (`tsc --noEmit` + `next build`) checks run via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Security Notes

- `.env`, SQLite DBs, `chroma_db/`, `data/uploads/`, `node_modules/`, and `.next/` are excluded by `.gitignore`.
- Always pass production secrets via your host's environment settings (Render/Railway/Fly.io for `backend/`, Vercel for `web/`).
- Set `ENVIRONMENT=production` and use a strong random `SECRET_KEY` in production.
- Never commit API keys or database credentials.

---

## Deployment Overview

1. **Backend (`backend/`)** → Deploy to Render, Railway, or Fly.io with `DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY` (or `OPENAI_API_KEY`), and `ENVIRONMENT=production`. Add your deployed frontend domain to CORS in `backend/main.py`.
2. **Frontend (`web/`)** → Deploy to Vercel with root directory `web` and `NEXT_PUBLIC_API_BASE_URL` pointing to your deployed backend URL.
