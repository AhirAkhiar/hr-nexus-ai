import os
from typing import Any

import httpx

DEFAULT_API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


class SessionExpiredError(RuntimeError):
    """Raised when the backend returns 401 Unauthorized for an expired/invalid JWT."""


class APIClient:
    """Thin HTTP client connecting the Streamlit frontend to the FastAPI backend."""

    def __init__(self, base_url: str = DEFAULT_API_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")

    def _headers(self, token: str | None = None) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _client(self, timeout: float = 10.0) -> httpx.Client:
        # Bypass system/sandbox HTTP_PROXY for local FastAPI backend requests
        return httpx.Client(trust_env=False, timeout=timeout)

    def _check_response(self, resp: httpx.Response) -> httpx.Response:
        if resp.status_code == 401:
            raise SessionExpiredError("Your session has expired. Please sign in again.")
        resp.raise_for_status()
        return resp

    def health_check(self) -> tuple[bool, str]:
        try:
            with self._client(timeout=3.0) as client:
                resp = client.get(f"{self.base_url}/health")
            if resp.status_code == 200:
                return True, "Connected"
            return False, f"HTTP {resp.status_code}"
        except httpx.RequestError as exc:
            return False, f"Offline ({exc.__class__.__name__})"

    def login(self, username: str, password: str) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/auth/login",
                json={"username": username, "password": password},
            )
        resp.raise_for_status()
        return resp.json()

    def get_current_user(self, token: str) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/auth/me",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def list_employees(
        self, token: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/employees",
                headers=self._headers(token),
                params={"limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def create_employee(
        self, token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/employees",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def update_employee(
        self, token: str, employee_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.patch(
                f"{self.base_url}/api/employees/{employee_id}",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def list_departments(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/departments",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def list_audit_logs(
        self, token: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/auth/audit-logs",
                headers=self._headers(token),
                params={"limit": limit},
            )
        return self._check_response(resp).json()

    def get_chat_status(self, token: str) -> dict[str, Any]:
        with self._client(timeout=5.0) as client:
            resp = client.get(
                f"{self.base_url}/api/chat/status",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def list_conversations(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/chat/conversations",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def get_messages(
        self, token: str, conversation_id: int
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/chat/conversations/{conversation_id}/messages",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def send_chat(
        self, token: str, message: str, conversation_id: int | None = None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"message": message}
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        with self._client(timeout=60.0) as client:
            resp = client.post(
                f"{self.base_url}/api/chat",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def list_documents(
        self, token: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/documents",
                headers=self._headers(token),
                params={"limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def upload_document(
        self,
        token: str,
        *,
        filename: str,
        file_bytes: bytes,
        title: str,
        category: str,
        access_level: str,
    ) -> dict[str, Any]:
        with self._client(timeout=60.0) as client:
            resp = client.post(
                f"{self.base_url}/api/documents/upload",
                headers=self._headers(token),
                data={
                    "title": title,
                    "category": category,
                    "access_level": access_level,
                },
                files={"file": (filename, file_bytes)},
            )
        return self._check_response(resp).json()

    def delete_document(self, token: str, document_id: int) -> None:
        with self._client(timeout=10.0) as client:
            resp = client.delete(
                f"{self.base_url}/api/documents/{document_id}",
                headers=self._headers(token),
            )
        self._check_response(resp)

    def list_leave_types(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/leave/types",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def get_leave_balances(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/leave/balances",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def list_leave_requests(
        self, token: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/leave/requests",
                headers=self._headers(token),
                params={"limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def submit_leave_request(
        self, token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/leave/requests",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def decide_leave_request(
        self, token: str, request_id: int, *, approve: bool, notes: str | None = None
    ) -> dict[str, Any]:
        action = "approve" if approve else "reject"
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/leave/requests/{request_id}/{action}",
                headers=self._headers(token),
                json={"notes": notes} if notes else {},
            )
        return self._check_response(resp).json()

    def list_jobs(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/recruitment/jobs",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def create_job(self, token: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/recruitment/jobs",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def list_applications(
        self, token: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/recruitment/applications",
                headers=self._headers(token),
                params={"limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def upload_cv(
        self,
        token: str,
        *,
        job_id: int,
        candidate_name: str,
        candidate_email: str,
        candidate_phone: str | None,
        filename: str,
        file_bytes: bytes,
    ) -> dict[str, Any]:
        data: dict[str, str] = {
            "job_id": str(job_id),
            "candidate_name": candidate_name,
            "candidate_email": candidate_email,
        }
        if candidate_phone:
            data["candidate_phone"] = candidate_phone
        with self._client(timeout=60.0) as client:
            resp = client.post(
                f"{self.base_url}/api/recruitment/applications/upload-cv",
                headers=self._headers(token),
                data=data,
                files={"file": (filename, file_bytes)},
            )
        return self._check_response(resp).json()

    def update_application_status(
        self,
        token: str,
        application_id: int,
        *,
        status: str,
        recruiter_notes: str | None = None,
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.patch(
                f"{self.base_url}/api/recruitment/applications/{application_id}/status",
                headers=self._headers(token),
                json={"status": status, "recruiter_notes": recruiter_notes},
            )
        return self._check_response(resp).json()

    def list_interviews(self, token: str) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/recruitment/interviews",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def schedule_interview(
        self, token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/recruitment/interviews",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def list_payroll(
        self,
        token: str,
        month: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if month:
            params["month"] = month
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/payroll",
                headers=self._headers(token),
                params=params,
            )
        return self._check_response(resp).json()

    def create_payroll(
        self, token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/payroll",
                headers=self._headers(token),
                json=payload,
            )
        return self._check_response(resp).json()

    def list_missing_payroll(
        self, token: str, month: str
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/payroll/missing",
                headers=self._headers(token),
                params={"month": month},
            )
        return self._check_response(resp).json()

    def get_analytics_overview(self, token: str) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/analytics/overview",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def list_attendance(
        self, token: str, *, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/attendance",
                headers=self._headers(token),
                params={"limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def check_in(
        self, token: str, *, status: str = "present"
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/attendance/check-in",
                headers=self._headers(token),
                json={"status": status},
            )
        return self._check_response(resp).json()

    def check_out(self, token: str) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/attendance/check-out",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def get_unread_notifications_count(self, token: str) -> int:
        with self._client(timeout=5.0) as client:
            resp = client.get(
                f"{self.base_url}/api/notifications/unread-count",
                headers=self._headers(token),
            )
        return int(self._check_response(resp).json().get("unread_count", 0))

    def list_notifications(
        self, token: str, *, unread_only: bool = False, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._client(timeout=10.0) as client:
            resp = client.get(
                f"{self.base_url}/api/notifications",
                headers=self._headers(token),
                params={"unread_only": unread_only, "limit": limit, "offset": offset},
            )
        return self._check_response(resp).json()

    def mark_notification_read(
        self, token: str, notification_id: int
    ) -> dict[str, Any]:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/notifications/{notification_id}/read",
                headers=self._headers(token),
            )
        return self._check_response(resp).json()

    def mark_all_notifications_read(self, token: str) -> int:
        with self._client(timeout=10.0) as client:
            resp = client.post(
                f"{self.base_url}/api/notifications/read-all",
                headers=self._headers(token),
            )
        return int(self._check_response(resp).json().get("marked_read", 0))
