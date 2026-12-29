from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    APP_NAME: str = "HR Nexus AI"
    ENVIRONMENT: str = "development"
    API_BASE_URL: str = "http://127.0.0.1:8000"

    SECRET_KEY: str = "dev-insecure-secret-key-change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    DATABASE_URL: str = "sqlite:///./hr_nexus.db"

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"

    # Optional Cloud LLM providers (used automatically when API key is set)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Optional Cloud LLM providers (used automatically when API key is set)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"

    CHROMA_PERSIST_DIR: str = "./chroma_db"
    CHROMA_COLLECTION_NAME: str = "hr_policies"
    HR_POLICIES_DIR: str = "./data/hr_policies"
    DEMO_CVS_DIR: str = "./data/demo_cvs"
    UPLOAD_POLICIES_DIR: str = "./data/uploads/policies"
    UPLOAD_CVS_DIR: str = "./data/uploads/cvs"
    MAX_UPLOAD_SIZE_MB: int = 10
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
