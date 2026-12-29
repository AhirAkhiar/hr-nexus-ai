# External Integrations

**Analysis Date:** 2026-12-29

## APIs & External Services

**Local LLM Inference — Ollama:**
- Purpose: Grounded policy answer generation (`backend/agents/knowledge_agent.py`) and advisory candidate CV screening summaries (`backend/services/recruitment_service.py`)
- Client: `backend/services/llm_service.py` using `httpx.Client(trust_env=False)`
- Endpoints called:
  - `GET {OLLAMA_BASE_URL}/api/tags` (2.5s timeout) — health/model presence check
  - `POST {OLLAMA_BASE_URL}/api/chat` (45.0s timeout, `stream=False`, `temperature=0.2`)
- Auth: None (local network service)
- Resilience: Raises `OllamaUnavailableError` on connection/HTTP error or empty response; callers degrade gracefully to deterministic policy excerpts (`knowledge_agent.py`) or deterministic skill/question summaries (`recruitment_service.py`)

**Frontend → Backend REST API:**
- Client: `frontend/api_client.py` (`APIClient`), `httpx.Client(trust_env=False)` to bypass system proxy variables for `127.0.0.1`
- Base URL: `API_BASE_URL` env var (default `http://127.0.0.1:8000`; Docker `http://backend:8000`)
- Auth: `Authorization: Bearer <jwt>` obtained from `POST /api/auth/login`

## Data Storage

**Relational Database:**
- Engine: SQLAlchemy 2.0 (`backend/database/connection.py`)
- Default local: SQLite (`sqlite:///./hr_nexus.db`) with `check_same_thread=False`
- Containerized / production target: PostgreSQL 16 (`postgresql+psycopg2://...`) via `psycopg2-binary`
- Schema lifecycle: `Base.metadata.create_all(bind=engine)` called in FastAPI `lifespan` (`backend/main.py`) and `scripts/seed_database.py` (no Alembic migrations yet)

**Vector Database — ChromaDB:**
- Client: `chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)` (`backend/rag/embeddings.py`)
- Collection: `hr_policies` with `hnsw:space: cosine`
- Embedding function: Uses `SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL_NAME)` if `sentence_transformers` is installed; otherwise falls back to ChromaDB's built-in ONNX `DefaultEmbeddingFunction()` (`all-MiniLM-L6-v2`)
- Metadata filtering: Enforces `where={"access_level": {"$in": allowed_levels}}` plus secondary Python filtering in `backend/rag/retrieval.py`

**File Storage (Local Disk):**
- HR policy uploads: `HR_POLICIES_DIR` (`./data/hr_policies`), prefixed with 8-char UUID hex (`backend/services/document_service.py`)
- Candidate CV uploads: `DEMO_CVS_DIR` (`./data/demo_cvs`), prefixed with 8-char UUID hex (`backend/services/recruitment_service.py`)

## Authentication & Identity

**JWT + Argon2:**
- Password hashing: `argon2.PasswordHasher()` (`backend/services/auth_service.py`)
- Token signing: `python-jose` `jwt.encode` / `jwt.decode` with `SECRET_KEY`, `ALGORITHM` (`HS256`), `ACCESS_TOKEN_EXPIRE_MINUTES` (`60`)
- OAuth2 scheme: `OAuth2PasswordBearer(tokenUrl="/api/auth/token")` for Swagger UI compatibility
- JSON login endpoint: `POST /api/auth/login` used by Streamlit frontend

## Monitoring & Observability

- Health check: `GET /health` returns `status`, `app`, `environment`
- Security/HR audit trail: `audit_logs` table populated via `record_audit_log()` (`backend/services/audit_service.py`), viewable by `hr_admin` at `GET /api/auth/audit-logs`
- Agent telemetry: `agent_runs` table recording `user_id`, `conversation_id`, `query`, `selected_agent`, `llm_used`, `source_count`, `duration_ms` (`backend/services/chat_service.py`), viewable by `hr_admin` at `GET /api/chat/agent-runs`

## CI/CD & Cloud Services

- None configured (no `.github/workflows/`, cloud SDKs, SMTP/email services, or external webhooks)
