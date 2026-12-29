from pathlib import Path
from uuid import uuid4

from chromadb.api.models.Collection import Collection
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.database.models import DocumentAccessLevel, HRDocument, User, UserRole
from backend.rag.ingestion import (
    SUPPORTED_EXTENSIONS,
    delete_document_chunks,
    ingest_document,
)
from backend.rag.retrieval import allowed_access_levels_for_role
from backend.services.audit_service import record_audit_log


def list_authorized_documents(
    db: Session,
    current_user: User,
    *,
    limit: int = 100,
    offset: int = 0,
) -> list[HRDocument]:
    """List HR documents visible to the authenticated user's role."""
    allowed_levels = allowed_access_levels_for_role(current_user.role)
    return (
        db.query(HRDocument)
        .filter(HRDocument.access_level.in_(allowed_levels))
        .order_by(HRDocument.created_at.desc(), HRDocument.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 200)))
        .all()
    )


def _assert_upload_permission(
    current_user: User, access_level: DocumentAccessLevel
) -> None:
    if current_user.role == UserRole.HR_ADMIN.value:
        return
    if current_user.role == UserRole.MANAGER.value:
        if access_level == DocumentAccessLevel.HR_ONLY:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers cannot upload HR-only restricted documents.",
            )
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Employees are not authorized to upload HR policy documents.",
    )


def _remove_uploaded_file(file_path_str: str, *, protect_dir: Path | None = None) -> None:
    """Safely delete an uploaded file on disk without removing starter seed files."""
    path = Path(file_path_str)
    if not path.exists():
        return
    if protect_dir is not None:
        try:
            if path.resolve().parent == protect_dir.resolve():
                # Starter seed documents live in HR_POLICIES_DIR; only delete UUID-prefixed uploads
                return
        except OSError:
            return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def upload_and_index_document(
    db: Session,
    current_user: User,
    *,
    file: UploadFile,
    title: str,
    category: str,
    access_level: DocumentAccessLevel,
    collection: Collection | None = None,
) -> HRDocument:
    """Save an uploaded HR document, create its DB record, and index chunks."""
    _assert_upload_permission(current_user, access_level)

    raw_name = Path(file.filename or "policy.txt").name
    suffix = Path(raw_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{suffix}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    settings = get_settings()
    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_MB", 10) * 1024 * 1024
    content_bytes = file.file.read(max_bytes + 1)
    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {getattr(settings, 'MAX_UPLOAD_SIZE_MB', 10)} MB.",
        )

    upload_dir_str = getattr(settings, "UPLOAD_POLICIES_DIR", None) or settings.HR_POLICIES_DIR
    target_dir = Path(upload_dir_str)
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex[:8]}_{raw_name}"
    dest_path = target_dir / safe_name
    dest_path.write_bytes(content_bytes)

    doc = HRDocument(
        title=title.strip() or raw_name,
        category=category.strip() or "policy",
        file_path=str(dest_path),
        access_level=access_level.value,
        uploaded_by=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        ingest_document(db, doc, collection=collection)
    except Exception as exc:
        db.delete(doc)
        db.commit()
        _remove_uploaded_file(str(dest_path))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse or index document: {exc}",
        ) from exc

    record_audit_log(
        db,
        user_id=current_user.id,
        action="upload_hr_document",
        entity_type="hr_document",
        entity_id=doc.id,
        details=f"Indexed '{doc.title}' ({doc.access_level}, {doc.chunk_count} chunks)",
    )
    return doc


def delete_document(
    db: Session,
    current_user: User,
    document_id: int,
    collection: Collection | None = None,
) -> None:
    """Delete an HR document, its vector chunks, and its uploaded file (HR Admin only)."""
    if current_user.role != UserRole.HR_ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR administrators can delete policy documents.",
        )
    doc = db.query(HRDocument).filter(HRDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="HR document not found.",
        )

    settings = get_settings()
    delete_document_chunks(doc.id, collection=collection)
    title = doc.title
    file_path = doc.file_path
    db.delete(doc)
    db.commit()

    _remove_uploaded_file(file_path, protect_dir=Path(settings.HR_POLICIES_DIR))

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete_hr_document",
        entity_type="hr_document",
        entity_id=document_id,
        details=f"Deleted '{title}'",
    )
