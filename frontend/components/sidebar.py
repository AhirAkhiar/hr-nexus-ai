from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_sidebar(
    user: dict[str, Any],
    backend_ok: bool,
    backend_msg: str,
    *,
    client: APIClient | None = None,
    token: str | None = None,
) -> str:
    """Render the shared navigation sidebar and return the selected view."""
    with st.sidebar:
        st.title("HR Nexus AI")
        st.caption("Phase 2: Supabase & Full HR Suite")

        if backend_ok:
            st.success(f"Backend: {backend_msg}")
        else:
            st.error(f"Backend: {backend_msg}")

        st.divider()
        employee = user.get("employee") or {}
        display_name = employee.get("name") or user.get("username", "User")
        role = user.get("role", "employee")

        st.markdown(f"**Signed in as:** {display_name}")
        st.markdown(f"**Username:** `{user.get('username')}`")
        st.markdown(f"**Role:** `{role}`")

        # Unread notifications indicator
        unread_count = 0
        if client and token and backend_ok:
            try:
                unread_count = client.get_unread_notifications_count(token)
            except httpx.HTTPError:
                unread_count = 0
            if unread_count > 0:
                with st.expander(f"Notifications ({unread_count} unread)", expanded=False):
                    try:
                        items = client.list_notifications(
                            token, unread_only=True, limit=10
                        )
                        for item in items:
                            st.markdown(f"**{item['title']}**")
                            st.caption(item["message"])
                        if st.button("Mark all read", use_container_width=True):
                            client.mark_all_notifications_read(token)
                            st.rerun()
                    except httpx.HTTPError:
                        st.caption("Could not load notifications.")

        st.divider()
        if role in ("hr_admin", "manager"):
            options = [
                "HR Dashboard",
                "Recruitment",
                "Analytics",
                "Payroll",
                "Attendance",
                "Employee Portal",
                "Leave Management",
                "AI Assistant",
            ]
        else:
            options = [
                "Employee Portal",
                "Attendance",
                "Leave Management",
                "Payroll",
                "AI Assistant",
            ]

        selected = st.radio("Navigation", options)

        st.divider()
        if st.button("Sign out", use_container_width=True):
            st.session_state.pop("access_token", None)
            st.session_state.pop("current_user", None)
            st.session_state.pop("active_conversation_id", None)
            st.rerun()

    return selected
