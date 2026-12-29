# Concerns, Gaps & Technical Debt

**Analysis Date:** 2026-12-29

## Incomplete Features / Missing Blueprint Items

- **Database migrations (Alembic):** Schema creation relies solely on `Base.metadata.create_all()` (`backend/database/connection.py`). Existing tables will not be altered automatically when columns change.
- **Notifications & itemized payroll:** No `notifications` or `payroll_items` tables/services exist yet (noted as optional extensions in the blueprint).
- **Attendance write API & UI:** `attendance` is seeded by `scripts/seed_database.py` and read by `analytics_service.py`, but there is no check-in/check-out API endpoint or Streamlit Attendance view.
- **Employee edit & manager assignment UI:** `PATCH /api/employees/{id}` exists in `backend/api/employees.py`, but `frontend/pages/hr_dashboard.py` only supports listing and creating employees (without a `manager_id` selector or edit form).
- **Document deletion UI:** `DELETE /api/documents/{id}` exists in `backend/api/documents.py`, but `hr_dashboard.py` has no delete button for indexed documents.
- **Supervisor & specialist LLM depth:** `backend/agents/supervisor.py` routes exclusively via deterministic keyword matching (`classify_intent`). Only `knowledge_agent.py` and `recruitment_service.py` call Ollama; the other 5 specialist agents format deterministic responses directly from tool outputs.
- **Pagination & filtering:** List endpoints (`/api/employees`, `/api/leave/requests`, `/api/recruitment/applications`, `/api/payroll`, `/api/documents`) return all authorized rows without `limit`/`offset` pagination.
- **Version control baseline:** `git status` shows **no commits yet** — the entire implemented codebase is untracked on `master`.

## Potential Bugs & Edge Cases

- **Token/session expiry handling in Streamlit:** `frontend/api_client.py` and pages do not automatically redirect to login on `401 Unauthorized` when a JWT expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (60 min); users see raw error messages until signing out manually.
- **FastAPI metadata drift:** `backend/main.py` still describes the app as `"AI-powered Human Resource Management Platform API (Milestone 1 Foundation)"` (`version="0.1.0"`). Login screen caption in `frontend/app.py` also still says `"Milestone 1"`.
- **Intent routing precedence edge cases:** In `backend/agents/supervisor.py`, `"policy"` markers are checked first (`classify_intent`). A query like `"What is the payroll policy?"` goes to `knowledge_agent` (desired), but a query containing incidental words like `"rules"` or `"allowed"` alongside personal data requests will always route to `knowledge_agent`.
- **Document/CV file cleanup on error:** In `backend/services/document_service.py`, if `ingest_document()` raises during extraction, the saved file remains on disk while the `HRDocument` row stays in the DB with `chunk_count=0`.
- **Document deletion leaves file on disk:** `delete_document()` removes ChromaDB chunks and the DB record, but does not delete the physical file from `HR_POLICIES_DIR`.
- **Leave approval concurrency:** On PostgreSQL, `decide_leave_request()` queries `LeaveBalance` without `SELECT ... FOR UPDATE`, creating a narrow race window if two approvers click Approve simultaneously on different requests for the same employee.
- **Local `data/demo_cvs/` / `data/hr_policies/` upload hygiene:** Uploaded files are written into the same directories holding starter seed files (`data/hr_policies/`, `data/demo_cvs/`), so running `git add .` could accidentally stage user-uploaded test files.

## Security & Configuration Considerations

- **Default secret key:** `backend/core/config.py` and `.env.example` contain placeholder `SECRET_KEY` values; production deployments must enforce a strong random secret and fail fast if unset.
- **Docker Compose defaults:** `docker-compose.yml` has default placeholder credentials (`hrpass_change_me`) and exposes backend `8000` and frontend `8501` directly without TLS/reverse proxy.
- **File upload size limits:** `upload_and_index_document()` and `upload_cv_and_create_application()` call `file.file.read()` without enforcing a maximum upload size.
- **SQLite vs. PostgreSQL behavior:** Local development runs on SQLite while Docker runs PostgreSQL 16; type/locking/timezone differences (`DateTime(timezone=True)`) have not been verified against live PostgreSQL.
- **Unrestricted `CORSMiddleware` methods/headers:** `allow_methods=["*"]` and `allow_headers=["*"]` are fine for local dev (`localhost:8501`), though should be tightened for non-local deployments.

## Deprecation Warnings & Technical Debt

- **PyMuPDF import warning:** `backend/rag/ingestion.py` and `tests/test_rag.py` use `import fitz`, which emits `FutureWarning: The fitz API is deprecated... Use import pymupdf instead`.
- **ChromaDB custom embedding warnings:** `DeterministicTestEmbedding` (`tests/test_rag.py`) and `EvalEmbeddingFunction` (`scripts/run_evaluation.py`) emit `DeprecationWarning` for missing `__init__` and `name()`.
- **ChromaDB OpenTelemetry warning:** Python 3.14 flags `asyncio.iscoroutinefunction` inside `chromadb/telemetry/opentelemetry/__init__.py`.
- **Starlette TestClient warning:** Emits deprecation warning asking for `httpx2` when running pytest.
- **Duplicate keyword-embedding test helpers:** `DeterministicTestEmbedding` and `EvalEmbeddingFunction` duplicate similar logic across `tests/test_rag.py` and `scripts/run_evaluation.py`.
- **Python version skew:** Local venv uses Python 3.14.5 while `backend/Dockerfile` and `frontend/Dockerfile` use `python:3.12-slim`.
- **No dependency lockfile or CI linter:** `requirements.txt` uses open lower bounds (`>=`), with no `ruff`/`mypy` checks or CI workflow.
