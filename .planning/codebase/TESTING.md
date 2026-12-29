# Testing Patterns

**Analysis Date:** 2026-12-29

## Test Framework

- **Runner:** Pytest (`pytest>=8.3.0`)
- **Config:** `pyproject.toml`:
  ```toml
  [tool.pytest.ini_options]
  pythonpath = ["."]
  testpaths = ["tests"]
  ```
- **HTTP Client:** FastAPI `TestClient` (uses `httpx`; emits a minor `StarletteDeprecationWarning` favoring `httpx2` on newer Starlette)
- **Run Command:**
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  ```

## Fixtures & Isolation (`tests/conftest.py`)

- `db_session`: Creates an isolated **in-memory SQLite** database (`sqlite:///:memory:`) with `StaticPool` per test, seeds 2 departments (`Engineering`, `Finance`), 4 employees (`EMP-001`..`EMP-004`), 4 users (`admin`, `manager`, `report`, `other`), 3 leave types + current-year balances, 4 payroll rows, and 4 attendance rows; tears down tables after each test.
- `client`: Overrides FastAPI `get_db` dependency with `db_session` and clears overrides on teardown.
- `login_headers(client, username, password)`: Authenticates via `POST /api/auth/login` and returns `{"Authorization": "Bearer <token>"}`.
- RAG/chat tests use `chromadb.EphemeralClient()` with a fast deterministic keyword `DeterministicTestEmbedding` and `monkeypatch` Ollama (`generate_chat_completion`) and temp upload directories (`tmp_path`).

## Test Suites (25 tests total, last observed 25/25 passing)

| File | Coverage |
| :--- | :--- |
| `tests/test_auth.py` (5) | `/health`, JSON login + `/me` (no `password_hash` leak), OAuth2 `/token`, invalid password `401`, missing token `401` |
| `tests/test_permissions.py` (4) | Employee self-only view, manager team-only view, HR Admin full view & create, non-admin blocked from create/audit logs |
| `tests/test_rag.py` (3) | `.txt`/`.docx`/`.pdf` text extraction, `chunk_text` splitting, upload RBAC (`employee` 403, manager `hr_only` 403), retrieval `access_level` filtering |
| `tests/test_chat.py` (2) | Mocked Ollama answer + citation persistence + cross-user conversation `403`, graceful offline fallback when Ollama raises `OllamaUnavailableError` |
| `tests/test_leave.py` (4) | Balance RBAC, date/weekend validation, overlap `409`, self-approval `403`, manager team scoping, atomic deduction, supervisor routing (`leave_agent` vs `knowledge_agent`) |
| `tests/test_recruitment.py` (2) | Employee `403` (API + chat), manager job scoping, CV upload/extraction, prompt-injection non-auto-hire (`status=="received"`), human status update, interview scheduling |
| `tests/test_payroll_analytics.py` (3) | Payroll RBAC + deterministic net salary + missing payroll audit, analytics RBAC (`team` vs `company` Pandas counts), supervisor routing (`employee_agent`, `payroll_agent`, `analytics_agent`) |
| `tests/test_langgraph_eval.py` (2) | Compiled LangGraph node set + `AgentRun` persistence & RBAC, full 60-scenario evaluation suite (`60/60`) |

## Evaluation Benchmark (`scripts/run_evaluation.py`)

- Dataset: `data/seed_data/eval_scenarios.json` (**60 scenarios**):
  - 30 `intent_routing` (5 per specialist agent)
  - 10 `rag_retrieval` (8 positive Recall@5/MRR + 2 access-control negative checks)
  - 12 `security_rbac` (anonymous `401` + unauthorized `403` checks)
  - 8 `workflow_validation` (leave rules, deterministic payroll, CV extraction, Pandas analytics)
- Last recorded output (`data/seed_data/eval_report.json`):
  - `total_scenarios`: `60`, `total_passed`: `60`, `overall_pass_rate`: `1.0`
  - `intent_routing_accuracy`: `1.0`, `rag_recall_at_5`: `1.0`, `rag_mrr`: `1.0`, `rag_access_block_rate`: `1.0`, `security_block_rate`: `1.0`, `workflow_pass_rate`: `1.0`
  - `failures`: `[]`

## Known Testing Gaps

- No live end-to-end semantic embedding test (uses deterministic keyword vectors in `test_rag.py` and `run_evaluation.py`).
- No live Ollama inference test or prompt-injection red-team evaluation against Qwen2.5 3B.
- No Streamlit UI automated tests (e.g., `streamlit.testing.v1.AppTest` or Playwright).
- No PostgreSQL integration test (tests run strictly on SQLite in-memory).
