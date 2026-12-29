from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.database.schemas import NotificationRead
from backend.services import notification_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationRead])
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[NotificationRead]:
    """Return notifications belonging to the authenticated user."""
    return notification_service.list_user_notifications(
        db, current_user, unread_only=unread_only, limit=limit, offset=offset
    )


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, int]:
    """Return unread notification count for the authenticated user."""
    return {"unread_count": notification_service.count_unread_notifications(db, current_user)}


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> NotificationRead:
    """Mark one notification as read."""
    return notification_service.mark_notification_read(
        db, current_user, notification_id
    )


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, int]:
    """Mark all unread notifications for the caller as read."""
    count = notification_service.mark_all_notifications_read(db, current_user)
    return {"marked_read": count}
