export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export class SessionExpiredError extends Error {
  constructor() {
    super("Your session has expired. Please sign in again.");
    this.name = "SessionExpiredError";
  }
}

export interface Employee {
  id: number;
  employee_code: string;
  name: string;
  email: string;
  phone?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  manager_id?: number | null;
  designation?: string | null;
  joining_date?: string | null;
  status: string;
}

export interface UserProfile {
  id: number;
  employee_id?: number | null;
  username: string;
  role: "employee" | "manager" | "hr_admin";
  is_active: boolean;
  created_at: string;
  employee?: Employee | null;
}

export interface Department {
  id: number;
  name: string;
  description?: string | null;
}

export interface HRDocument {
  id: number;
  title: string;
  category: string;
  file_path: string;
  access_level: "all_employees" | "managers_and_hr" | "hr_only";
  chunk_count: number;
  created_at: string;
}

export interface LeaveBalance {
  id: number;
  employee_id: number;
  leave_type_id: number;
  leave_type_name: string;
  year: number;
  allocated: number;
  used: number;
  remaining: number;
}

export interface LeaveType {
  id: number;
  name: string;
  annual_allowance: number;
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  leave_type_id: number;
  leave_type_name: string;
  start_date: string;
  end_date: string;
  days_requested: number;
  reason?: string | null;
  status: "pending" | "approved" | "rejected";
  approver_name?: string | null;
  decision_notes?: string | null;
  created_at: string;
}

export interface Job {
  id: number;
  title: string;
  department_id?: number | null;
  department_name?: string | null;
  hiring_manager_id?: number | null;
  hiring_manager_name?: string | null;
  description?: string | null;
  requirements?: string | null;
  status: string;
}

export interface Application {
  id: number;
  candidate_id: number;
  candidate_name: string;
  candidate_email: string;
  candidate_phone?: string | null;
  extracted_skills: string[];
  job_id: number;
  job_title: string;
  status: string;
  ai_summary?: string | null;
  suggested_questions: string[];
  recruiter_notes?: string | null;
  created_at: string;
}

export interface PayrollRecord {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  month: string;
  base_salary: number;
  allowances: number;
  deductions: number;
  net_salary: number;
  notes?: string | null;
}

export interface AttendanceRecord {
  id: number;
  employee_id: number;
  employee_name: string;
  date: string;
  check_in?: string | null;
  check_out?: string | null;
  status: string;
}

export interface AnalyticsOverview {
  scope: string;
  total_employees: number;
  active_employees: number;
  pending_leave_requests: number;
  open_positions: number;
  active_applications: number;
  attendance_rate_pct: number;
  department_distribution: { department: string; count: number }[];
  leave_by_status: { status: string; count: number }[];
  recruitment_by_status: { status: string; count: number }[];
  attendance_summary: { status: string; count: number }[];
}

export interface NotificationItem {
  id: number;
  user_id: number;
  title: string;
  message: string;
  category: string;
  is_read: boolean;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  user_id?: number | null;
  action: string;
  entity_type: string;
  entity_id?: number | null;
  details?: string | null;
  created_at: string;
}

export interface Interview {
  id: number;
  application_id: number;
  candidate_name: string;
  job_title: string;
  scheduled_at: string;
  interviewer_id?: number | null;
  interviewer_name?: string | null;
  status: string;
  feedback?: string | null;
}

export interface SourceReference {
  document_id?: number | null;
  title: string;
  category: string;
  chunk_index: number;
  score: number;
  excerpt: string;
}

export interface Conversation {
  id: number;
  title: string;
  created_at: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  agent_name?: string | null;
  sources: SourceReference[];
  created_at: string;
}

