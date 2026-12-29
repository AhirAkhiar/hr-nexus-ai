# Coding Conventions

**Analysis Date:** 2026-12-29

## Naming Patterns

- **Files & Modules:** `snake_case.py` grouped by layer (`api/`, `services/`, `tools/`, `agents/`, `rag/`, `pages/`, `components/`).
- **Classes:** `PascalCase` — ORM models (`LeaveRequest`, `HRDocument`), Pydantic DTOs (`*Create`, `*Update`, `*Read`), Enums (`UserRole`, `DocumentAccessLevel`, `LeaveStatus`), Dataclasses (`*AgentResult`, `SupervisorResponse`).
- **Functions & Methods:** `snake_case` verbs (`list_authorized_*`, `get_authorized_*`, `serialize_*`, `_assert_*` for internal permission guards).
- **Constants:** `UPPER_SNAKE_CASE` (`SUPPORTED_EXTENSIONS`, `KNOWN_SKILLS`, `ALLOWED_APPLICATION_STATUSES`, `SYSTEM_PROMPT`).

## Typing & Schemas

- Modern Python 3.10+ union syntax (`str | None`, `list[dict[str, Any]]`) and SQLAlchemy 2.0 `Mapped[...]` + `mapped_column(...)`.
- Pydantic v2 `BaseModel` with `ConfigDict(from_attributes=True)` for direct ORM conversion where shapes match; explicit `serialize_*()` helpers when flattening related fields (e.g., `department_name`, `employee_code`).
- `HRGraphState` uses `TypedDict(total=False)` for incremental LangGraph node updates.

## Separation of Concerns

- **Thin API routers:** `backend/api/*.py` handle FastAPI dependencies, status codes, and parameter parsing, delegating all business logic and queries to `backend/services/*.py`.
- **Service-backed agent tools:** `backend/tools/*.py` call existing service functions rather than duplicating SQL or permission logic.
- **No direct DB access in frontend:** Streamlit pages call `APIClient` (`frontend/api_client.py`) and hold only `access_token`, `current_user`, and `active_conversation_id` in `st.session_state`.

## Security & Error Handling Patterns

- **Identity derivation:** User identity always comes from `Depends(get_current_active_user)` (JWT validated against active DB `User`), never from request payloads or LLM output.
- **RBAC guards:** Combination of route-level `Depends(require_roles(...))` and service-level checks (`can_view_employee`, `filter_authorized_employees`, `_assert_job_access`, `_assert_upload_permission`, self-approval block).
- **HTTP status conventions:**
  - `401` invalid/missing JWT or credentials
  - `403` RBAC / self-approval / unauthorized scope violations
  - `404` missing entity
  - `409` uniqueness conflict, overlapping leave dates, or re-deciding non-pending leave
  - `400` validation/business rule failures (weekend-only leave, insufficient balance, unsupported file extension, negative salary)
- **Audit logging:** Sensitive mutations and blocked access attempts call `record_audit_log()` (`backend/services/audit_service.py`) in the same service layer.
- **Untrusted document framing:** External policy/CV text sent to Ollama is wrapped in `<policy_context>` or `<cv_content>` tags with explicit system-prompt instructions to ignore embedded commands.

## Docstrings & Import Style

- Concise one-line docstrings on modules, classes, endpoints, and service helpers.
- `frontend/app.py` and `scripts/*.py` prepend `ROOT_DIR` to `sys.path` so they run reliably both as scripts and as modules.
- Standard 3-group imports (stdlib, third-party, local `backend.*` / `frontend.*`).
- No formatter/linter config (`ruff`, `black`, `mypy`) is currently present in `pyproject.toml`.
