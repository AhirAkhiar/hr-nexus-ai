"use client";

import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import {
  AnimatePresence,
  MotionConfig,
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useTransform,
} from "motion/react";
import {
  ArrowRight,
  ArrowUp,
  Bell,
  Bot,
  CalendarClock,
  Check,
  Clock,
  Download,
  FileText,
  LayoutGrid,
  LogOut,
  Moon,
  Pencil,
  Plus,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Sun,
  Trash2,
  Upload,
  UserCheck,
  Users,
  Wallet,
  Briefcase,
  X,
  type LucideIcon,
} from "lucide-react";

import {
  CORBEL_STYLE,
  type CorbelPalette,
  type CorbelTheme,
} from "@/components/ui/corbel-styles";
import {
  SessionExpiredError,
  hrApi,
  type AnalyticsOverview,
  type Application,
  type AttendanceRecord,
  type AuditLogItem,
  type ChatMessage,
  type Conversation,
  type Department,
  type Employee,
  type HRDocument,
  type Interview,
  type Job,
  type LeaveBalance,
  type LeaveRequest,
  type LeaveType,
  type NotificationItem,
  type PayrollRecord,
  type UserProfile,
} from "@/lib/api";

type ViewId =
  | "dashboard"
  | "employees"
  | "leave"
  | "attendance"
  | "recruitment"
  | "payroll"
  | "assistant"
  | "documents"
  | "audit"
  | "settings";

const EXPO: [number, number, number, number] = [0.16, 1, 0.3, 1];
const IN_OUT: [number, number, number, number] = [0.65, 0, 0.35, 1];

const PALETTE_OPTS: { id: CorbelPalette; label: string; sw: string[] }[] = [
  { id: "mono", label: "Mono", sw: ["#121212", "#ffffff", "#e2e2de", "#a6a6a1"] },
  { id: "pastel", label: "Pastel", sw: ["#a9d2f1", "#a7e1ca", "#f1e08f", "#f6b4a3"] },
  { id: "ocean", label: "Ocean", sw: ["#173f5f", "#9fcbef", "#9fdce0", "#8fc6d6"] },
  { id: "sage", label: "Sage", sw: ["#234a3a", "#bfe0c4", "#ece2a8", "#e9c9a7"] },
];

const money2 = (n: number) =>
  `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

function downloadCsv(filename: string, headers: string[], rows: (string | number | null | undefined)[][]) {
  const esc = (v: string | number | null | undefined) => {
    const s = v == null ? "" : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = [headers.map(esc).join(","), ...rows.map((r) => r.map(esc).join(","))].join("\r\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

const initialsOf = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w.charAt(0).toUpperCase())
    .join("");

function Logo({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M4.5 3.5h15v4.2h-4.6v4.4h-4.4v4.4H6.6v4h-2.1z" fill="currentColor" />
    </svg>
  );
}

function Count({
  value,
  format = (n) => Math.round(n).toLocaleString("en-US"),
}: {
  value: number;
  format?: (n: number) => string;
}) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const c = animate(mv, value, { duration: 0.9, ease: [0.33, 1, 0.68, 1] });
    return () => c.stop();
  }, [value, reduce, mv]);
  return <motion.span>{text}</motion.span>;
}

function Gauge({ score }: { score: number }) {
  const id = useId().replace(/:/g, "");
  const reduce = useReducedMotion();
  const v = useMotionValue(0);
  useEffect(() => {
    if (reduce) {
      v.set(score);
      return;
    }
    const c = animate(v, score, { duration: 1.2, ease: IN_OUT });
    return () => c.stop();
  }, [score, reduce, v]);
  const len = useTransform(v, (x) => Math.max(0, Math.min(1, x / 100)));
  const kx = useTransform(v, (x) => 120 + 90 * Math.cos(Math.PI - (x / 100) * Math.PI));
  const ky = useTransform(v, (x) => 125 - 90 * Math.sin(Math.PI - (x / 100) * Math.PI));
  const txt = useTransform(v, (x) => String(Math.round(x)));
  return (
    <div className="relative mx-auto mt-1 w-full max-w-[270px]">
      <svg viewBox="0 0 240 136" className="block h-auto w-full overflow-visible">
        <defs>
          <linearGradient id={`${id}g`} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" style={{ stopColor: "var(--cb-c2)" }} />
            <stop offset="0.55" style={{ stopColor: "var(--cb-c1)" }} />
            <stop offset="1" style={{ stopColor: "var(--cb-c4)" }} />
          </linearGradient>
        </defs>
        <path
          d="M30 125 A90 90 0 0 1 210 125"
          fill="none"
          stroke="var(--cb-well)"
          strokeWidth={16}
          strokeLinecap="round"
        />
        <motion.path
          d="M30 125 A90 90 0 0 1 210 125"
          fill="none"
          stroke={`url(#${id}g)`}
          strokeWidth={16}
          strokeLinecap="round"
          style={{ pathLength: len }}
        />
        <motion.circle
          r={9}
          cx={kx}
          cy={ky}
          fill="var(--cb-surface)"
          stroke="var(--cb-primary)"
          strokeWidth={3}
        />
      </svg>
      <div className="absolute inset-x-0 bottom-0 grid justify-items-center gap-0.5">
        <motion.b className="text-[34px] font-semibold leading-none tracking-[-0.035em]">
          {txt}
        </motion.b>
        <small className="cb-faint text-xs">% attendance rate</small>
      </div>
    </div>
  );
}

function Avatar({ name, size = 34 }: { name: string; size?: number }) {
  const hue = (name.charCodeAt(0) * 37) % 360;
  return (
    <span
      className="cb-av"
      style={
        {
          ["--h" as string]: String(hue),
          width: size,
          height: size,
          fontSize: size <= 28 ? 11 : 12,
        } as React.CSSProperties
      }
    >
      {initialsOf(name) || "U"}
    </span>
  );
}

function KpiTile({
  tone,
  label,
  value,
  format,
  sub,
  actionLabel,
  onAction,
}: {
  tone: "sky" | "mint" | "lemon" | "coral";
  label: string;
  value: number;
  format?: (n: number) => string;
  sub: string;
  actionLabel: string;
  onAction: () => void;
}) {
  return (
    <motion.article
      className={`cb-tile cb-${tone} grid min-w-0 gap-3 px-5 pb-4 pt-[18px]`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, ease: EXPO }}
      whileHover={{ y: -3 }}
    >
      <h2 className="cb-muted text-[12.5px] font-semibold">{label}</h2>
      <div className="grid gap-1">
        <p className="text-[28px] font-semibold leading-[1.08] tracking-[-0.03em]">
          <Count value={value} format={format} />
        </p>
        <p className="cb-faint text-[12.5px]">{sub}</p>
      </div>
      <button
        type="button"
        onClick={onAction}
        className="cb-muted inline-flex items-center gap-1 border-t border-dashed border-[var(--cb-line-2)] pt-2.5 text-left text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current"
      >
        {actionLabel} <ArrowRight size={13} />
      </button>
    </motion.article>
  );
}

function RiseTitle({ text }: { text: string }) {
  return (
    <motion.h1
      key={text}
      className="text-[30px] font-semibold leading-[1.06] tracking-[-0.03em] lg:text-[36px]"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, ease: EXPO }}
    >
      {text}
    </motion.h1>
  );
}

