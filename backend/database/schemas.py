from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from backend.database.models import DocumentAccessLevel, UserRole


class Token(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Decoded claims stored in a JWT access token."""

    sub: str | None = None
    role: str | None = None


class LoginRequest(BaseModel):
    """Username and password payload for JSON login."""

    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1)


class DepartmentBase(BaseModel):
    """Shared department attributes."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None


class DepartmentCreate(DepartmentBase):
    """Payload to create a department."""


class DepartmentRead(DepartmentBase):
    """Department response model."""

    id: int
    model_config = ConfigDict(from_attributes=True)


class EmployeeBase(BaseModel):
    """Shared employee profile attributes."""

    employee_code: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    department_id: int | None = None
    manager_id: int | None = None
    designation: str | None = Field(default=None, max_length=100)
    joining_date: date | None = None
    status: str = Field(default="active", max_length=30)


class EmployeeCreate(EmployeeBase):
    """Payload to create a new employee."""


class EmployeeUpdate(BaseModel):
    """Payload for partial updates to an employee record."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    department_id: int | None = None
    manager_id: int | None = None
    designation: str | None = Field(default=None, max_length=100)
    joining_date: date | None = None
    status: str | None = Field(default=None, max_length=30)


class EmployeeRead(EmployeeBase):
    """Employee response model."""

    id: int
    department_name: str | None = None
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    """Payload to register a user account linked to an employee."""

    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole = UserRole.EMPLOYEE
    employee_id: int | None = None
    is_active: bool = True


class UserUpdate(BaseModel):
    """Payload for HR Admin updates to an existing user account."""

    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: UserRole | None = None
    is_active: bool | None = None


class PasswordChangeRequest(BaseModel):
    """Payload for an authenticated user to change their own password."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class PasswordChangeRequest(BaseModel):
    """Payload for an authenticated user to change their own password."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserRead(BaseModel):
    """Public user account representation (never exposes password hash)."""

    id: int
    employee_id: int | None = None
    username: str
    role: str
    is_active: bool
    created_at: datetime
    employee: EmployeeRead | None = None

    model_config = ConfigDict(from_attributes=True)


class AuditLogRead(BaseModel):
    """Audit log entry returned to authorized HR admins."""

    id: int
    user_id: int | None = None
    action: str
    entity_type: str
    entity_id: int | None = None
    details: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HRDocumentRead(BaseModel):
    """Metadata for an indexed HR knowledge base document."""

    id: int
    title: str
    category: str
    file_path: str
    access_level: DocumentAccessLevel
    chunk_count: int
    uploaded_by: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SourceReference(BaseModel):
    """Citation reference returned with grounded Knowledge Agent answers."""

    document_id: int | None = None
    title: str
    category: str
    chunk_index: int
    score: float
    excerpt: str


class ChatRequest(BaseModel):
    """User message sent to the AI assistant."""

    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: int | None = None


class ChatResponse(BaseModel):
    """Assistant reply with routing info, LLM status, and source citations."""

    conversation_id: int
    answer: str
    agent_name: str
    llm_used: bool
    sources: list[SourceReference] = Field(default_factory=list)


class MessageRead(BaseModel):
    """Persisted message inside a conversation."""

    id: int
    role: str
    content: str
    agent_name: str | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    created_at: datetime


class ConversationRead(BaseModel):
    """Conversation summary."""

    id: int
    title: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeaveTypeRead(BaseModel):
    """Leave category and annual allowance."""

    id: int
    name: str
    annual_allowance: int

    model_config = ConfigDict(from_attributes=True)


class LeaveBalanceRead(BaseModel):
    """Employee leave balance summary."""

    id: int
    employee_id: int
    leave_type_id: int
    leave_type_name: str
    year: int
    allocated: int
    used: int
    remaining: int


class LeaveRequestCreate(BaseModel):
    """Payload to submit a leave application."""

    leave_type_id: int
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=500)


class LeaveDecisionRequest(BaseModel):
    """Optional decision notes when approving or rejecting a leave request."""

    notes: str | None = Field(default=None, max_length=500)


class LeaveRequestRead(BaseModel):
    """Leave application details returned to authorized users."""

    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    leave_type_id: int
    leave_type_name: str
    start_date: date
    end_date: date
    days_requested: int
    reason: str | None = None
    status: str
    approver_id: int | None = None
    approver_name: str | None = None
    decision_notes: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class JobCreate(BaseModel):
    """Payload to open a recruitment job requisition."""

    title: str = Field(..., min_length=2, max_length=150)
    department_id: int | None = None
    hiring_manager_id: int | None = None
    description: str | None = None
    requirements: str | None = None
    status: str = Field(default="open", max_length=30)


class JobRead(BaseModel):
    """Job requisition details."""

    id: int
    title: str
    department_id: int | None = None
    department_name: str | None = None
    hiring_manager_id: int | None = None
    hiring_manager_name: str | None = None
    description: str | None = None
    requirements: str | None = None
    status: str
    created_at: datetime


class ApplicationStatusUpdate(BaseModel):
    """Recruiter review decision for a candidate application."""

    status: str = Field(..., min_length=2, max_length=30)
    recruiter_notes: str | None = Field(default=None, max_length=1000)


class ApplicationRead(BaseModel):
    """Candidate application with extracted CV skills and AI summary."""

    id: int
    candidate_id: int
    candidate_name: str
    candidate_email: str
    candidate_phone: str | None = None
    extracted_skills: list[str] = Field(default_factory=list)
    job_id: int
    job_title: str
    status: str
    ai_summary: str | None = None
    suggested_questions: list[str] = Field(default_factory=list)
    recruiter_notes: str | None = None
    created_at: datetime


class InterviewCreate(BaseModel):
    """Payload to schedule an interview for an application."""

    application_id: int
    scheduled_at: datetime
    interviewer_id: int | None = None
    feedback: str | None = None


class InterviewRead(BaseModel):
    """Scheduled interview details."""

    id: int
    application_id: int
    candidate_name: str
    job_title: str
    scheduled_at: datetime
    interviewer_id: int | None = None
    interviewer_name: str | None = None
    status: str
    feedback: str | None = None


class PayrollCreate(BaseModel):
    """Payload to generate a deterministic monthly payroll record (HR Admin only)."""

    employee_id: int
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    base_salary: float = Field(..., ge=0)
    allowances: float = Field(default=0.0, ge=0)
    deductions: float = Field(default=0.0, ge=0)
    notes: str | None = Field(default=None, max_length=500)


class PayrollRead(BaseModel):
    """Authorized payroll record with calculated net salary."""

    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    month: str
    base_salary: float
    allowances: float
    deductions: float
    net_salary: float
    notes: str | None = None
    created_at: datetime


class AttendanceRead(BaseModel):
    """Daily attendance record."""

    id: int
    employee_id: int
    employee_name: str
    date: date
    check_in: str | None = None
    check_out: str | None = None
    status: str


class AnalyticsOverview(BaseModel):
    """HR analytics KPI summary and Pandas-derived breakdown series."""

    scope: str
    total_employees: int
    active_employees: int
    pending_leave_requests: int
    open_positions: int
    active_applications: int
    attendance_rate_pct: float
    department_distribution: list[dict[str, object]] = Field(default_factory=list)
    leave_by_status: list[dict[str, object]] = Field(default_factory=list)
    recruitment_by_status: list[dict[str, object]] = Field(default_factory=list)
    attendance_summary: list[dict[str, object]] = Field(default_factory=list)


class AgentRunRead(BaseModel):
    """LangGraph agent execution telemetry entry."""

    id: int
    user_id: int
    conversation_id: int | None = None
    query: str
    selected_agent: str
    llm_used: bool
    source_count: int
    duration_ms: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AttendanceCheckInRequest(BaseModel):
    """Payload for daily employee check-in."""

    status: str = Field(default="present", pattern=r"^(present|remote)$")


class NotificationRead(BaseModel):
    """In-app notification entry."""

    id: int
    user_id: int
    title: str
    message: str
    category: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
