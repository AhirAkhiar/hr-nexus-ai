from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import DocumentAccessLevel, User
from backend.database.schemas import HRDocumentRead
from backend.services import document_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/documents", tags=["HR Knowledge Base"])


@router.get("", response_model=list[HRDocumentRead])
def list_documents(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[HRDocumentRead]:
    """List HR policy documents authorized for the caller's role."""
    return document_service.list_authorized_documents(
        db, current_user, limit=limit, offset=offset
    )


@router.post(
    "/upload",
    response_model=HRDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form("policy"),
    access_level: DocumentAccessLevel = Form(DocumentAccessLevel.ALL_EMPLOYEES),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> HRDocumentRead:
    """Upload and index an HR policy document into ChromaDB."""
    return document_service.upload_and_index_document(
        db,
        current_user,
        file=file,
        title=title,
        category=category,
        access_level=access_level,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    """Delete an HR policy document and its indexed vector chunks (HR Admin only)."""
    document_service.delete_document(db, current_user, document_id)
