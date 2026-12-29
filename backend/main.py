from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import (
    analytics,
    attendance,
    auth,
    chat,
    documents,
    employees,
    leave,
    notifications,
    payroll,
    recruitment,
)
from backend.core.config import get_settings
from backend.database.connection import init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on application startup."""
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Agentic AI-powered Human Resource Management Platform API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(leave.router)
app.include_router(recruitment.router)
app.include_router(payroll.router)
app.include_router(analytics.router)
app.include_router(attendance.router)
app.include_router(notifications.router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Simple readiness endpoint for local monitoring and frontend checks."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }
