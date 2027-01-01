-- HR Nexus AI — Supabase (PostgreSQL) Schema
-- Paste this entire script into Supabase Dashboard -> SQL Editor -> New query -> Run.
-- Matches all 19 SQLAlchemy ORM models in backend/database/models.py.

BEGIN;

CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS employees (
    id SERIAL PRIMARY KEY,
    employee_code VARCHAR(30) UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    phone VARCHAR(30),
    department_id INTEGER REFERENCES departments(id),
    manager_id INTEGER REFERENCES employees(id),
    designation VARCHAR(100),
    joining_date DATE,
    status VARCHAR(30) NOT NULL DEFAULT 'active'
);
CREATE INDEX IF NOT EXISTS ix_employees_employee_code ON employees(employee_code);
CREATE INDEX IF NOT EXISTS ix_employees_email ON employees(email);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER UNIQUE REFERENCES employees(id),
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'employee',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_users_username ON users(username);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    entity_id INTEGER,
    details TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hr_documents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(80) NOT NULL DEFAULT 'policy',
    file_path TEXT NOT NULL,
    access_level VARCHAR(40) NOT NULL DEFAULT 'all_employees',
    chunk_count INTEGER NOT NULL DEFAULT 0,
    uploaded_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    title VARCHAR(200) NOT NULL DEFAULT 'HR Chat',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(30) NOT NULL,
    content TEXT NOT NULL,
    agent_name VARCHAR(80),
    sources_json TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leave_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    annual_allowance INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS leave_balances (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
    year INTEGER NOT NULL,
    allocated INTEGER NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT uq_leave_balance_year UNIQUE (employee_id, leave_type_id, year)
);
CREATE INDEX IF NOT EXISTS ix_leave_balances_employee_id ON leave_balances(employee_id);

CREATE TABLE IF NOT EXISTS leave_requests (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    days_requested INTEGER NOT NULL,
    reason TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    approver_id INTEGER REFERENCES employees(id),
    decision_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    decided_at TIMESTAMPTZ,
    CONSTRAINT ck_leave_end_after_start CHECK (end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS ix_leave_requests_employee_id ON leave_requests(employee_id);

CREATE TABLE IF NOT EXISTS approvals (
    id SERIAL PRIMARY KEY,
    requester_id INTEGER NOT NULL REFERENCES employees(id),
    approver_id INTEGER REFERENCES employees(id),
    action_type VARCHAR(60) NOT NULL,
    entity_id INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    decision_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    department_id INTEGER REFERENCES departments(id),
    hiring_manager_id INTEGER REFERENCES employees(id),
    description TEXT,
    requirements TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'open',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS candidates (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(40),
    resume_path TEXT,
    extracted_skills TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_candidates_email ON candidates(email);

CREATE TABLE IF NOT EXISTS applications (
    id SERIAL PRIMARY KEY,
    candidate_id INTEGER NOT NULL REFERENCES candidates(id),
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    status VARCHAR(30) NOT NULL DEFAULT 'received',
    ai_summary TEXT,
    suggested_questions TEXT,
    recruiter_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS interviews (
    id SERIAL PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    scheduled_at TIMESTAMPTZ NOT NULL,
    interviewer_id INTEGER REFERENCES employees(id),
    status VARCHAR(30) NOT NULL DEFAULT 'scheduled',
    feedback TEXT
);

CREATE TABLE IF NOT EXISTS payroll (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    month VARCHAR(7) NOT NULL,
    base_salary DOUBLE PRECISION NOT NULL,
    allowances DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    deductions DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    net_salary DOUBLE PRECISION NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_payroll_employee_month UNIQUE (employee_id, month)
);
CREATE INDEX IF NOT EXISTS ix_payroll_employee_id ON payroll(employee_id);

CREATE TABLE IF NOT EXISTS attendance (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    date DATE NOT NULL,
    check_in VARCHAR(10),
    check_out VARCHAR(10),
    status VARCHAR(30) NOT NULL DEFAULT 'present',
    CONSTRAINT uq_attendance_employee_date UNIQUE (employee_id, date)
);
CREATE INDEX IF NOT EXISTS ix_attendance_employee_id ON attendance(employee_id);

CREATE TABLE IF NOT EXISTS agent_runs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    conversation_id INTEGER REFERENCES conversations(id),
    query TEXT NOT NULL,
    selected_agent VARCHAR(80) NOT NULL,
    llm_used BOOLEAN NOT NULL DEFAULT FALSE,
    source_count INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    category VARCHAR(40) NOT NULL DEFAULT 'info',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Covering indexes for foreign keys
CREATE INDEX IF NOT EXISTS ix_notifications_user_id ON notifications(user_id);
CREATE INDEX IF NOT EXISTS ix_agent_runs_conversation_id ON agent_runs(conversation_id);
CREATE INDEX IF NOT EXISTS ix_agent_runs_user_id ON agent_runs(user_id);
CREATE INDEX IF NOT EXISTS ix_applications_candidate_id ON applications(candidate_id);
CREATE INDEX IF NOT EXISTS ix_applications_job_id ON applications(job_id);
CREATE INDEX IF NOT EXISTS ix_approvals_approver_id ON approvals(approver_id);
CREATE INDEX IF NOT EXISTS ix_approvals_requester_id ON approvals(requester_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS ix_employees_department_id ON employees(department_id);
CREATE INDEX IF NOT EXISTS ix_employees_manager_id ON employees(manager_id);
CREATE INDEX IF NOT EXISTS ix_hr_documents_uploaded_by ON hr_documents(uploaded_by);
CREATE INDEX IF NOT EXISTS ix_interviews_application_id ON interviews(application_id);
CREATE INDEX IF NOT EXISTS ix_interviews_interviewer_id ON interviews(interviewer_id);
CREATE INDEX IF NOT EXISTS ix_jobs_department_id ON jobs(department_id);
CREATE INDEX IF NOT EXISTS ix_jobs_hiring_manager_id ON jobs(hiring_manager_id);
CREATE INDEX IF NOT EXISTS ix_leave_balances_leave_type_id ON leave_balances(leave_type_id);
CREATE INDEX IF NOT EXISTS ix_leave_requests_approver_id ON leave_requests(approver_id);
CREATE INDEX IF NOT EXISTS ix_leave_requests_leave_type_id ON leave_requests(leave_type_id);
CREATE INDEX IF NOT EXISTS ix_messages_conversation_id ON messages(conversation_id);

-- Row Level Security: with no policies defined, Supabase's public API roles
-- (anon, authenticated) are denied all rows. The backend must connect as the
-- table owner (the default "postgres" role), which bypasses RLS.
ALTER TABLE departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE hr_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_types ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE leave_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE interviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE payroll ENABLE ROW LEVEL SECURITY;
ALTER TABLE attendance ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

COMMIT;
