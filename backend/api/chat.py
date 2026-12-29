from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.permissions import require_roles
from backend.database.connection import get_db
from backend.database.models import AgentRun, User, UserRole
from backend.database.schemas import (
    AgentRunRead,
    ChatRequest,
    ChatResponse,
    ConversationRead,
    MessageRead,
)
from backend.services import chat_service
from backend.services.auth_service import get_current_active_user
from backend.services.llm_service import check_ollama_status

router = APIRouter(prefix="/api/chat", tags=["AI Assistant"])


@router.get("/status")
def ollama_status(
    _: User = Depends(get_current_active_user),
) -> dict[str, object]:
    """Report whether the local Ollama LLM runtime is reachable."""
    ready, detail = check_ollama_status()
    return {"ollama_reachable": ready, "detail": detail}


@router.get("/conversations", response_model=list[ConversationRead])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[ConversationRead]:
    """List conversations belonging to the authenticated user."""
    return chat_service.list_user_conversations(db, current_user)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageRead],
)
def read_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[MessageRead]:
    """Return messages for a conversation owned by the authenticated user."""
    return chat_service.get_conversation_messages(db, current_user, conversation_id)


@router.post("", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ChatResponse:
    """Send a question to the HR AI Assistant and persist the conversation."""
    return chat_service.handle_chat_message(
        db,
        current_user,
        message_text=payload.message,
        conversation_id=payload.conversation_id,
    )


@router.get("/agent-runs", response_model=list[AgentRunRead])
def list_agent_runs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> list[AgentRun]:
    """Return recent LangGraph agent execution telemetry (HR Admin only)."""
    capped_limit = max(1, min(limit, 200))
    return (
        db.query(AgentRun)
        .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
        .limit(capped_limit)
        .all()
    )
