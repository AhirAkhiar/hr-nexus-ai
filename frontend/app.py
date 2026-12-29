import sys
from pathlib import Path

import httpx
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.api_client import APIClient, SessionExpiredError
from frontend.components.chat_interface import render_chat_interface
from frontend.components.sidebar import render_sidebar
from frontend.pages.analytics import render_analytics_page
from frontend.pages.attendance import render_attendance_page
from frontend.pages.employee_dashboard import render_employee_dashboard
from frontend.pages.hr_dashboard import render_hr_dashboard
from frontend.pages.leave_management import render_leave_management
from frontend.pages.payroll import render_payroll_page
from frontend.pages.recruitment import render_recruitment_page

st.set_page_config(
    page_title="HR Nexus AI",
    page_icon="🏢",
    layout="wide",
)


def _render_login(client: APIClient, backend_ok: bool, backend_msg: str) -> None:
    st.title("HR Nexus AI")
    st.caption("Agentic Human Resource Management Platform — Supabase Edition")

    expired_msg = st.session_state.pop("session_expired_msg", None)
    if expired_msg:
        st.warning(expired_msg)

    if not backend_ok:
        st.warning(
            f"FastAPI backend is not reachable ({backend_msg}). "
            "Start it with: `uvicorn backend.main:app --reload`"
        )

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", use_container_width=True)

        if submitted:
            try:
                token_data = client.login(username.strip(), password)
                token = token_data["access_token"]
                user = client.get_current_user(token)
                st.session_state["access_token"] = token
                st.session_state["current_user"] = user
                st.rerun()
            except httpx.HTTPStatusError:
                st.error("Invalid username or password.")
            except httpx.RequestError as exc:
                st.error(f"Backend connection error: {exc}")


def main() -> None:
    client = APIClient()
    backend_ok, backend_msg = client.health_check()

    token = st.session_state.get("access_token")
    user = st.session_state.get("current_user")

    if not token or not user:
        _render_login(client, backend_ok, backend_msg)
        return

    try:
        selected_view = render_sidebar(
            user, backend_ok, backend_msg, client=client, token=token
        )

        if selected_view == "HR Dashboard":
            render_hr_dashboard(client, token, user)
        elif selected_view == "Recruitment":
            render_recruitment_page(client, token, user)
        elif selected_view == "Analytics":
            render_analytics_page(client, token, user)
        elif selected_view == "Payroll":
            render_payroll_page(client, token, user)
        elif selected_view == "Attendance":
            render_attendance_page(client, token, user)
        elif selected_view == "Employee Portal":
            render_employee_dashboard(client, token, user)
        elif selected_view == "Leave Management":
            render_leave_management(client, token, user)
        else:
            render_chat_interface(client, token)
    except SessionExpiredError as exc:
        st.session_state.pop("access_token", None)
        st.session_state.pop("current_user", None)
        st.session_state.pop("active_conversation_id", None)
        st.session_state["session_expired_msg"] = str(exc)
        st.rerun()


if __name__ == "__main__":
    main()
