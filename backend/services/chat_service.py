import json
import time

from chromadb.api.models.Collection import Collection
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.agents.supervisor import route_user_query
from backend.database.models import AgentRun, Conversation, Message, User
from backend.database.schemas import (
    ChatResponse,
    MessageRead,
    SourceReference,
)
from backend.services.audit_service import record_audit_log


def list_user_conversations(db: Session, current_user: User) -> list[Conversation]:
    """Return conversations belonging only to the authenticated user."""
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.created_at.desc(), Conversation.id.desc())
        .all()
    )


def get_conversation_messages(
    db: Session, current_user: User, conversation_id: int
) -> list[MessageRead]:
    """Return messages for a conversation owned by the authenticated user."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    if conv.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this conversation.",
        )

    rows = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.id.asc())
        .all()
    )
    output: list[MessageRead] = []
    for row in rows:
        raw_sources = json.loads(row.sources_json) if row.sources_json else []
        output.append(
            MessageRead(
                id=row.id,
                role=row.role,
                content=row.content,
                agent_name=row.agent_name,
                sources=[SourceReference(**src) for src in raw_sources],
                created_at=row.created_at,
            )
        )
    return output


def handle_chat_message(
    db: Session,
    current_user: User,
    *,
    message_text: str,
    conversation_id: int | None = None,
    collection: Collection | None = None,
) -> ChatResponse:
    """Persist user message, run the Knowledge Agent, and persist assistant reply."""
    if conversation_id is not None:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id)
            .first()
        )
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        if conv.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to post to this conversation.",
            )
    else:
        title = message_text.strip()[:80] or "HR Chat"
        conv = Conversation(user_id=current_user.id, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=message_text.strip(),
    )
    db.add(user_msg)
    db.commit()

    started_at = time.perf_counter()
    result = route_user_query(
        db,
        current_user,
        message_text.strip(),
        collection=collection,
    )
    duration_ms = int((time.perf_counter() - started_at) * 1000)

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=result.answer,
        agent_name=result.agent_name,
        sources_json=json.dumps(result.sources),
    )
    db.add(assistant_msg)
    db.add(
        AgentRun(
            user_id=current_user.id,
            conversation_id=conv.id,
            query=message_text.strip(),
            selected_agent=result.agent_name,
            llm_used=result.llm_used,
            source_count=len(result.sources),
            duration_ms=duration_ms,
        )
    )
    db.commit()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="ai_chat_query",
        entity_type="conversation",
        entity_id=conv.id,
        details=f"Agent={result.agent_name}, llm_used={result.llm_used}, sources={len(result.sources)}",
    )

    return ChatResponse(
        conversation_id=conv.id,
        answer=result.answer,
        agent_name=result.agent_name,
        llm_used=result.llm_used,
        sources=[SourceReference(**src) for src in result.sources],
    )