export interface ChatReply {
  conversation_id: number;
  answer: string;
  agent_name: string;
  llm_used: boolean;
  sources: SourceReference[];
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (resp.status === 401 && token) {
    throw new SessionExpiredError();
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {
      /* ignore parse errors */
    }
    throw new Error(detail);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export const hrApi = {
  health: () => request<{ status: string; app: string }>("/health"),
  login: (username: string, password: string) =>
    request<{ access_token: string; token_type: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: (token: string) => request<UserProfile>("/api/auth/me", {}, token),
  users: (token: string) => request<UserProfile[]>("/api/auth/users", {}, token),
  createUser: (
    token: string,
    payload: {
      username: string;
      password: string;
      role: UserProfile["role"];
      employee_id?: number | null;
      is_active?: boolean;
    },
  ) =>
    request<UserProfile>(
      "/api/auth/users",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  updateUser: (
    token: string,
    id: number,
    payload: {
      password?: string;
      role?: UserProfile["role"];
      is_active?: boolean;
    },
  ) =>
    request<UserProfile>(
      `/api/auth/users/${id}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token,
    ),
  changePassword: (
    token: string,
    payload: { current_password: string; new_password: string },
  ) =>
    request<{ status: string; access_token: string; token_type: string }>(
      "/api/auth/change-password",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  employees: (token: string) =>
    request<Employee[]>("/api/employees?limit=100", {}, token),
  departments: (token: string) =>
    request<Department[]>("/api/departments", {}, token),
  createEmployee: (
    token: string,
    payload: {
      employee_code: string;
      name: string;
      email: string;
      phone?: string | null;
      department_id?: number | null;
      manager_id?: number | null;
      designation?: string | null;
      joining_date?: string | null;
      status?: string;
    },
  ) =>
    request<Employee>(
      "/api/employees",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  updateEmployee: (token: string, id: number, payload: Partial<Employee>) =>
    request<Employee>(
      `/api/employees/${id}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token,
    ),
  analytics: (token: string) =>
    request<AnalyticsOverview>("/api/analytics/overview", {}, token),
  leaveTypes: (token: string) =>
    request<LeaveType[]>("/api/leave/types", {}, token),
  leaveBalances: (token: string) =>
    request<LeaveBalance[]>("/api/leave/balances", {}, token),
  leaveRequests: (token: string) =>
    request<LeaveRequest[]>("/api/leave/requests?limit=100", {}, token),
  submitLeave: (
    token: string,
    payload: {
      leave_type_id: number;
      start_date: string;
      end_date: string;
      reason?: string;
    },
  ) =>
    request<LeaveRequest>(
      "/api/leave/requests",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  decideLeave: (
    token: string,
    id: number,
    approve: boolean,
    notes?: string,
  ) =>
    request<LeaveRequest>(
      `/api/leave/requests/${id}/${approve ? "approve" : "reject"}`,
      { method: "POST", body: JSON.stringify(notes ? { notes } : {}) },
      token,
    ),
  attendance: (token: string) =>
    request<AttendanceRecord[]>("/api/attendance?limit=100", {}, token),
  checkIn: (token: string, status: "present" | "remote") =>
    request<AttendanceRecord>(
      "/api/attendance/check-in",
      { method: "POST", body: JSON.stringify({ status }) },
      token,
    ),
  checkOut: (token: string) =>
    request<AttendanceRecord>("/api/attendance/check-out", { method: "POST" }, token),
  jobs: (token: string) =>
    request<Job[]>("/api/recruitment/jobs", {}, token),
  createJob: (
    token: string,
    payload: {
      title: string;
      department_id?: number | null;
      hiring_manager_id?: number | null;
      description?: string | null;
      requirements?: string | null;
      status?: string;
    },
  ) =>
    request<Job>(
      "/api/recruitment/jobs",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  applications: (token: string) =>
    request<Application[]>("/api/recruitment/applications?limit=100", {}, token),
  uploadCv: (
    token: string,
    payload: {
      file: File;
      job_id: number;
      candidate_name: string;
      candidate_email: string;
      candidate_phone?: string;
    },
  ) => {
    const formData = new FormData();
    formData.append("file", payload.file);
    formData.append("job_id", String(payload.job_id));
    formData.append("candidate_name", payload.candidate_name);
    formData.append("candidate_email", payload.candidate_email);
    if (payload.candidate_phone) {
      formData.append("candidate_phone", payload.candidate_phone);
    }
    return request<Application>(
      "/api/recruitment/applications/upload-cv",
      { method: "POST", body: formData },
      token,
    );
  },
  updateApplicationStatus: (
    token: string,
    id: number,
    status: string,
    recruiter_notes?: string,
  ) =>
    request<Application>(
      `/api/recruitment/applications/${id}/status`,
      { method: "PATCH", body: JSON.stringify({ status, recruiter_notes }) },
      token,
    ),
  interviews: (token: string) =>
    request<Interview[]>("/api/recruitment/interviews", {}, token),
  scheduleInterview: (
    token: string,
    payload: {
      application_id: number;
      scheduled_at: string;
      interviewer_id?: number | null;
      feedback?: string | null;
    },
  ) =>
    request<Interview>(
      "/api/recruitment/interviews",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  auditLogs: (token: string, limit = 100) =>
    request<AuditLogItem[]>(`/api/auth/audit-logs?limit=${limit}`, {}, token),
  payroll: (token: string) =>
    request<PayrollRecord[]>("/api/payroll?limit=100", {}, token),
  createPayroll: (
    token: string,
    payload: {
      employee_id: number;
      month: string;
      base_salary: number;
      allowances: number;
      deductions: number;
      notes?: string | null;
    },
  ) =>
    request<PayrollRecord>(
      "/api/payroll",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),
  documents: (token: string) =>
    request<HRDocument[]>("/api/documents?limit=100", {}, token),
  uploadDocument: (
    token: string,
    payload: {
      file: File;
      title: string;
      category: string;
      access_level: HRDocument["access_level"];
    },
  ) => {
    const formData = new FormData();
    formData.append("file", payload.file);
    formData.append("title", payload.title);
    formData.append("category", payload.category);
    formData.append("access_level", payload.access_level);
    return request<HRDocument>(
      "/api/documents/upload",
      { method: "POST", body: formData },
      token,
    );
  },
  deleteDocument: (token: string, id: number) =>
    request<void>(`/api/documents/${id}`, { method: "DELETE" }, token),
  notifications: (token: string) =>
    request<NotificationItem[]>("/api/notifications?limit=20", {}, token),
  markAllRead: (token: string) =>
    request<{ marked_read: number }>(
      "/api/notifications/read-all",
      { method: "POST" },
      token,
    ),
  conversations: (token: string) =>
    request<Conversation[]>("/api/chat/conversations", {}, token),
  messages: (token: string, conversationId: number) =>
    request<ChatMessage[]>(
      `/api/chat/conversations/${conversationId}/messages`,
      {},
      token,
    ),
  sendChat: (token: string, message: string, conversation_id?: number | null) =>
    request<ChatReply>(
      "/api/chat",
      {
        method: "POST",
        body: JSON.stringify({
          message,
          ...(conversation_id ? { conversation_id } : {}),
        }),
      },
      token,
    ),
  chatStatus: (token: string) =>
    request<{ ollama_reachable: boolean; detail: string }>(
      "/api/chat/status",
      {},
      token,
    ),
};
