# HR Nexus AI — GSD Roadmap

## Phase 1: Supabase (PostgreSQL) Database Migration — COMPLETE
- [x] Generate idempotent PostgreSQL schema (`scripts/supabase_schema.sql`) matching all 19 ORM models
- [x] Normalize `postgres://` and `postgresql://` URLs for `psycopg2` in `backend/database/connection.py`
- [x] Verify live `postgresql+psycopg2` connection and seed fictional demo data into Supabase (`NOVA`, `zzwcmqqxydhnhqznjnjl`)
- [x] Add 19 covering foreign-key indexes + `notifications` table (19/19 tables live with RLS enabled)

## Phase 2: Missing HR Features — COMPLETE
- [x] Attendance check-in / check-out API (`/api/attendance/*`) and Streamlit Attendance view
- [x] Notifications model, service, API (`/api/notifications/*`), leave triggers, and sidebar badge
- [x] Employee edit form with `manager_id` assignment in `hr_dashboard.py`
- [x] HR Document delete button in `hr_dashboard.py` + disk file cleanup + 10 MB upload limit
- [x] Pagination (`limit`/`offset`) on key list endpoints
- [x] Automatic Streamlit redirect to login on `401` JWT expiry (`SessionExpiredError`)
- [x] Separate upload directory hygiene (`data/uploads/policies`, `data/uploads/cvs`)
- [x] `SELECT ... FOR UPDATE` (`with_for_update()`) on leave approval balance check

## Phase 3: Deeper AI Capabilities — COMPLETE
- [x] LLM-assisted intent routing with strict allowlist & deterministic fallback (`backend/agents/supervisor.py`)
- [x] Optional Ollama synthesis over verified deterministic tool outputs (`synthesize_verified_response`) preserving RBAC denials verbatim
- [x] Real ONNX `all-MiniLM-L6-v2` semantic embedding evaluation mode (`scripts/run_evaluation.py --semantic`, 60/60 passed)

## Phase 4: Polish & Portfolio Readiness — COMPLETE
- [x] Fix `fitz` -> `pymupdf` and ChromaDB custom embedding deprecation warnings
- [x] Add `ruff`/`mypy` linting config in `pyproject.toml` and update `README.md` with Supabase + Phases 1–4
- [x] Create clean initial Git commit on `master` (excluding `.env`, `hr_nexus.db`, `chroma_db/`, `data/uploads/`)
