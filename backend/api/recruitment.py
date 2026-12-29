from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.database.schemas import (
    ApplicationRead,
    ApplicationStatusUpdate,
    InterviewCreate,
    InterviewRead,
    JobCreate,
    JobRead,
)
from backend.services import recruitment_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/recruitment", tags=["Recruitment & CV Screening"])


@router.get("/jobs", response_model=list[JobRead])
def list_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[JobRead]:
    """List authorized job positions."""
    return recruitment_service.list_authorized_jobs(db, current_user)


@router.post("/jobs", response_model=JobRead, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> JobRead:
    """Open a new recruitment job position."""
    return recruitment_service.create_job(db, current_user, payload)


@router.get("/applications", response_model=list[ApplicationRead])
def list_applications(
    job_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[ApplicationRead]:
    """List candidate applications authorized for the caller's role."""
    return recruitment_service.list_authorized_applications(
        db, current_user, job_id=job_id, limit=limit, offset=offset
    )


@router.post(
    "/applications/upload-cv",
    response_model=ApplicationRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_cv(
    file: UploadFile = File(...),
    job_id: int = Form(...),
    candidate_name: str = Form(...),
    candidate_email: str = Form(...),
    candidate_phone: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ApplicationRead:
    """Upload a candidate CV and generate a screening summary for human review."""
    return recruitment_service.upload_cv_and_create_application(
        db,
        current_user,
        file=file,
        job_id=job_id,
        candidate_name=candidate_name,
        candidate_email=candidate_email,
        candidate_phone=candidate_phone,
    )


@router.patch("/applications/{application_id}/status", response_model=ApplicationRead)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ApplicationRead:
    """Update a candidate's application status (human decision)."""
    return recruitment_service.update_application_status(
        db, current_user, application_id, payload
    )


@router.get("/interviews", response_model=list[InterviewRead])
def list_interviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[InterviewRead]:
    """List scheduled interviews authorized for the caller's role."""
    return recruitment_service.list_authorized_interviews(db, current_user)


@router.post(
    "/interviews",
    response_model=InterviewRead,
    status_code=status.HTTP_201_CREATED,
)
def schedule_interview(
    payload: InterviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> InterviewRead:
    """Schedule an interview for a candidate application."""
    return recruitment_service.schedule_interview(db, current_user, payload)
