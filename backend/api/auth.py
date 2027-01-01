from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session, joinedload

from backend.core.permissions import require_roles
from backend.database.connection import get_db
from backend.database.models import AuditLog, Employee, User, UserRole
from backend.database.schemas import (
    AuditLogRead,
    LoginRequest,
    PasswordChangeRequest,
    Token,
    UserCreate,
    UserRead,
    UserUpdate,
)
from backend.services.audit_service import record_audit_log
from backend.services.auth_service import (
    authenticate_user,
    create_user_token,
    get_current_active_user,
    hash_password,
    verify_password,
)
from backend.services.employee_service import serialize_employee

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _issue_token_for_user(db: Session, username: str, password: str) -> Token:
    """Authenticate credentials, audit the attempt, and return a JWT token."""
    user = authenticate_user(db, username, password)
    if user is None:
        record_audit_log(
            db,
            user_id=None,
            action="login_failed",
            entity_type="user",
            details=f"Failed login attempt for username '{username}'",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_user_token(user)
    record_audit_log(
        db,
        user_id=user.id,
        action="login_success",
        entity_type="user",
        entity_id=user.id,
        details=f"Authenticated as role '{user.role}'",
    )
    return Token(access_token=access_token)


@router.post("/token", response_model=Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    """OAuth2 form-encoded login endpoint for Swagger UI and HTTP clients."""
    return _issue_token_for_user(db, form_data.username, form_data.password)


@router.post("/login", response_model=Token)
def login_json(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> Token:
    """JSON login endpoint used by the Streamlit frontend."""
    return _issue_token_for_user(db, payload.username, payload.password)


@router.get("/me", response_model=UserRead)
def read_current_user(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """Return the authenticated user's account and linked employee profile."""
    user = (
        db.query(User)
        .options(joinedload(User.employee).joinedload(Employee.department))
        .filter(User.id == current_user.id)
        .first()
    )
    assert user is not None
    return UserRead(
        id=user.id,
        employee_id=user.employee_id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        employee=serialize_employee(user.employee) if user.employee else None,
    )


@router.post(
    "/users",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> UserRead:
    """Create a user account (HR Admin only)."""
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists.",
        )

    if payload.employee_id is not None:
        employee = (
            db.query(Employee)
            .filter(Employee.id == payload.employee_id)
            .first()
        )
        if employee is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced employee does not exist.",
            )
        if (
            db.query(User)
            .filter(User.employee_id == payload.employee_id)
            .first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee already has a user account.",
            )

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role.value,
        employee_id=payload.employee_id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create_user",
        entity_type="user",
        entity_id=user.id,
        details=f"Created user '{user.username}' with role '{user.role}'",
    )
    return UserRead(
        id=user.id,
        employee_id=user.employee_id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        employee=serialize_employee(user.employee) if user.employee else None,
    )


@router.get("/users", response_model=list[UserRead])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> list[UserRead]:
    """List user accounts (HR Admin only, never exposes password hashes)."""
    users = (
        db.query(User)
        .options(joinedload(User.employee).joinedload(Employee.department))
        .order_by(User.id.asc())
        .all()
    )
    return [
        UserRead(
            id=u.id,
            employee_id=u.employee_id,
            username=u.username,
            role=u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            employee=serialize_employee(u.employee) if u.employee else None,
        )
        for u in users
    ]


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> UserRead:
    """Update a user's password, role, or active status (HR Admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    changes: list[str] = []
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
        changes.append("password_reset")
    if payload.role is not None:
        user.role = payload.role.value
        changes.append(f"role={payload.role.value}")
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes.append(f"is_active={payload.is_active}")

    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update_user",
        entity_type="user",
        entity_id=user.id,
        details=f"Updated user '{user.username}': {', '.join(changes) or 'no changes'}",
    )
    return UserRead(
        id=user.id,
        employee_id=user.employee_id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        employee=serialize_employee(user.employee) if user.employee else None,
    )


@router.post("/change-password", status_code=status.HTTP_200_OK)
def change_own_password(
    payload: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    """Change the caller's own password.

    Existing tokens stop working, so a replacement is returned for this session.
    """
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="change_password",
        entity_type="user",
        entity_id=current_user.id,
        details=f"User '{current_user.username}' changed their own password",
    )
    return {
        "status": "password_updated",
        "access_token": create_user_token(current_user),
        "token_type": "bearer",
    }


@router.get("/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.HR_ADMIN)),
) -> list[AuditLog]:
    """Return recent security and HR audit logs (HR Admin only)."""
    capped_limit = max(1, min(limit, 200))
    return (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(capped_limit)
        .all()
    )
