from datetime import datetime, timedelta, timezone
import hashlib
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.database.connection import get_db
from backend.database.models import Employee, User
from backend.database.schemas import TokenData

settings = get_settings()
password_hasher = PasswordHasher()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

# Employee statuses that end system access ("on_leave" staff keep theirs).
OFFBOARDED_EMPLOYEE_STATUSES = frozenset({"inactive", "terminated", "resigned"})


def is_offboarded_status(employee_status: str | None) -> bool:
    """Return True if an employee status means system access has ended."""
    return (employee_status or "").strip().lower() in OFFBOARDED_EMPLOYEE_STATUSES


def has_system_access(user: User) -> bool:
    """Return True if the account is enabled and any linked employee is not offboarded."""
    if not user.is_active:
        return False
    employee: Employee | None = user.employee
    return employee is None or not is_offboarded_status(employee.status)


def _password_fingerprint(user: User) -> str:
    """Derive a token claim that changes whenever the user's password changes."""
    return hmac.new(
        settings.SECRET_KEY.encode(), user.password_hash.encode(), hashlib.sha256
    ).hexdigest()[:32]


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    try:
        return password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def create_access_token(
    data: dict[str, str], expires_delta: timedelta | None = None
) -> str:
    """Create a signed JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_user_token(user: User) -> str:
    """Create an access token that stops working once the password changes."""
    return create_access_token(
        data={
            "sub": user.username,
            "role": user.role,
            "pwf": _password_fingerprint(user),
        }
    )


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """Validate credentials and return the active User, or None on failure."""
    user = db.query(User).filter(User.username == username).first()
    if user is None or not has_system_access(user):
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and return the authenticated user from a Bearer JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str | None = payload.get("sub")
        role: str | None = payload.get("role")
        if username is None:
            raise credentials_exception
        token_data = TokenData(sub=username, role=role)
    except JWTError as exc:
        raise credentials_exception from exc

    user = db.query(User).filter(User.username == token_data.sub).first()
    if user is None:
        raise credentials_exception
    fingerprint = str(payload.get("pwf") or "")
    if not hmac.compare_digest(
        fingerprint.encode(), _password_fingerprint(user).encode()
    ):
        raise credentials_exception
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user account is active."""
    if not has_system_access(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    return current_user
