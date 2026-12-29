# Technology Stack

**Analysis Date:** 2026-12-29

## Languages

**Primary:**
- Python (local venv on Python 3.14.x; Dockerfiles target `python:3.12-slim`) - All backend APIs, LangGraph agents, RAG pipeline, Streamlit UI, scripts, and tests

**Secondary:**
- YAML / Dockerfile - Container orchestration (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`)
- JSON - Evaluation dataset and report (`data/seed_data/eval_scenarios.json`, `data/seed_data/eval_report.json`)
- Markdown / plain text - Documentation and fictional seed HR policies/CVs (`README.md`, `data/hr_policies/*.txt`, `data/demo_cvs/*.txt`)

## Runtime

**Environment:**
- Local virtual environment: `.venv/` (Python 3.14.5 observed in session logs)
- Container runtime target: `python:3.12-slim` (both `backend/Dockerfile` and `frontend/Dockerfile`)
- Package manager: `pip` with `requirements.txt` (no lockfile checked in)

## Frameworks

**Core Backend:**
- FastAPI (`fastapi>=0.115.0`) - REST API framework (`backend/main.py`, `backend/api/*.py`)
- Uvicorn (`uvicorn[standard]>=0.32.0`) - ASGI server (port `8000`)
- Pydantic v2 (`pydantic>=2.10.0`, `pydantic-settings>=2.6.0`, `email-validator>=2.2.0`) - Request/response schemas and `.env` settings (`backend/core/config.py`, `backend/database/schemas.py`)

**Frontend:**
- Streamlit (`streamlit>=1.40.0`) - Multi-view web dashboard (port `8501`, `frontend/app.py`)
- Plotly (`plotly>=5.24.0`) + Pandas (`pandas>=2.2.0`) - HR analytics KPIs and charts (`backend/services/analytics_service.py`, `frontend/pages/analytics.py`)

**AI, Agents & RAG:**
- LangGraph (`langgraph>=1.0.0`) - Compiled `StateGraph` supervisor orchestrating 6 specialist agents (`backend/agents/supervisor.py`)
- LangChain Text Splitters (`langchain-text-splitters>=0.3.0`) - `RecursiveCharacterTextSplitter` chunking (`backend/rag/ingestion.py`)
- ChromaDB (`chromadb>=1.0.0`) - Persistent local vector store (`backend/rag/embeddings.py`, `backend/rag/retrieval.py`)
- PyMuPDF (`pymupdf>=1.25.0`, imported as `fitz`) & `python-docx` (`python-docx>=1.1.2`) - PDF/DOCX extraction

**Database & Auth:**
- SQLAlchemy 2.0 (`sqlalchemy>=2.0.36`) - Declarative ORM (`backend/database/connection.py`, `backend/database/models.py`)
- `psycopg2-binary>=2.9.10` - PostgreSQL driver for Docker/production DB
- SQLite (`sqlite:///./hr_nexus.db`) - Default local development fallback
- `python-jose[cryptography]>=3.3.0` - JWT creation/verification (`HS256`)
- `argon2-cffi>=23.1.0` - Argon2 password hashing (`argon2.PasswordHasher`)

**HTTP & Utilities:**
- `httpx>=0.28.0` - Used by Streamlit `APIClient` (`frontend/api_client.py`) and Ollama client (`backend/services/llm_service.py`), both configured with `trust_env=False`
- `python-multipart>=0.0.17` - Multipart file uploads for HR policies and CVs
- `python-dotenv>=1.0.1` - Environment file support

**Testing:**
- Pytest (`pytest>=8.3.0`) configured via `pyproject.toml` (`pythonpath = ["."]`, `testpaths = ["tests"]`)

## Configuration

**Environment Variables (`.env.example` / `backend/core/config.py`):**
- App: `APP_NAME`, `ENVIRONMENT`, `API_BASE_URL`
- Security: `SECRET_KEY`, `ALGORITHM` (`HS256`), `ACCESS_TOKEN_EXPIRE_MINUTES` (`60`)
- Database: `DATABASE_URL` (defaults to `sqlite:///./hr_nexus.db`; Docker Compose sets `postgresql+psycopg2://...`)
- LLM: `OLLAMA_BASE_URL` (`http://localhost:11434`), `OLLAMA_MODEL` (`qwen2.5:3b`)
- RAG & Storage: `CHROMA_PERSIST_DIR` (`./chroma_db`), `CHROMA_COLLECTION_NAME` (`hr_policies`), `HR_POLICIES_DIR` (`./data/hr_policies`), `DEMO_CVS_DIR` (`./data/demo_cvs`), `EMBEDDING_MODEL_NAME` (`all-MiniLM-L6-v2`)

## Platform Requirements

**Local Development (observed):**
- Python 3.14.5 + Git installed
- PostgreSQL (`psql`), Docker, and Ollama are optional locally and were not installed on `PATH` during setup

**Containerized Stack (`docker-compose.yml`):**
- `db`: `postgres:16-alpine` (volume `postgres_data`)
- `ollama`: `ollama/ollama:latest` (volume `ollama_data`)
- `backend`: FastAPI on `8000:8000` (volumes `chroma_data`, `./data`)
- `frontend`: Streamlit on `8501:8501` (`API_BASE_URL=http://backend:8000`)