export default function HRNexusApp() {
  const [theme, setTheme] = useState<CorbelTheme>("light");
  const [palette, setPalette] = useState<CorbelPalette>("mono");
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [view, setView] = useState<ViewId>("dashboard");
  const [backendOk, setBackendOk] = useState(false);
  const [todayIso, setTodayIso] = useState("");

  useEffect(() => {
    setTodayIso(new Date().toISOString().slice(0, 10));
  }, []);

  // Login form state
  const [username, setUsername] = useState("hr_admin");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);

  // Data state
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [userAccounts, setUserAccounts] = useState<UserProfile[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [leaveTypes, setLeaveTypes] = useState<LeaveType[]>([]);
  const [leaveBalances, setLeaveBalances] = useState<LeaveBalance[]>([]);
  const [leaveRequests, setLeaveRequests] = useState<LeaveRequest[]>([]);
  const [attendance, setAttendance] = useState<AttendanceRecord[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [payroll, setPayroll] = useState<PayrollRecord[]>([]);
  const [documents, setDocuments] = useState<HRDocument[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [interviewForm, setInterviewForm] = useState({
    application_id: "",
    scheduled_at: "",
    interviewer_id: "",
    feedback: "",
  });
  const [interviewSaving, setInterviewSaving] = useState(false);
  const [interviewError, setInterviewError] = useState<string | null>(null);
  const [bellOpen, setBellOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");

  // Employee Create/Edit modal state
  const [empModalOpen, setEmpModalOpen] = useState(false);
  const [editingEmpId, setEditingEmpId] = useState<number | null>(null);
  const [editingUserId, setEditingUserId] = useState<number | null>(null);
  const [empForm, setEmpForm] = useState({
    employee_code: "",
    name: "",
    email: "",
    phone: "",
    department_id: "",
    manager_id: "",
    designation: "",
    joining_date: "",
    status: "active",
    create_login: true,
    username: "",
    password: "",
    role: "employee" as UserProfile["role"],
  });
  const [empSaving, setEmpSaving] = useState(false);
  const [empError, setEmpError] = useState<string | null>(null);

  // Document Upload state
  const [docTitle, setDocTitle] = useState("");
  const [docCategory, setDocCategory] = useState("policy");
  const [docAccess, setDocAccess] =
    useState<HRDocument["access_level"]>("all_employees");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docUploading, setDocUploading] = useState(false);
  const [docError, setDocError] = useState<string | null>(null);
  const [docInputKey, setDocInputKey] = useState(0);

  // Recruitment Job & CV Upload state
  const [jobForm, setJobForm] = useState({
    title: "",
    department_id: "",
    requirements: "",
    description: "",
  });
  const [jobSaving, setJobSaving] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const [cvForm, setCvForm] = useState({
    job_id: "",
    candidate_name: "",
    candidate_email: "",
    candidate_phone: "",
  });
  const [cvFile, setCvFile] = useState<File | null>(null);
  const [cvInputKey, setCvInputKey] = useState(0);
  const [cvUploading, setCvUploading] = useState(false);
  const [cvError, setCvError] = useState<string | null>(null);

  // Payroll Create state
  const [payForm, setPayForm] = useState({
    employee_id: "",
    month: "",
    base_salary: "",
    allowances: "0",
    deductions: "0",
    notes: "",
  });
  const [paySaving, setPaySaving] = useState(false);
  const [payError, setPayError] = useState<string | null>(null);

  // Self-service Change Password state
  const [pwForm, setPwForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [pwSaving, setPwSaving] = useState(false);
  const [pwError, setPwError] = useState<string | null>(null);

  // Leave form
  const [leaveForm, setLeaveForm] = useState({
    leave_type_id: 1,
    start_date: "",
    end_date: "",
    reason: "",
  });

  // Chat state
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [ollamaDetail, setOllamaDetail] = useState("Checking...");

  // Toasts
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([]);
  const toast = useCallback((text: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t.slice(-2), { id, text }]);
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3000);
  }, []);

  const clearSession = useCallback(
    (msg?: string) => {
      setToken(null);
      setUser(null);
      window.localStorage.removeItem("hr_nexus_token");
      if (msg) setAuthError(msg);
    },
    [],
  );

  // Restore theme/palette/token on mount
  useEffect(() => {
    const savedTheme = window.localStorage.getItem("hr_nexus_theme") as CorbelTheme | null;
    const savedPalette = window.localStorage.getItem("hr_nexus_palette") as CorbelPalette | null;
    const savedToken = window.localStorage.getItem("hr_nexus_token");
    if (savedTheme === "light" || savedTheme === "dark") setTheme(savedTheme);
    if (savedPalette && ["mono", "pastel", "ocean", "sage"].includes(savedPalette)) {
      setPalette(savedPalette);
    }
    hrApi
      .health()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false));
    if (savedToken) {
      hrApi
        .me(savedToken)
        .then((profile) => {
          setToken(savedToken);
          setUser(profile);
        })
        .catch(() => {
          window.localStorage.removeItem("hr_nexus_token");
        });
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem("hr_nexus_theme", theme);
  }, [theme]);

  useEffect(() => {
    window.localStorage.setItem("hr_nexus_palette", palette);
  }, [palette]);

  const loadWorkspaceData = useCallback(
    async (tok: string, profile: UserProfile) => {
      try {
        const tasks: Promise<void>[] = [
          hrApi.employees(tok).then(setEmployees),
          hrApi.departments(tok).then(setDepartments),
          hrApi.leaveTypes(tok).then((types) => {
            setLeaveTypes(types);
            if (types.length > 0) {
              setLeaveForm((f) => ({ ...f, leave_type_id: f.leave_type_id || types[0].id }));
            }
          }),
          hrApi.leaveBalances(tok).then(setLeaveBalances),
          hrApi.leaveRequests(tok).then(setLeaveRequests),
          hrApi.attendance(tok).then(setAttendance),
          hrApi.payroll(tok).then(setPayroll),
          hrApi.documents(tok).then(setDocuments),
          hrApi.notifications(tok).then(setNotifications),
          hrApi.conversations(tok).then(setConversations),
          hrApi.chatStatus(tok).then((s) => setOllamaDetail(s.detail)),
        ];
        if (profile.role === "hr_admin" || profile.role === "manager") {
          tasks.push(hrApi.analytics(tok).then(setAnalytics));
          tasks.push(hrApi.jobs(tok).then(setJobs));
          tasks.push(hrApi.applications(tok).then(setApplications));
          tasks.push(hrApi.interviews(tok).then(setInterviews));
        }
        if (profile.role === "hr_admin") {
          tasks.push(hrApi.users(tok).then(setUserAccounts));
          tasks.push(hrApi.auditLogs(tok, 100).then(setAuditLogs));
        }
        await Promise.allSettled(tasks);
      } catch (err) {
        if (err instanceof SessionExpiredError) {
          clearSession(err.message);
        }
      }
    },
    [clearSession],
  );

  useEffect(() => {
    if (token && user) {
      loadWorkspaceData(token, user);
    }
  }, [token, user, loadWorkspaceData]);

  useEffect(() => {
    if (token && activeConvId) {
      hrApi
        .messages(token, activeConvId)
        .then(setMessages)
        .catch((err) => {
          if (err instanceof SessionExpiredError) clearSession(err.message);
        });
    } else {
      setMessages([]);
    }
  }, [token, activeConvId, clearSession]);

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    setAuthLoading(true);
    try {
      const { access_token } = await hrApi.login(username.trim(), password);
      const profile = await hrApi.me(access_token);
      window.localStorage.setItem("hr_nexus_token", access_token);
      setToken(access_token);
      setUser(profile);
      setPassword("");
      setView("dashboard");
      toast(`Welcome back, ${profile.employee?.name ?? profile.username}`);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setAuthLoading(false);
    }
  };

  const unreadCount = useMemo(
    () => notifications.filter((n) => !n.is_read).length,
    [notifications],
  );

  const navItems: { id: ViewId; label: string; icon: LucideIcon; badge?: number }[] = useMemo(() => {
    const isElevated = user?.role === "hr_admin" || user?.role === "manager";
    const pendingLeaves = leaveRequests.filter((r) => r.status === "pending").length;
    const base: { id: ViewId; label: string; icon: LucideIcon; badge?: number }[] = [
      { id: "dashboard", label: "Dashboard", icon: LayoutGrid },
      { id: "employees", label: "People", icon: Users },
      { id: "leave", label: "Leave", icon: CalendarClock, badge: pendingLeaves || undefined },
      { id: "attendance", label: "Attendance", icon: UserCheck },
    ];
    if (isElevated) {
      base.push({ id: "recruitment", label: "Hiring", icon: Briefcase });
    }
    base.push(
      { id: "payroll", label: "Payroll", icon: Wallet },
      { id: "assistant", label: "AI Chat", icon: Bot },
      { id: "documents", label: "Policies", icon: FileText },
    );
    if (user?.role === "hr_admin") {
      base.push({ id: "audit", label: "Audit Log", icon: ShieldCheck });
    }
    return base;
  }, [user, leaveRequests]);

  const myTodayAttendance = todayIso
    ? attendance.find((a) => a.employee_id === user?.employee_id && a.date === todayIso)
    : undefined;

  const userByEmployeeId = useMemo(() => {
    const map = new Map<number, UserProfile>();
    for (const acc of userAccounts) {
      if (acc.employee_id != null) map.set(acc.employee_id, acc);
    }
    return map;
  }, [userAccounts]);

  const openCreateEmployee = () => {
    setEditingEmpId(null);
    setEditingUserId(null);
    setEmpError(null);
    setEmpForm({
      employee_code: "",
      name: "",
      email: "",
      phone: "",
      department_id: departments[0] ? String(departments[0].id) : "",
      manager_id: "",
      designation: "",
      joining_date: todayIso,
      status: "active",
      create_login: true,
      username: "",
      password: "",
      role: "employee",
    });
    setEmpModalOpen(true);
  };

  const openEditEmployee = (emp: Employee) => {
    const existingAccount = userByEmployeeId.get(emp.id) ?? null;
    setEditingEmpId(emp.id);
    setEditingUserId(existingAccount ? existingAccount.id : null);
    setEmpError(null);
    setEmpForm({
      employee_code: emp.employee_code,
      name: emp.name,
      email: emp.email,
      phone: emp.phone ?? "",
      department_id: emp.department_id ? String(emp.department_id) : "",
      manager_id: emp.manager_id ? String(emp.manager_id) : "",
      designation: emp.designation ?? "",
      joining_date: emp.joining_date ?? "",
      status: emp.status ?? "active",
      create_login: !existingAccount,
      username: existingAccount?.username ?? "",
      password: "",
      role: existingAccount?.role ?? "employee",
    });
    setEmpModalOpen(true);
  };

  const handleEmployeeSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    setEmpError(null);

    const wantsNewLogin =
      (editingEmpId === null && empForm.create_login) ||
      (editingEmpId !== null && editingUserId === null && empForm.create_login);

    if (wantsNewLogin) {
      if (empForm.username.trim().length < 3) {
        setEmpError("Username must be at least 3 characters.");
        return;
      }
      if (empForm.password.length < 8) {
        setEmpError("Password must be at least 8 characters.");
        return;
      }
    }
    if (editingUserId !== null && empForm.password.length > 0 && empForm.password.length < 8) {
      setEmpError("New password must be at least 8 characters.");
      return;
    }

    setEmpSaving(true);
    try {
      const shared = {
        name: empForm.name.trim(),
        email: empForm.email.trim(),
        phone: empForm.phone.trim() || null,
        department_id: empForm.department_id ? Number(empForm.department_id) : null,
        manager_id: empForm.manager_id ? Number(empForm.manager_id) : null,
        designation: empForm.designation.trim() || null,
        joining_date: empForm.joining_date || null,
        status: empForm.status,
      };
      if (editingEmpId !== null) {
        await hrApi.updateEmployee(token, editingEmpId, shared);
        if (editingUserId !== null) {
          await hrApi.updateUser(token, editingUserId, {
            role: empForm.role,
            ...(empForm.password ? { password: empForm.password } : {}),
          });
          toast(
            empForm.password
              ? `Updated ${shared.name} & reset password`
              : `Updated ${shared.name}`,
          );
        } else if (wantsNewLogin) {
          await hrApi.createUser(token, {
            username: empForm.username.trim(),
            password: empForm.password,
            role: empForm.role,
            employee_id: editingEmpId,
          });
          toast(`Updated ${shared.name} & created login @${empForm.username.trim()}`);
        } else {
          toast(`Updated ${shared.name}`);
        }
      } else {
        const created = await hrApi.createEmployee(token, {
          employee_code: empForm.employee_code.trim(),
          ...shared,
        });
        if (wantsNewLogin) {
          try {
            await hrApi.createUser(token, {
              username: empForm.username.trim(),
              password: empForm.password,
              role: empForm.role,
              employee_id: created.id,
            });
            toast(`Added ${shared.name} with login @${empForm.username.trim()}`);
          } catch (userErr) {
            await loadWorkspaceData(token, user);
            setEditingEmpId(created.id);
            setEditingUserId(null);
            setEmpError(
              `Employee created, but login failed: ${
                userErr instanceof Error ? userErr.message : "unknown error"
              }`,
            );
            return;
          }
        } else {
          toast(`Added ${shared.name}`);
        }
      }
      setEmpModalOpen(false);
      await loadWorkspaceData(token, user);
    } catch (err) {
      setEmpError(err instanceof Error ? err.message : "Failed to save employee");
    } finally {
      setEmpSaving(false);
    }
  };

  const handleDocumentUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    if (!docFile) {
      setDocError("Please choose a PDF, DOCX, TXT, or MD file.");
      return;
    }
    if (docFile.size > 10 * 1024 * 1024) {
      setDocError("File exceeds the 10 MB upload limit.");
      return;
    }
    setDocError(null);
    setDocUploading(true);
    try {
      const uploaded = await hrApi.uploadDocument(token, {
        file: docFile,
        title: docTitle.trim(),
        category: docCategory.trim() || "policy",
        access_level: docAccess,
      });
      toast(`Uploaded & indexed "${uploaded.title}"`);
      setDocTitle("");
      setDocCategory("policy");
      setDocAccess("all_employees");
      setDocFile(null);
      setDocInputKey((k) => k + 1);
      await loadWorkspaceData(token, user);
    } catch (err) {
      setDocError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setDocUploading(false);
    }
  };

  const handleCreateJob = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    setJobError(null);
    setJobSaving(true);
    try {
      const created = await hrApi.createJob(token, {
        title: jobForm.title.trim(),
        department_id: jobForm.department_id ? Number(jobForm.department_id) : null,
        requirements: jobForm.requirements.trim() || null,
        description: jobForm.description.trim() || null,
        status: "open",
      });
      toast(`Opened job "${created.title}"`);
      setJobForm({ title: "", department_id: "", requirements: "", description: "" });
      setCvForm((f) => ({ ...f, job_id: f.job_id || String(created.id) }));
      await loadWorkspaceData(token, user);
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Failed to create job");
    } finally {
      setJobSaving(false);
    }
  };

  const handleUploadCv = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    if (!cvFile) {
      setCvError("Please attach a CV file (PDF, DOCX, TXT, or MD).");
      return;
    }
    const targetJobId = Number(cvForm.job_id || jobs[0]?.id || 0);
    if (!targetJobId) {
      setCvError("Please select or create a job requisition first.");
      return;
    }
    setCvError(null);
    setCvUploading(true);
    try {
      const app = await hrApi.uploadCv(token, {
        file: cvFile,
        job_id: targetJobId,
        candidate_name: cvForm.candidate_name.trim(),
        candidate_email: cvForm.candidate_email.trim(),
        candidate_phone: cvForm.candidate_phone.trim() || undefined,
      });
      toast(`Screened ${app.candidate_name}`);
      setCvForm({
        job_id: String(targetJobId),
        candidate_name: "",
        candidate_email: "",
        candidate_phone: "",
      });
      setCvFile(null);
      setCvInputKey((k) => k + 1);
      await loadWorkspaceData(token, user);
    } catch (err) {
      setCvError(err instanceof Error ? err.message : "CV upload failed");
    } finally {
      setCvUploading(false);
    }
  };

  const handleCreatePayroll = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    setPayError(null);
    const empId = Number(payForm.employee_id || employees[0]?.id || 0);
    if (!empId) {
      setPayError("Please select an employee.");
      return;
    }
    setPaySaving(true);
    try {
      const rec = await hrApi.createPayroll(token, {
        employee_id: empId,
        month: payForm.month.trim(),
        base_salary: Number(payForm.base_salary),
        allowances: Number(payForm.allowances || 0),
        deductions: Number(payForm.deductions || 0),
        notes: payForm.notes.trim() || null,
      });
      toast(`Added payroll for ${rec.employee_name} (${rec.month})`);
      setPayForm((f) => ({
        ...f,
        base_salary: "",
        allowances: "0",
        deductions: "0",
        notes: "",
      }));
      await loadWorkspaceData(token, user);
    } catch (err) {
      setPayError(err instanceof Error ? err.message : "Failed to save payroll");
    } finally {
      setPaySaving(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setPwError(null);
    if (pwForm.new_password.length < 8) {
      setPwError("New password must be at least 8 characters.");
      return;
    }
    if (pwForm.new_password !== pwForm.confirm_password) {
      setPwError("New passwords do not match.");
      return;
    }
    setPwSaving(true);
    try {
      const { access_token } = await hrApi.changePassword(token, {
        current_password: pwForm.current_password,
        new_password: pwForm.new_password,
      });
      // The old token is revoked by the password change; continue with the new one.
      window.localStorage.setItem("hr_nexus_token", access_token);
      setToken(access_token);
      setPwForm({ current_password: "", new_password: "", confirm_password: "" });
      toast("Password updated successfully");
    } catch (err) {
      setPwError(err instanceof Error ? err.message : "Failed to update password");
    } finally {
      setPwSaving(false);
    }
  };

  const handleScheduleInterview = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    const appId = Number(interviewForm.application_id || applications[0]?.id || 0);
    if (!appId) {
      setInterviewError("Select a candidate application first.");
      return;
    }
    if (!interviewForm.scheduled_at) {
      setInterviewError("Please choose a date and time.");
      return;
    }
    setInterviewError(null);
    setInterviewSaving(true);
    try {
      const iv = await hrApi.scheduleInterview(token, {
        application_id: appId,
        scheduled_at: new Date(interviewForm.scheduled_at).toISOString(),
        interviewer_id: interviewForm.interviewer_id
          ? Number(interviewForm.interviewer_id)
          : null,
        feedback: interviewForm.feedback.trim() || null,
      });
      toast(`Scheduled interview for ${iv.candidate_name}`);
      setInterviewForm((f) => ({ ...f, scheduled_at: "", feedback: "" }));
      await loadWorkspaceData(token, user);
    } catch (err) {
      setInterviewError(err instanceof Error ? err.message : "Failed to schedule interview");
    } finally {
      setInterviewSaving(false);
    }
  };

  const handleExportEmployeesCsv = () => {
    downloadCsv(
      `hr-nexus-employees-${todayIso || "export"}.csv`,
      ["Code", "Name", "Email", "Phone", "Department", "Designation", "Joining Date", "Status"],
      filteredEmployees.map((emp) => [
        emp.employee_code,
        emp.name,
        emp.email,
        emp.phone ?? "",
        emp.department_name ?? "",
        emp.designation ?? "",
        emp.joining_date ?? "",
        emp.status,
      ]),
    );
    toast(`Exported ${filteredEmployees.length} employee(s) to CSV`);
  };

  const handleExportPayrollCsv = () => {
    downloadCsv(
      `hr-nexus-payroll-${todayIso || "export"}.csv`,
      ["Employee Code", "Employee Name", "Month", "Base Salary", "Allowances", "Deductions", "Net Salary", "Notes"],
      payroll.map((p) => [
        p.employee_code,
        p.employee_name,
        p.month,
        p.base_salary.toFixed(2),
        p.allowances.toFixed(2),
        p.deductions.toFixed(2),
        p.net_salary.toFixed(2),
        p.notes ?? "",
      ]),
    );
    toast(`Exported ${payroll.length} payroll record(s) to CSV`);
  };

  const handleCheckIn = async (mode: "present" | "remote") => {
    if (!token || !user) return;
    try {
      await hrApi.checkIn(token, mode);
      toast(`Checked in (${mode})`);
      await loadWorkspaceData(token, user);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Check-in failed");
    }
  };

  const handleCheckOut = async () => {
    if (!token || !user) return;
    try {
      await hrApi.checkOut(token);
      toast("Checked out successfully");
      await loadWorkspaceData(token, user);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Check-out failed");
    }
  };

  const handleLeaveSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !user) return;
    try {
      const created = await hrApi.submitLeave(token, leaveForm);
      toast(`Submitted leave request #${created.id}`);
      setLeaveForm((f) => ({ ...f, start_date: "", end_date: "", reason: "" }));
      await loadWorkspaceData(token, user);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not submit leave");
    }
  };

  const handleLeaveDecision = async (id: number, approve: boolean) => {
    if (!token || !user) return;
    try {
      await hrApi.decideLeave(token, id, approve);
      toast(approve ? `Approved request #${id}` : `Rejected request #${id}`);
      await loadWorkspaceData(token, user);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Action failed");
    }
  };

  const handleSendChat = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !chatInput.trim() || chatBusy) return;
    const text = chatInput.trim();
    setChatInput("");
    setChatBusy(true);
    try {
      const reply = await hrApi.sendChat(token, text, activeConvId);
      setActiveConvId(reply.conversation_id);
      const [convs, msgs] = await Promise.all([
        hrApi.conversations(token),
        hrApi.messages(token, reply.conversation_id),
      ]);
      setConversations(convs);
      setMessages(msgs);
    } catch (err) {
      if (err instanceof SessionExpiredError) clearSession(err.message);
      else toast(err instanceof Error ? err.message : "Chat error");
    } finally {
      setChatBusy(false);
    }
  };

  // Filtered employees
  const filteredEmployees = employees.filter(
    (e) =>
      !searchQ.trim() ||
      `${e.name} ${e.employee_code} ${e.email} ${e.department_name ?? ""}`
        .toLowerCase()
        .includes(searchQ.trim().toLowerCase()),
  );

  const viewTitles: Record<ViewId, string> = {
    dashboard: "Dashboard",
    employees: "Employees",
    leave: "Leave Management",
    attendance: "Attendance",
    recruitment: "Recruitment",
    payroll: "Payroll",
    assistant: "AI Assistant",
    documents: "HR Policies",
    audit: "Audit Log",
    settings: "Settings",
  };

  // Unauthenticated Corbel-styled login screen
  if (!token || !user) {
    return (
      <MotionConfig reducedMotion="user">
        <div
          data-theme={theme}
          data-palette={palette}
          className="cb relative isolate flex min-h-screen w-full items-center justify-center p-4"
        >
          <style>{CORBEL_STYLE}</style>
          <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden">
            <i />
            <i />
            <i />
          </div>
          <motion.div
            className="cb-pane w-full max-w-[420px] p-7 sm:p-8"
            initial={{ opacity: 0, y: 20, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.65, ease: EXPO }}
          >
            <div className="mb-6 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="grid h-11 w-11 place-items-center rounded-[14px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]">
                  <Logo className="h-5 w-5" />
                </span>
                <div>
                  <h1 className="text-[20px] font-bold tracking-[-0.02em]">HR Nexus AI</h1>
                  <p className="cb-faint text-xs">
                    {backendOk ? "Connected · Supabase PostgreSQL" : "Backend offline (port 8000)"}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                className="cb-btn cb-btn-sm !px-2.5"
                aria-label="Toggle theme"
              >
                {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
              </button>
            </div>

            {authError && (
              <div className="mb-4 rounded-[14px] bg-[var(--cb-down-soft)] px-3.5 py-2.5 text-[13px] font-semibold text-[var(--cb-down)]">
                {authError}
              </div>
            )}

            <form onSubmit={handleLogin} className="grid gap-3.5">
              <label className="grid gap-1.5">
                <span className="cb-muted text-[12.5px] font-semibold">Username</span>
                <input
                  className="cb-input"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="hr_admin"
                  required
                />
              </label>
              <label className="grid gap-1.5">
                <span className="cb-muted text-[12.5px] font-semibold">Password</span>
                <input
                  className="cb-input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  required
                />
              </label>
              <button
                type="submit"
                disabled={authLoading}
                className="cb-btn cb-btn-ink mt-2 w-full"
              >
                {authLoading ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <div className="mt-5 border-t border-[var(--cb-line)] pt-4">
              <p className="cb-faint mb-2 text-[11.5px] font-semibold uppercase tracking-[0.06em]">
                Demo accounts
              </p>
              <div className="flex flex-wrap gap-1.5">
                {[
                  ["hr_admin", "AdminPass123!"],
                  ["eng_manager", "ManagerPass123!"],
                  ["sofia_dev", "EmployeePass123!"],
                ].map(([u, p]) => (
                  <button
                    key={u}
                    type="button"
                    onClick={() => {
                      setUsername(u);
                      setPassword(p);
                    }}
                    className="cb-well rounded-full px-3 py-1 text-xs font-semibold hover:opacity-80"
                  >
                    {u}
                  </button>
                ))}
              </div>
            </div>
          </motion.div>
        </div>
      </MotionConfig>
    );
  }

  const displayName = user.employee?.name ?? user.username;
  const maxDeptCount = Math.max(
    1,
    ...(analytics?.department_distribution.map((d) => d.count) ?? [1]),
  );

  return (
    <MotionConfig reducedMotion="user">
      <div
        data-theme={theme}
        data-palette={palette}
        className="cb relative isolate min-h-screen w-full overflow-x-clip lg:h-[100dvh] lg:overflow-hidden"
      >
        <style>{CORBEL_STYLE}</style>
        <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden lg:absolute">
          <i />
          <i />
          <i />
        </div>

        <div className="relative mx-auto flex w-full max-w-[100rem] flex-col lg:h-full">
          {/* Floating Left Dark Pill Dock (Corbel signature element) */}
          <div className="fixed inset-x-0 bottom-3 z-40 flex justify-center lg:absolute lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
            <motion.nav
              aria-label="Workspace tools"
              className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2"
              initial={{ opacity: 0, scale: 0.92 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, ease: EXPO }}
            >
              <button
                type="button"
                onClick={() => setView("dashboard")}
                aria-current={view === "dashboard" ? "page" : undefined}
                aria-label="Dashboard"
                className="cb-dock-btn"
              >
                <LayoutGrid size={18} />
              </button>
              <button
                type="button"
                onClick={() => setView("assistant")}
                aria-current={view === "assistant" ? "page" : undefined}
                aria-label="AI Assistant"
                className="cb-dock-btn"
              >
                <Bot size={18} />
              </button>
              <button
                type="button"
                onClick={() => setView("settings")}
                aria-current={view === "settings" ? "page" : undefined}
                aria-label="Settings"
                className="cb-dock-btn"
              >
                <Settings size={18} />
              </button>
              <span className="mx-1 my-2.5 w-px bg-white/15 lg:mx-2.5 lg:my-1 lg:h-px lg:w-auto" />
              <button
                type="button"
                onClick={() => setBellOpen((o) => !o)}
                aria-label="Notifications"
                aria-expanded={bellOpen}
                className="cb-dock-btn"
              >
                <Bell size={18} />
                {unreadCount > 0 && (
                  <span className="absolute right-[10px] top-[9px] h-2 w-2 rounded-full bg-[var(--cb-down)] shadow-[0_0_0_2px_var(--cb-dock)]" />
                )}
              </button>
              <button
                type="button"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                aria-label="Toggle theme"
                className="cb-dock-btn"
              >
                {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
              </button>
              <button
                type="button"
                onClick={() => clearSession()}
                aria-label="Sign out"
                className="cb-dock-btn"
              >
                <LogOut size={17} />
              </button>

              <AnimatePresence>
                {bellOpen && (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.95, y: 8 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.97 }}
                    className="cb-float absolute bottom-[calc(100%+12px)] left-1/2 z-50 w-[min(340px,calc(100vw-24px))] -translate-x-1/2 overflow-hidden rounded-[22px] text-[var(--cb-text)] lg:bottom-auto lg:left-[calc(100%+14px)] lg:top-1/2 lg:translate-x-0 lg:-translate-y-1/2"
                  >
                    <div className="flex items-center justify-between border-b border-[var(--cb-line)] px-4 py-3">
                      <b className="text-sm font-bold">Notifications</b>
                      <button
                        type="button"
                        onClick={async () => {
                          await hrApi.markAllRead(token);
                          setNotifications((ns) => ns.map((n) => ({ ...n, is_read: true })));
                          toast("All notifications marked read");
                        }}
                        className="text-xs font-semibold text-[var(--cb-primary-ink)] hover:underline"
                      >
                        Mark all read
                      </button>
                    </div>
                    <div className="max-h-72 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <p className="cb-faint p-4 text-center text-xs">All caught up.</p>
                      ) : (
                        notifications.map((n) => (
                          <div
                            key={n.id}
                            className={`border-b border-[var(--cb-line)] px-4 py-3 last:border-b-0 ${
                              !n.is_read ? "bg-[var(--cb-primary-soft)]/50" : ""
                            }`}
                          >
                            <p className="text-[13px] font-semibold">{n.title}</p>
                            <p className="cb-muted text-xs">{n.message}</p>
                          </div>
                        ))
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.nav>
          </div>

          {/* Top Bar with Gliding Pill Tabs */}
          <header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3.5 px-4 pb-3 pt-4 sm:px-6 lg:grid-cols-[auto_1fr_auto] lg:gap-5 lg:pb-5 lg:pl-[104px] lg:pr-7 lg:pt-[22px]">
            <button
              type="button"
              onClick={() => setView("dashboard")}
              className="inline-flex min-w-0 items-center gap-2.5 text-left"
            >
              <span className="grid h-10 w-10 flex-none place-items-center rounded-[13px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]">
                <Logo className="h-5 w-5" />
              </span>
              <span className="grid min-w-0 leading-[1.2]">
                <b className="truncate text-[17px] font-bold tracking-[-0.02em]">HR Nexus AI</b>
                <small className="cb-muted text-xs max-xl:hidden">Supabase · LangGraph</small>
              </span>
            </button>

            <nav className="cb-noscroll hidden max-w-full justify-self-center overflow-x-auto rounded-full bg-[var(--cb-glass)] p-1 shadow-[inset_0_0_0_1px_var(--cb-rim)] backdrop-blur-md lg:flex">
              {navItems.map((it) => {
                const active = view === it.id;
                return (
                  <button
                    key={it.id}
                    type="button"
                    onClick={() => setView(it.id)}
                    className={`relative inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-4 py-2 text-[13.5px] font-semibold transition-colors ${
                      active
                        ? "text-[var(--cb-on-pill)]"
                        : "cb-muted hover:text-[var(--cb-text)]"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="cb-top-pill"
                        className="absolute inset-0 rounded-full bg-[var(--cb-pill)]"
                        transition={{ duration: 0.42, ease: EXPO }}
                      />
                    )}
                    <span className="relative z-[1]">{it.label}</span>
                    {it.badge ? (
                      <span
                        className={`relative z-[1] min-w-5 rounded-full px-1.5 text-center text-[11px] font-bold leading-4 ${
                          active ? "bg-white/20" : "cb-well"
                        }`}
                      >
                        {it.badge}
                      </span>
                    ) : null}
                  </button>
                );
              })}
            </nav>

            <div className="flex items-center gap-2.5">
              <span className="hidden text-right leading-tight sm:grid">
                <b className="text-[13px] font-semibold">{displayName}</b>
                <small className="cb-faint text-[11.5px]">{user.role}</small>
              </span>
              <Avatar name={displayName} size={38} />
            </div>
          </header>

          {/* Main Scrollable Content */}
          <main className="cb-scroll min-w-0 flex-1 px-4 pb-28 sm:px-6 lg:overflow-y-auto lg:pb-10 lg:pl-[104px] lg:pr-7">
            {/* Page Heading Row */}
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <RiseTitle text={viewTitles[view]} />
              <div className="inline-flex h-[34px] items-center gap-2 rounded-full bg-[var(--cb-mint)] pl-3 pr-3.5 text-[13px] font-semibold text-[#14202a] [.cb[data-palette=mono][data-theme=dark]_&]:bg-[var(--cb-glass-2)] [.cb[data-palette=mono][data-theme=dark]_&]:text-[var(--cb-text)]">
                <span className="cb-ping relative h-[7px] w-[7px] rounded-full bg-current" />
                <span>{employees.length} visible people</span>
              </div>
            </div>

            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={view}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6, transition: { duration: 0.16 } }}
                transition={{ duration: 0.35, ease: EXPO }}
              >
                {/* DASHBOARD */}
                {view === "dashboard" && (
                  <div className="grid grid-cols-12 gap-4">
                    <section className="col-span-12 grid grid-cols-2 gap-4 lg:grid-cols-4">
                      <KpiTile
                        tone="sky"
                        label="Active Employees"
                        value={analytics?.active_employees ?? employees.length}
                        sub={analytics ? `Scope: ${analytics.scope}` : "Your profile"}
                        actionLabel="View people"
                        onAction={() => setView("employees")}
                      />
                      <KpiTile
                        tone="mint"
                        label="Leave Remaining"
                        value={leaveBalances.reduce((s, b) => s + b.remaining, 0)}
                        sub={`${leaveBalances.length} leave categories`}
                        actionLabel="Manage leave"
                        onAction={() => setView("leave")}
                      />
                      <KpiTile
                        tone="lemon"
                        label="Pending Leave"
                        value={
                          analytics?.pending_leave_requests ??
                          leaveRequests.filter((r) => r.status === "pending").length
                        }
                        sub="Awaiting approval"
                        actionLabel="Review queue"
                        onAction={() => setView("leave")}
                      />
                      <KpiTile
                        tone="coral"
                        label="Open Positions"
                        value={analytics?.open_positions ?? jobs.length}
                        sub={`${applications.length} applications`}
                        actionLabel={
                          user.role === "employee" ? "Ask AI" : "Open hiring"
                        }
                        onAction={() =>
                          setView(user.role === "employee" ? "assistant" : "recruitment")
                        }
                      />
                    </section>

                    {/* Ocean Gauge Card */}
                    <section className="cb-ocean col-span-12 flex flex-col justify-between p-5 lg:col-span-4">
                      <h2 className="text-[15px] font-semibold">Attendance health</h2>
                      <Gauge score={analytics?.attendance_rate_pct ?? 100} />
                      <div className="mt-4">
                        <p className="text-sm font-semibold">
                          {myTodayAttendance
                            ? `Checked in today at ${myTodayAttendance.check_in}`
                            : "Not checked in yet today"}
                        </p>
                        <button
                          type="button"
                          onClick={() => setView("attendance")}
                          className="mt-2 inline-flex items-center gap-1.5 text-[12.5px] font-semibold underline underline-offset-4 opacity-90 hover:opacity-100"
                        >
                          Open attendance <ArrowRight size={14} />
                        </button>
                      </div>
                    </section>

                    {/* Department Bar Chart (Hatched Corbel Style) */}
                    <section className="cb-pane col-span-12 p-5 lg:col-span-8">
                      <div className="mb-4 flex items-center justify-between">
                        <h2 className="text-[15px] font-semibold">Headcount by department</h2>
                        <span className="cb-faint text-xs">
                          Live from Supabase PostgreSQL
                        </span>
                      </div>
                      <div className="grid gap-3.5">
                        {(analytics?.department_distribution.length
                          ? analytics.department_distribution
                          : [
                              {
                                department: user.employee?.department_name ?? "Your Team",
                                count: employees.length || 1,
                              },
                            ]
                        ).map((d) => {
                          const w = Math.max(8, Math.round((d.count / maxDeptCount) * 100));
                          return (
                            <div key={d.department} className="grid gap-1.5">
                              <div className="flex justify-between text-[13px]">
                                <span className="font-semibold">{d.department}</span>
                                <span className="cb-muted font-semibold">
                                  {d.count} employee(s)
                                </span>
                              </div>
                              <div className="cb-well h-7 overflow-hidden rounded-full p-1">
                                <motion.div
                                  className="cb-hatch h-full rounded-full bg-[var(--cb-primary)]/15"
                                  initial={{ width: 0 }}
                                  animate={{ width: `${w}%` }}
                                  transition={{ duration: 0.75, ease: EXPO }}
                                  style={{ backgroundColor: "var(--cb-primary)" }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </section>

                    {/* Quick AI Prompt Card */}
                    <section className="cb-pane col-span-12 flex flex-wrap items-center justify-between gap-4 p-5">
                      <div>
                        <h2 className="text-[15px] font-semibold">
                          Ask HR Nexus AI (6-agent LangGraph supervisor)
                        </h2>
                        <p className="cb-faint text-[13px]">
                          Policy RAG, leave balances, payroll breakdowns, recruitment, and analytics.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setView("assistant")}
                        className="cb-btn cb-btn-ink"
                      >
                        <Bot size={16} /> Open AI Assistant
                      </button>
                    </section>
                  </div>
                )}

                {/* EMPLOYEES */}
                {view === "employees" && (
                  <div className="grid gap-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <label className="relative w-full max-w-[340px]">
                        <Search
                          size={16}
                          className="cb-faint pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2"
                        />
                        <input
                          className="cb-input rounded-full pl-10"
                          placeholder="Search name, code, email or department"
                          value={searchQ}
                          onChange={(e) => setSearchQ(e.target.value)}
                        />
                      </label>
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="cb-faint text-xs font-semibold">
                          Role scope: {user.role}
                        </span>
                        <button
                          type="button"
                          onClick={handleExportEmployeesCsv}
                          className="cb-btn cb-btn-sm"
                        >
                          <Download size={14} /> Export CSV
                        </button>
                        {user.role === "hr_admin" && (
                          <button
                            type="button"
                            onClick={openCreateEmployee}
                            className="cb-btn cb-btn-ink cb-btn-sm"
                          >
                            <Plus size={14} /> Add employee
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="cb-pane overflow-hidden">
                      <div className="cb-scroll overflow-x-auto">
                        <table className="w-full border-collapse text-[13.5px]">
                          <thead>
                            <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Code</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Employee</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Department</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Designation</th>
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Status</th>
                              {user.role === "hr_admin" && (
                                <>
                                  <th className="border-b border-[var(--cb-line)] px-4 py-3">
                                    Login
                                  </th>
                                  <th className="border-b border-[var(--cb-line)] px-5 py-3 text-right">
                                    Actions
                                  </th>
                                </>
                              )}
                            </tr>
                          </thead>
                          <tbody>
                            {filteredEmployees.map((emp) => {
                              const acc = userByEmployeeId.get(emp.id);
                              return (
                                <tr
                                  key={emp.id}
                                  className="cb-row border-b border-[var(--cb-line)] last:border-b-0"
                                >
                                  <td className="px-5 py-3 font-semibold">{emp.employee_code}</td>
                                  <td className="px-4 py-3">
                                    <div className="flex items-center gap-2.5">
                                      <Avatar name={emp.name} size={28} />
                                      <div>
                                        <b className="block font-semibold">{emp.name}</b>
                                        <small className="cb-faint text-xs">{emp.email}</small>
                                      </div>
                                    </div>
                                  </td>
                                  <td className="cb-muted px-4 py-3">
                                    {emp.department_name ?? "Unassigned"}
                                  </td>
                                  <td className="cb-muted px-4 py-3">{emp.designation ?? "-"}</td>
                                  <td className="px-5 py-3">
                                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold">
                                      <span className="h-2 w-2 rounded-full bg-[var(--cb-up)]" />
                                      {emp.status}
                                    </span>
                                  </td>
                                  {user.role === "hr_admin" && (
                                    <>
                                      <td className="px-4 py-3 text-xs">
                                        {acc ? (
                                          <span className="font-semibold">
                                            @{acc.username}{" "}
                                            <span className="cb-faint font-normal">
                                              ({acc.role})
                                            </span>
                                          </span>
                                        ) : (
                                          <span className="cb-faint">No login</span>
                                        )}
                                      </td>
                                      <td className="px-5 py-3 text-right">
                                        <button
                                          type="button"
                                          onClick={() => openEditEmployee(emp)}
                                          className="cb-btn cb-btn-sm"
                                        >
                                          <Pencil size={13} /> Edit
                                        </button>
                                      </td>
                                    </>
                                  )}
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* LEAVE */}
                {view === "leave" && (
                  <div className="grid gap-4">
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                      {leaveBalances.map((b, idx) => (
                        <div
                          key={b.id}
                          className={`cb-tile ${
                            (["cb-sky", "cb-mint", "cb-lemon"] as const)[idx % 3]
                          } p-5`}
                        >
                          <p className="cb-muted text-xs font-semibold">{b.leave_type_name}</p>
                          <p className="mt-2 text-[28px] font-semibold tracking-[-0.03em]">
                            {b.remaining} days left
                          </p>
                          <p className="cb-faint text-xs">
                            {b.used} used of {b.allocated} allocated
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="grid gap-4 lg:grid-cols-3">
                      <form onSubmit={handleLeaveSubmit} className="cb-pane grid gap-3 p-5">
                        <h2 className="text-[15px] font-semibold">Apply for leave</h2>
                        <select
                          className="cb-input"
                          value={leaveForm.leave_type_id}
                          onChange={(e) =>
                            setLeaveForm((f) => ({
                              ...f,
                              leave_type_id: Number(e.target.value),
                            }))
                          }
                        >
                          {leaveTypes.map((lt) => (
                            <option key={lt.id} value={lt.id}>
                              {lt.name}
                            </option>
                          ))}
                        </select>
                        <input
                          type="date"
                          className="cb-input"
                          required
                          value={leaveForm.start_date}
                          onChange={(e) =>
                            setLeaveForm((f) => ({ ...f, start_date: e.target.value }))
                          }
                        />
                        <input
                          type="date"
                          className="cb-input"
                          required
                          value={leaveForm.end_date}
                          onChange={(e) =>
                            setLeaveForm((f) => ({ ...f, end_date: e.target.value }))
                          }
                        />
                        <input
                          className="cb-input"
                          placeholder="Reason (optional)"
                          value={leaveForm.reason}
                          onChange={(e) =>
                            setLeaveForm((f) => ({ ...f, reason: e.target.value }))
                          }
                        />
                        <button type="submit" className="cb-btn cb-btn-ink">
                          Submit request
                        </button>
                      </form>

                      <div className="cb-pane overflow-hidden p-5 lg:col-span-2">
                        <h2 className="mb-3 text-[15px] font-semibold">Leave requests</h2>
                        <div className="grid gap-2.5">
                          {leaveRequests.length === 0 ? (
                            <p className="cb-faint py-8 text-center text-sm">
                              No leave requests yet.
                            </p>
                          ) : (
                            leaveRequests.map((req) => (
                              <div
                                key={req.id}
                                className="flex flex-wrap items-center justify-between gap-3 rounded-[16px] bg-[var(--cb-surface-2)] px-4 py-3 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                              >
                                <div>
                                  <p className="font-semibold">
                                    #{req.id} · {req.employee_name} ({req.leave_type_name})
                                  </p>
                                  <p className="cb-faint text-xs">
                                    {req.start_date} → {req.end_date} ({req.days_requested} working
                                    day(s))
                                  </p>
                                </div>
                                <div className="flex items-center gap-2">
                                  <span className="cb-well rounded-full px-3 py-1 text-xs font-semibold">
                                    {req.status}
                                  </span>
                                  {req.status === "pending" &&
                                    user.role !== "employee" &&
                                    req.employee_id !== user.employee_id && (
                                      <>
                                        <button
                                          type="button"
                                          onClick={() => handleLeaveDecision(req.id, true)}
                                          className="cb-btn cb-btn-ink cb-btn-sm"
                                        >
                                          Approve
                                        </button>
                                        <button
                                          type="button"
                                          onClick={() => handleLeaveDecision(req.id, false)}
                                          className="cb-btn cb-btn-sm"
                                        >
                                          Reject
                                        </button>
                                      </>
                                    )}
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* ATTENDANCE */}
                {view === "attendance" && (
                  <div className="grid gap-4">
                    <div className="cb-pane flex flex-wrap items-center justify-between gap-4 p-5">
                      <div className="flex items-center gap-3">
                        <span className="cb-well grid h-11 w-11 place-items-center rounded-full">
                          <Clock size={20} />
                        </span>
                        <div>
                          <p className="font-semibold">Today ({todayIso})</p>
                          <p className="cb-faint text-xs">
                            {myTodayAttendance
                              ? `Checked in at ${myTodayAttendance.check_in} · ${
                                  myTodayAttendance.check_out
                                    ? `Checked out at ${myTodayAttendance.check_out}`
                                    : "Active"
                                }`
                              : "Not checked in yet"}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {!myTodayAttendance && (
                          <>
                            <button
                              type="button"
                              onClick={() => handleCheckIn("present")}
                              className="cb-btn cb-btn-ink"
                            >
                              Check in (Office)
                            </button>
                            <button
                              type="button"
                              onClick={() => handleCheckIn("remote")}
                              className="cb-btn"
                            >
                              Check in (Remote)
                            </button>
                          </>
                        )}
                        {myTodayAttendance && !myTodayAttendance.check_out && (
                          <button
                            type="button"
                            onClick={handleCheckOut}
                            className="cb-btn cb-btn-ink"
                          >
                            Check out
                          </button>
                        )}
                      </div>
                    </div>

                    <div className="cb-pane overflow-hidden">
                      <div className="cb-scroll overflow-x-auto">
                        <table className="w-full border-collapse text-[13.5px]">
                          <thead>
                            <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Date</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Employee</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Check In</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Check Out</th>
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {attendance.map((a) => (
                              <tr
                                key={a.id}
                                className="cb-row border-b border-[var(--cb-line)] last:border-b-0"
                              >
                                <td className="px-5 py-3 font-semibold">{a.date}</td>
                                <td className="px-4 py-3">{a.employee_name}</td>
                                <td className="cb-muted px-4 py-3">{a.check_in ?? "-"}</td>
                                <td className="cb-muted px-4 py-3">{a.check_out ?? "-"}</td>
                                <td className="px-5 py-3">
                                  <span className="cb-well rounded-full px-2.5 py-0.5 text-xs font-semibold">
                                    {a.status}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* RECRUITMENT */}
                {view === "recruitment" && (
                  <div className="grid gap-4">
                    <div className="grid gap-4 lg:grid-cols-2">
                      <form onSubmit={handleCreateJob} className="cb-pane grid gap-3 p-5">
                        <div>
                          <h2 className="text-[15px] font-semibold">Open new job requisition</h2>
                          <p className="cb-faint text-xs">Create a position for CV screening.</p>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Job title</span>
                            <input
                              className="cb-input"
                              placeholder="Senior Backend Engineer"
                              value={jobForm.title}
                              onChange={(e) =>
                                setJobForm((f) => ({ ...f, title: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Department</span>
                            <select
                              className="cb-input"
                              value={jobForm.department_id}
                              onChange={(e) =>
                                setJobForm((f) => ({ ...f, department_id: e.target.value }))
                              }
                            >
                              <option value="">General</option>
                              {departments.map((d) => (
                                <option key={d.id} value={String(d.id)}>
                                  {d.name}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold sm:col-span-2">
                            <span className="cb-muted">Requirements</span>
                            <input
                              className="cb-input"
                              placeholder="Python, FastAPI, PostgreSQL"
                              value={jobForm.requirements}
                              onChange={(e) =>
                                setJobForm((f) => ({ ...f, requirements: e.target.value }))
                              }
                            />
                          </label>
                        </div>
                        {jobError && (
                          <p className="text-xs font-semibold text-[var(--cb-down)]">{jobError}</p>
                        )}
                        <div className="flex justify-end">
                          <button type="submit" disabled={jobSaving} className="cb-btn cb-btn-ink cb-btn-sm">
                            <Plus size={14} /> {jobSaving ? "Creating..." : "Create job"}
                          </button>
                        </div>
                      </form>

                      <form onSubmit={handleUploadCv} className="cb-pane grid gap-3 p-5">
                        <div>
                          <h2 className="text-[15px] font-semibold">Upload candidate CV</h2>
                          <p className="cb-faint text-xs">Auto-extracts skills & summary for review.</p>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Job position</span>
                            <select
                              className="cb-input"
                              value={cvForm.job_id || (jobs[0] ? String(jobs[0].id) : "")}
                              onChange={(e) =>
                                setCvForm((f) => ({ ...f, job_id: e.target.value }))
                              }
                            >
                              {jobs.map((j) => (
                                <option key={j.id} value={String(j.id)}>
                                  {j.title}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Candidate name</span>
                            <input
                              className="cb-input"
                              placeholder="Maya Lin"
                              value={cvForm.candidate_name}
                              onChange={(e) =>
                                setCvForm((f) => ({ ...f, candidate_name: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Email</span>
                            <input
                              className="cb-input"
                              type="email"
                              placeholder="maya@example.com"
                              value={cvForm.candidate_email}
                              onChange={(e) =>
                                setCvForm((f) => ({ ...f, candidate_email: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">CV file</span>
                            <input
                              key={cvInputKey}
                              type="file"
                              accept=".pdf,.docx,.txt,.md"
                              onChange={(e) => setCvFile(e.target.files?.[0] ?? null)}
                              className="cb-input py-2 text-xs file:mr-2 file:rounded-full file:border-0 file:bg-[var(--cb-well)] file:px-3 file:py-1 file:text-xs file:font-semibold"
                              required
                            />
                          </label>
                        </div>
                        {cvError && (
                          <p className="text-xs font-semibold text-[var(--cb-down)]">{cvError}</p>
                        )}
                        <div className="flex justify-end">
                          <button type="submit" disabled={cvUploading} className="cb-btn cb-btn-ink cb-btn-sm">
                            <Upload size={14} /> {cvUploading ? "Screening..." : "Upload CV"}
                          </button>
                        </div>
                      </form>
                    </div>

                    <div className="grid gap-4 md:grid-cols-2">
                      {jobs.map((j) => (
                        <div key={j.id} className="cb-pane p-5">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h2 className="text-[16px] font-semibold">{j.title}</h2>
                              <p className="cb-faint text-xs">
                                {j.department_name ?? "General"} ·{" "}
                                {j.hiring_manager_name ?? "HR"}
                              </p>
                            </div>
                            <span className="cb-well rounded-full px-3 py-1 text-xs font-semibold">
                              {j.status}
                            </span>
                          </div>
                          <p className="cb-muted mt-3 text-xs">
                            Requirements: {j.requirements ?? "-"}
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="cb-pane grid gap-3 p-5">
                      <h2 className="text-[15px] font-semibold">Candidate Applications</h2>
                      {applications.map((app) => (
                        <div
                          key={app.id}
                          className="rounded-[16px] bg-[var(--cb-surface-2)] p-4 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <b className="text-[15px] font-semibold">{app.candidate_name}</b>
                              <p className="cb-faint text-xs">
                                {app.job_title} · {app.candidate_email}
                              </p>
                            </div>
                            <select
                              className="cb-input !h-8 !w-auto !rounded-full !text-xs font-semibold"
                              value={app.status}
                              onChange={async (e) => {
                                await hrApi.updateApplicationStatus(
                                  token,
                                  app.id,
                                  e.target.value,
                                );
                                toast(`Updated ${app.candidate_name} → ${e.target.value}`);
                                loadWorkspaceData(token, user);
                              }}
                            >
                              {["received", "screening", "interview", "offer", "rejected", "hired"].map(
                                (s) => (
                                  <option key={s} value={s}>
                                    {s}
                                  </option>
                                ),
                              )}
                            </select>
                          </div>
                          <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {app.extracted_skills.map((sk) => (
                              <span
                                key={sk}
                                className="rounded-full bg-[var(--cb-primary-soft)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--cb-primary-ink)]"
                              >
                                {sk}
                              </span>
                            ))}
                          </div>
                          {app.ai_summary && (
                            <p className="cb-muted mt-2.5 text-xs">{app.ai_summary}</p>
                          )}
                        </div>
                      ))}
                    </div>

                    <div className="grid gap-4 lg:grid-cols-2">
                      <form onSubmit={handleScheduleInterview} className="cb-pane grid gap-3 p-5">
                        <div>
                          <h2 className="text-[15px] font-semibold">Schedule interview</h2>
                          <p className="cb-faint text-xs">
                            Book an interview slot for any candidate application.
                          </p>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Candidate</span>
                            <select
                              className="cb-input"
                              value={
                                interviewForm.application_id ||
                                (applications[0] ? String(applications[0].id) : "")
                              }
                              onChange={(e) =>
                                setInterviewForm((f) => ({
                                  ...f,
                                  application_id: e.target.value,
                                }))
                              }
                            >
                              {applications.map((a) => (
                                <option key={a.id} value={String(a.id)}>
                                  {a.candidate_name} · {a.job_title}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Date & time</span>
                            <input
                              className="cb-input"
                              type="datetime-local"
                              value={interviewForm.scheduled_at}
                              onChange={(e) =>
                                setInterviewForm((f) => ({
                                  ...f,
                                  scheduled_at: e.target.value,
                                }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Interviewer</span>
                            <select
                              className="cb-input"
                              value={interviewForm.interviewer_id}
                              onChange={(e) =>
                                setInterviewForm((f) => ({
                                  ...f,
                                  interviewer_id: e.target.value,
                                }))
                              }
                            >
                              <option value="">Unassigned</option>
                              {employees.map((emp) => (
                                <option key={emp.id} value={String(emp.id)}>
                                  {emp.name}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Notes (optional)</span>
                            <input
                              className="cb-input"
                              placeholder="Technical screen focus"
                              value={interviewForm.feedback}
                              onChange={(e) =>
                                setInterviewForm((f) => ({
                                  ...f,
                                  feedback: e.target.value,
                                }))
                              }
                            />
                          </label>
                        </div>
                        {interviewError && (
                          <p className="text-xs font-semibold text-[var(--cb-down)]">
                            {interviewError}
                          </p>
                        )}
                        <div className="flex justify-end">
                          <button
                            type="submit"
                            disabled={interviewSaving}
                            className="cb-btn cb-btn-ink cb-btn-sm"
                          >
                            <CalendarClock size={14} />
                            {interviewSaving ? "Scheduling..." : "Schedule interview"}
                          </button>
                        </div>
                      </form>

                      <div className="cb-pane grid content-start gap-3 p-5">
                        <h2 className="text-[15px] font-semibold">Scheduled interviews</h2>
                        {interviews.length === 0 ? (
                          <p className="cb-faint text-xs">No interviews scheduled yet.</p>
                        ) : (
                          interviews.map((iv) => (
                            <div
                              key={iv.id}
                              className="rounded-[14px] bg-[var(--cb-surface-2)] p-3.5 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div>
                                  <b className="text-sm font-semibold">{iv.candidate_name}</b>
                                  <p className="cb-faint text-xs">
                                    {iv.job_title} ·{" "}
                                    {iv.interviewer_name ?? "Interviewer TBD"}
                                  </p>
                                </div>
                                <span className="cb-well rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                                  {iv.status}
                                </span>
                              </div>
                              <p className="cb-muted mt-1.5 text-xs">
                                {new Date(iv.scheduled_at).toLocaleString()}
                              </p>
                              {iv.feedback && (
                                <p className="cb-faint mt-1 text-xs">{iv.feedback}</p>
                              )}
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                )}

                {/* PAYROLL */}
                {view === "payroll" && (
                  <div className="grid gap-4">
                    {user.role === "hr_admin" && (
                      <form onSubmit={handleCreatePayroll} className="cb-pane grid gap-3 p-5">
                        <div>
                          <h2 className="text-[15px] font-semibold">Add payroll record</h2>
                          <p className="cb-faint text-xs">
                            Net salary is calculated deterministically by the backend.
                          </p>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Employee</span>
                            <select
                              className="cb-input"
                              value={
                                payForm.employee_id ||
                                (employees[0] ? String(employees[0].id) : "")
                              }
                              onChange={(e) =>
                                setPayForm((f) => ({ ...f, employee_id: e.target.value }))
                              }
                            >
                              {employees.map((emp) => (
                                <option key={emp.id} value={String(emp.id)}>
                                  {emp.name} ({emp.employee_code})
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Month (YYYY-MM)</span>
                            <input
                              className="cb-input"
                              placeholder={todayIso ? todayIso.slice(0, 7) : "2026-12"}
                              pattern="\d{4}-\d{2}"
                              value={payForm.month}
                              onChange={(e) =>
                                setPayForm((f) => ({ ...f, month: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Base salary</span>
                            <input
                              className="cb-input"
                              type="number"
                              min="0"
                              step="0.01"
                              placeholder="5000"
                              value={payForm.base_salary}
                              onChange={(e) =>
                                setPayForm((f) => ({ ...f, base_salary: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Allowances</span>
                            <input
                              className="cb-input"
                              type="number"
                              min="0"
                              step="0.01"
                              value={payForm.allowances}
                              onChange={(e) =>
                                setPayForm((f) => ({ ...f, allowances: e.target.value }))
                              }
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Deductions</span>
                            <input
                              className="cb-input"
                              type="number"
                              min="0"
                              step="0.01"
                              value={payForm.deductions}
                              onChange={(e) =>
                                setPayForm((f) => ({ ...f, deductions: e.target.value }))
                              }
                            />
                          </label>
                        </div>
                        {payError && (
                          <p className="text-xs font-semibold text-[var(--cb-down)]">{payError}</p>
                        )}
                        <div className="flex justify-end">
                          <button type="submit" disabled={paySaving} className="cb-btn cb-btn-ink cb-btn-sm">
                            <Plus size={14} /> {paySaving ? "Saving..." : "Save payroll"}
                          </button>
                        </div>
                      </form>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <span className="cb-faint text-xs font-semibold">
                        {payroll.length} record(s)
                      </span>
                      <button
                        type="button"
                        onClick={handleExportPayrollCsv}
                        className="cb-btn cb-btn-sm"
                      >
                        <Download size={14} /> Export CSV
                      </button>
                    </div>

                    <div className="cb-pane overflow-hidden">
                      <div className="cb-scroll overflow-x-auto">
                        <table className="w-full border-collapse text-[13.5px]">
                          <thead>
                            <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Employee</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Month</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3 text-right">Base</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3 text-right">Allowances</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3 text-right">Deductions</th>
                              <th className="border-b border-[var(--cb-line)] px-5 py-3 text-right">Net Salary</th>
                            </tr>
                          </thead>
                          <tbody>
                            {payroll.map((p) => (
                              <tr
                                key={p.id}
                                className="cb-row border-b border-[var(--cb-line)] last:border-b-0"
                              >
                                <td className="px-5 py-3 font-semibold">
                                  {p.employee_name} ({p.employee_code})
                                </td>
                                <td className="cb-muted px-4 py-3">{p.month}</td>
                                <td className="px-4 py-3 text-right">{money2(p.base_salary)}</td>
                                <td className="px-4 py-3 text-right text-[var(--cb-up)]">
                                  +{money2(p.allowances)}
                                </td>
                                <td className="px-4 py-3 text-right text-[var(--cb-down)]">
                                  -{money2(p.deductions)}
                                </td>
                                <td className="px-5 py-3 text-right font-bold">
                                  {money2(p.net_salary)}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* AI ASSISTANT */}
                {view === "assistant" && (
                  <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
                    <div className="cb-pane grid content-start gap-2 p-4">
                      <button
                        type="button"
                        onClick={() => setActiveConvId(null)}
                        className="cb-btn cb-btn-ink w-full"
                      >
                        New conversation
                      </button>
                      <p className="cb-faint mt-2 px-1 text-[11px] font-semibold uppercase tracking-[0.06em]">
                        History
                      </p>
                      {conversations.map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => setActiveConvId(c.id)}
                          className={`truncate rounded-[12px] px-3 py-2 text-left text-[13px] font-semibold transition-colors ${
                            activeConvId === c.id
                              ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"
                              : "hover:bg-[var(--cb-well)]"
                          }`}
                        >
                          {c.title}
                        </button>
                      ))}
                      <p className="cb-faint mt-3 border-t border-[var(--cb-line)] pt-2.5 text-[11.5px]">
                        LLM: {ollamaDetail}
                      </p>
                    </div>

                    <div className="cb-pane flex min-h-[480px] flex-col p-5">
                      <div className="cb-scroll flex-1 space-y-3 overflow-y-auto pr-1">
                        {messages.length === 0 ? (
                          <div className="cb-faint grid h-full place-items-center py-16 text-center text-sm">
                            <div>
                              <Bot size={28} className="mx-auto mb-2 opacity-60" />
                              <p className="font-semibold text-[var(--cb-text)]">
                                Ask HR Nexus AI anything
                              </p>
                              <p className="mt-1 text-xs">
                                Try: &ldquo;What is the annual leave policy?&rdquo; or &ldquo;How many leaves do I have?&rdquo;
                              </p>
                            </div>
                          </div>
                        ) : (
                          messages.map((m) => (
                            <div
                              key={m.id}
                              className={`flex ${
                                m.role === "user" ? "justify-end" : "justify-start"
                              }`}
                            >
                              <div
                                className={`max-w-[82%] rounded-[18px] px-4 py-3 text-[13.5px] ${
                                  m.role === "user"
                                    ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"
                                    : "bg-[var(--cb-surface-2)] shadow-[inset_0_0_0_1px_var(--cb-line)]"
                                }`}
                              >
                                {m.agent_name && (
                                  <span className="cb-faint mb-1 block text-[11px] font-semibold">
                                    Routed to {m.agent_name}
                                  </span>
                                )}
                                <p className="whitespace-pre-wrap">{m.content}</p>
                                {m.sources?.length > 0 && (
                                  <div className="mt-2 border-t border-[var(--cb-line)] pt-2 text-[11.5px]">
                                    <b className="cb-muted">Sources:</b>{" "}
                                    {m.sources.map((s) => `${s.title} (#${s.chunk_index})`).join(" · ")}
                                  </div>
                                )}
                              </div>
                            </div>
                          ))
                        )}
                      </div>
                      <form onSubmit={handleSendChat} className="mt-4 flex gap-2">
                        <input
                          className="cb-input rounded-full"
                          placeholder="Ask about leave, policies, salary, candidates..."
                          value={chatInput}
                          onChange={(e) => setChatInput(e.target.value)}
                          disabled={chatBusy}
                        />
                        <button
                          type="submit"
                          disabled={chatBusy}
                          className="cb-btn cb-btn-ink !px-5"
                        >
                          <Send size={15} />
                        </button>
                      </form>
                    </div>
                  </div>
                )}

                {/* DOCUMENTS */}
                {view === "documents" && (
                  <div className="grid gap-4">
                    {user.role === "hr_admin" && (
                      <form
                        onSubmit={handleDocumentUpload}
                        className="cb-pane grid gap-4 p-5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <h2 className="text-[15px] font-semibold">
                              Upload & index policy document
                            </h2>
                            <p className="cb-faint text-xs">
                              Supports PDF, DOCX, TXT, or MD (max 10 MB). Automatically chunked into ChromaDB.
                            </p>
                          </div>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Document title</span>
                            <input
                              className="cb-input"
                              placeholder="e.g. Remote Work Policy 2026"
                              value={docTitle}
                              onChange={(e) => setDocTitle(e.target.value)}
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Category</span>
                            <input
                              className="cb-input"
                              placeholder="policy"
                              value={docCategory}
                              onChange={(e) => setDocCategory(e.target.value)}
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Visibility</span>
                            <select
                              className="cb-input"
                              value={docAccess}
                              onChange={(e) =>
                                setDocAccess(e.target.value as HRDocument["access_level"])
                              }
                            >
                              <option value="all_employees">All employees</option>
                              <option value="managers_and_hr">Managers & HR</option>
                              <option value="hr_only">HR only</option>
                            </select>
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">File</span>
                            <input
                              key={docInputKey}
                              type="file"
                              accept=".pdf,.docx,.txt,.md"
                              onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                              className="cb-input py-2 text-xs file:mr-2 file:rounded-full file:border-0 file:bg-[var(--cb-well)] file:px-3 file:py-1 file:text-xs file:font-semibold"
                              required
                            />
                          </label>
                        </div>
                        {docError && (
                          <p className="text-xs font-semibold text-[var(--cb-down)]">
                            {docError}
                          </p>
                        )}
                        <div className="flex justify-end">
                          <button
                            type="submit"
                            disabled={docUploading}
                            className="cb-btn cb-btn-ink cb-btn-sm"
                          >
                            <Upload size={14} />
                            {docUploading ? "Uploading & indexing..." : "Upload document"}
                          </button>
                        </div>
                      </form>
                    )}

                    <div className="grid gap-3">
                      {documents.map((doc) => (
                        <div
                          key={doc.id}
                          className="cb-pane flex flex-wrap items-center justify-between gap-3 p-5"
                        >
                          <div>
                            <h2 className="text-[15px] font-semibold">{doc.title}</h2>
                            <p className="cb-faint text-xs">
                              category: {doc.category} · visibility: {doc.access_level} ·{" "}
                              {doc.chunk_count} chunk(s)
                            </p>
                          </div>
                          {user.role === "hr_admin" && (
                            <button
                              type="button"
                              onClick={async () => {
                                await hrApi.deleteDocument(token, doc.id);
                                toast(`Deleted ${doc.title}`);
                                loadWorkspaceData(token, user);
                              }}
                              className="cb-btn cb-btn-sm"
                            >
                              <Trash2 size={14} /> Delete
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* AUDIT LOG (HR Admin only) */}
                {view === "audit" && user.role === "hr_admin" && (
                  <div className="grid gap-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h2 className="text-[16px] font-semibold">Security & HR Audit Log</h2>
                        <p className="cb-faint text-xs">
                          Showing latest {auditLogs.length} event(s) from Supabase.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => loadWorkspaceData(token, user)}
                        className="cb-btn cb-btn-sm"
                      >
                        Refresh
                      </button>
                    </div>
                    <div className="cb-pane overflow-hidden">
                      <div className="cb-scroll overflow-x-auto">
                        <table className="w-full border-collapse text-[13px]">
                          <thead>
                            <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Time</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Action</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">Entity</th>
                              <th className="border-b border-[var(--cb-line)] px-4 py-3">User ID</th>
                              <th className="border-b border-[var(--cb-line)] px-5 py-3">Details</th>
                            </tr>
                          </thead>
                          <tbody>
                            {auditLogs.map((log) => (
                              <tr
                                key={log.id}
                                className="cb-row border-b border-[var(--cb-line)] last:border-b-0"
                              >
                                <td className="cb-faint whitespace-nowrap px-5 py-3 text-xs">
                                  {new Date(log.created_at).toLocaleString()}
                                </td>
                                <td className="px-4 py-3 font-semibold">{log.action}</td>
                                <td className="cb-muted px-4 py-3">
                                  {log.entity_type}
                                  {log.entity_id != null ? ` #${log.entity_id}` : ""}
                                </td>
                                <td className="cb-muted px-4 py-3">{log.user_id ?? "-"}</td>
                                <td className="cb-muted px-5 py-3">{log.details ?? "-"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}

                {/* SETTINGS (Corbel Appearance Picker) */}
                {view === "settings" && (
                  <div className="grid gap-4">
                    <div className="cb-pane grid gap-5 p-6">
                      <div>
                        <h2 className="text-[17px] font-semibold">Appearance</h2>
                        <p className="cb-faint text-xs">
                          Corbel design system — applies immediately and persists on this device.
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <span className="font-semibold">Theme</span>
                        <div className="cb-well inline-flex rounded-full p-1">
                          {(["light", "dark"] as const).map((t) => (
                            <button
                              key={t}
                              type="button"
                              onClick={() => setTheme(t)}
                              className={`rounded-full px-4 py-1.5 text-xs font-semibold capitalize ${
                                theme === t
                                  ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"
                                  : "cb-muted"
                              }`}
                            >
                              {t}
                            </button>
                          ))}
                        </div>
                      </div>
                      <div className="border-t border-[var(--cb-line)] pt-4">
                        <p className="mb-3 font-semibold">Color palette</p>
                        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                          {PALETTE_OPTS.map((p) => {
                            const on = p.id === palette;
                            return (
                              <button
                                key={p.id}
                                type="button"
                                onClick={() => setPalette(p.id)}
                                className={`flex items-center gap-2.5 rounded-[14px] p-2.5 text-[13px] font-semibold ${
                                  on
                                    ? "bg-[var(--cb-glass-3)] shadow-[inset_0_0_0_1.5px_var(--cb-text)]"
                                    : "bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-line-2)]"
                                }`}
                              >
                                <span className="grid h-8 w-8 grid-cols-2 overflow-hidden rounded-[9px]">
                                  {p.sw.map((c) => (
                                    <i key={c} style={{ background: c }} />
                                  ))}
                                </span>
                                {p.label}
                                {on && <Check size={14} className="ml-auto" />}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                    <form onSubmit={handleChangePassword} className="cb-pane grid gap-4 p-6">
                      <div>
                        <h2 className="text-[17px] font-semibold">Change password</h2>
                        <p className="cb-faint text-xs">
                          Update your own sign-in password (minimum 8 characters).
                        </p>
                      </div>
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <label className="grid gap-1 text-xs font-semibold">
                          <span className="cb-muted">Current password</span>
                          <input
                            className="cb-input"
                            type="password"
                            value={pwForm.current_password}
                            onChange={(e) =>
                              setPwForm((f) => ({ ...f, current_password: e.target.value }))
                            }
                            required
                          />
                        </label>
                        <label className="grid gap-1 text-xs font-semibold">
                          <span className="cb-muted">New password</span>
                          <input
                            className="cb-input"
                            type="password"
                            minLength={8}
                            value={pwForm.new_password}
                            onChange={(e) =>
                              setPwForm((f) => ({ ...f, new_password: e.target.value }))
                            }
                            required
                          />
                        </label>
                        <label className="grid gap-1 text-xs font-semibold">
                          <span className="cb-muted">Confirm new password</span>
                          <input
                            className="cb-input"
                            type="password"
                            minLength={8}
                            value={pwForm.confirm_password}
                            onChange={(e) =>
                              setPwForm((f) => ({ ...f, confirm_password: e.target.value }))
                            }
                            required
                          />
                        </label>
                      </div>
                      {pwError && (
                        <p className="text-xs font-semibold text-[var(--cb-down)]">{pwError}</p>
                      )}
                      <div className="flex justify-end">
                        <button type="submit" disabled={pwSaving} className="cb-btn cb-btn-ink cb-btn-sm">
                          {pwSaving ? "Updating..." : "Update password"}
                        </button>
                      </div>
                    </form>

                    <div className="cb-pane flex items-center justify-between p-6">
                      <div>
                        <b className="font-semibold">Signed in as {displayName}</b>
                        <p className="cb-faint text-xs">
                          @{user.username} · role: {user.role}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => clearSession()}
                        className="cb-btn"
                      >
                        <LogOut size={15} /> Sign out
                      </button>
                    </div>
                  </div>
                )}
              </motion.div>
            </AnimatePresence>
          </main>
        </div>

        {/* Employee Create / Edit Modal */}
        <AnimatePresence>
          {empModalOpen && (
            <motion.div
              className="fixed inset-0 z-[80] grid place-items-center bg-black/35 p-4 backdrop-blur-xs"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setEmpModalOpen(false)}
            >
              <motion.form
                onSubmit={handleEmployeeSubmit}
                onClick={(e) => e.stopPropagation()}
                className="cb-float grid w-full max-w-[540px] gap-4 rounded-[26px] p-6"
                initial={{ opacity: 0, y: 18, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 12, scale: 0.97 }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-[18px] font-semibold">
                      {editingEmpId !== null ? "Edit employee" : "Add employee"}
                    </h2>
                    <p className="cb-faint text-xs">
                      HR Admin action · changes are recorded in the audit log.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setEmpModalOpen(false)}
                    className="grid h-8 w-8 place-items-center rounded-full hover:bg-[var(--cb-well)]"
                    aria-label="Close modal"
                  >
                    <X size={16} />
                  </button>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Employee code</span>
                    <input
                      className="cb-input"
                      placeholder="EMP042"
                      value={empForm.employee_code}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, employee_code: e.target.value }))
                      }
                      disabled={editingEmpId !== null}
                      required
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Full name</span>
                    <input
                      className="cb-input"
                      placeholder="Alex Rivera"
                      value={empForm.name}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, name: e.target.value }))
                      }
                      required
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Email</span>
                    <input
                      className="cb-input"
                      type="email"
                      placeholder="alex@example.com"
                      value={empForm.email}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, email: e.target.value }))
                      }
                      required
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Phone</span>
                    <input
                      className="cb-input"
                      placeholder="+1 555 0199"
                      value={empForm.phone}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, phone: e.target.value }))
                      }
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Department</span>
                    <select
                      className="cb-input"
                      value={empForm.department_id}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, department_id: e.target.value }))
                      }
                    >
                      <option value="">Unassigned</option>
                      {departments.map((d) => (
                        <option key={d.id} value={String(d.id)}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Manager</span>
                    <select
                      className="cb-input"
                      value={empForm.manager_id}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, manager_id: e.target.value }))
                      }
                    >
                      <option value="">None</option>
                      {employees
                        .filter((emp) => emp.id !== editingEmpId)
                        .map((emp) => (
                          <option key={emp.id} value={String(emp.id)}>
                            {emp.name} ({emp.employee_code})
                          </option>
                        ))}
                    </select>
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Designation</span>
                    <input
                      className="cb-input"
                      placeholder="Senior Engineer"
                      value={empForm.designation}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, designation: e.target.value }))
                      }
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold">
                    <span className="cb-muted">Joining date</span>
                    <input
                      className="cb-input"
                      type="date"
                      value={empForm.joining_date}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, joining_date: e.target.value }))
                      }
                    />
                  </label>
                  <label className="grid gap-1 text-xs font-semibold sm:col-span-2">
                    <span className="cb-muted">Status</span>
                    <select
                      className="cb-input"
                      value={empForm.status}
                      onChange={(e) =>
                        setEmpForm((f) => ({ ...f, status: e.target.value }))
                      }
                    >
                      <option value="active">active</option>
                      <option value="on_leave">on_leave</option>
                      <option value="inactive">inactive</option>
                    </select>
                  </label>
                </div>

                {/* Login Account & Password Section */}
                <div className="grid gap-3 border-t border-dashed border-[var(--cb-line-2)] pt-4">
                  {editingUserId !== null ? (
                    <>
                      <div className="flex items-center justify-between gap-2">
                        <div>
                          <h3 className="text-[13px] font-semibold">Login credentials</h3>
                          <p className="cb-faint text-xs">
                            Username: <b>@{empForm.username}</b> · leave password blank to keep current.
                          </p>
                        </div>
                      </div>
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        <label className="grid gap-1 text-xs font-semibold">
                          <span className="cb-muted">New password (optional)</span>
                          <input
                            className="cb-input"
                            type="password"
                            minLength={8}
                            placeholder="Min 8 characters"
                            value={empForm.password}
                            onChange={(e) =>
                              setEmpForm((f) => ({ ...f, password: e.target.value }))
                            }
                          />
                        </label>
                        <label className="grid gap-1 text-xs font-semibold">
                          <span className="cb-muted">Role</span>
                          <select
                            className="cb-input"
                            value={empForm.role}
                            onChange={(e) =>
                              setEmpForm((f) => ({
                                ...f,
                                role: e.target.value as UserProfile["role"],
                              }))
                            }
                          >
                            <option value="employee">employee</option>
                            <option value="manager">manager</option>
                            <option value="hr_admin">hr_admin</option>
                          </select>
                        </label>
                      </div>
                    </>
                  ) : (
                    <>
                      <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
                        <input
                          type="checkbox"
                          checked={empForm.create_login}
                          onChange={(e) =>
                            setEmpForm((f) => ({ ...f, create_login: e.target.checked }))
                          }
                          className="h-4 w-4 accent-[var(--cb-primary)]"
                        />
                        <span>Create login account for this employee</span>
                      </label>
                      {empForm.create_login && (
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Username</span>
                            <input
                              className="cb-input"
                              placeholder="alex_dev"
                              minLength={3}
                              value={empForm.username}
                              onChange={(e) =>
                                setEmpForm((f) => ({ ...f, username: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Password</span>
                            <input
                              className="cb-input"
                              type="password"
                              placeholder="Min 8 chars"
                              minLength={8}
                              value={empForm.password}
                              onChange={(e) =>
                                setEmpForm((f) => ({ ...f, password: e.target.value }))
                              }
                              required
                            />
                          </label>
                          <label className="grid gap-1 text-xs font-semibold">
                            <span className="cb-muted">Role</span>
                            <select
                              className="cb-input"
                              value={empForm.role}
                              onChange={(e) =>
                                setEmpForm((f) => ({
                                  ...f,
                                  role: e.target.value as UserProfile["role"],
                                }))
                              }
                            >
                              <option value="employee">employee</option>
                              <option value="manager">manager</option>
                              <option value="hr_admin">hr_admin</option>
                            </select>
                          </label>
                        </div>
                      )}
                    </>
                  )}
                </div>

                {empError && (
                  <p className="text-xs font-semibold text-[var(--cb-down)]">
                    {empError}
                  </p>
                )}

                <div className="flex justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setEmpModalOpen(false)}
                    className="cb-btn cb-btn-sm"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={empSaving}
                    className="cb-btn cb-btn-ink cb-btn-sm"
                  >
                    {empSaving
                      ? "Saving..."
                      : editingEmpId !== null
                        ? "Save changes"
                        : "Create employee"}
                  </button>
                </div>
              </motion.form>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Toast Stack */}
        <div
          className="pointer-events-none fixed inset-x-3 bottom-24 z-[90] grid justify-items-center gap-2 lg:bottom-5"
          role="status"
          aria-live="polite"
        >
          <AnimatePresence>
            {toasts.map((t) => (
              <motion.div
                key={t.id}
                className="flex items-center gap-2.5 rounded-full bg-[var(--cb-pill)] py-2 pl-2 pr-4 text-[13px] font-semibold text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-pop)]"
                initial={{ opacity: 0, y: 14, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8 }}
              >
                <span className="grid h-6 w-6 place-items-center rounded-full bg-[var(--cb-mint)] text-[#14202a]">
                  <Check size={13} strokeWidth={2.5} />
                </span>
                {t.text}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </div>
    </MotionConfig>
  );
}
