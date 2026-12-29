from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.database.models import Employee, Notification, User, UserRole


def create_notification(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    category: str = "info",
) -> Notification:
    """Create and persist an in-app notification for a target user."""
    notif = Notification(
        user_id=user_id,
        title=title[:150],
        message=message,
        category=category[:40],
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def notify_employee(
    db: Session,
    *,
    employee_id: int,
    title: str,
    message: str,
    category: str = "info",
) -> Notification | None:
    """Create a notification for the user account linked to an employee, if any."""
    user = db.query(User).filter(User.employee_id == employee_id).first()
    if user is None:
        return None
    return create_notification(
        db, user_id=user.id, title=title, message=message, category=category
    )


def notify_approvers_for_employee(
    db: Session,
    *,
    employee: Employee,
    title: str,
    message: str,
    category: str = "leave",
) -> None:
    """Notify the employee's manager (if linked) or all active HR Admins."""
    notified_user_ids: set[int] = set()
    if employee.manager_id is not None:
        mgr_user = (
            db.query(User)
            .filter(User.employee_id == employee.manager_id, User.is_active.is_(True))
            .first()
        )
        if mgr_user is not None:
            notified_user_ids.add(mgr_user.id)

    if not notified_user_ids:
        admins = (
            db.query(User)
            .filter(User.role == UserRole.HR_ADMIN.value, User.is_active.is_(True))
            .all()
        )
        for admin in admins:
            if admin.employee_id != employee.id:
                notified_user_ids.add(admin.id)

    for uid in notified_user_ids:
        db.add(
            Notification(
                user_id=uid,
                title=title[:150],
                message=message,
                category=category[:40],
                is_read=False,
            )
        )
    if notified_user_ids:
        db.commit()


def list_user_notifications(
    db: Session,
    current_user: User,
    *,
    unread_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[Notification]:
    """Return notifications owned by the authenticated user."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )


def count_unread_notifications(db: Session, current_user: User) -> int:
    """Return unread notification count for the authenticated user."""
    return (
        db.query(Notification)
        .filter(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .count()
    )


def mark_notification_read(
    db: Session, current_user: User, notification_id: int
) -> Notification:
    """Mark a single notification owned by the user as read."""
    notif = (
        db.query(Notification).filter(Notification.id == notification_id).first()
    )
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if notif.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify this notification.",
        )
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


def mark_all_notifications_read(db: Session, current_user: User) -> int:
    """Mark all unread notifications for the user as read."""
    updated = (
        db.query(Notification)
        .filter(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .update({"is_read": True}, synchronize_session=False)
    )
    db.commit()
    return int(updated)
