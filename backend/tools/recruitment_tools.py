from sqlalchemy.orm import Session

from backend.database.models import User
from backend.database.schemas import ApplicationRead, InterviewRead, JobRead
from backend.services import recruitment_service


def list_jobs(db: Session, current_user: User) -> list[JobRead]:
    """Return authorized recruitment job requisitions."""
    return recruitment_service.list_authorized_jobs(db, current_user)


def list_applications(
    db: Session, current_user: User, job_id: int | None = None
) -> list[ApplicationRead]:
    """Return authorized candidate applications."""
    return recruitment_service.list_authorized_applications(
        db, current_user, job_id=job_id
    )


def list_interviews(db: Session, current_user: User) -> list[InterviewRead]:
    """Return authorized scheduled interviews."""
    return recruitment_service.list_authorized_interviews(db, current_user)
