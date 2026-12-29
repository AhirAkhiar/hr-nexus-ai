from typing import Any

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.api_client import APIClient


def render_analytics_page(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render role-scoped HR Analytics KPIs and Plotly visualizations."""
    st.header("HR Analytics")
    role = user.get("role", "employee")
    if role not in ("hr_admin", "manager"):
        st.warning("HR Analytics is restricted to HR Administrators and Managers.")
        return

    try:
        overview = client.get_analytics_overview(token)
    except httpx.HTTPStatusError as exc:
        st.error(f"Failed to load analytics: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Backend connection error: {exc}")
        return

    st.caption(f"Data scope: `{overview['scope']}`")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Employees", overview["total_employees"])
    c2.metric("Pending Leave Requests", overview["pending_leave_requests"])
    c3.metric("Open Positions", overview["open_positions"])
    c4.metric("Attendance Rate", f"{overview['attendance_rate_pct']}%")

    st.divider()
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Employees by Department")
        dept_data = overview.get("department_distribution") or []
        if dept_data:
            df_dept = pd.DataFrame(dept_data)
            fig_dept = px.bar(
                df_dept,
                x="department",
                y="count",
                color="department",
                title="Headcount Distribution",
            )
            st.plotly_chart(fig_dept, use_container_width=True)
        else:
            st.info("No department data available.")

        st.subheader("Recruitment Pipeline")
        rec_data = overview.get("recruitment_by_status") or []
        if rec_data:
            df_rec = pd.DataFrame(rec_data)
            fig_rec = px.bar(
                df_rec,
                x="status",
                y="count",
                color="status",
                title="Applications by Stage",
            )
            st.plotly_chart(fig_rec, use_container_width=True)
        else:
            st.info("No recruitment applications in scope.")

    with col_right:
        st.subheader("Leave Requests by Status")
        leave_data = overview.get("leave_by_status") or []
        if leave_data:
            df_leave = pd.DataFrame(leave_data)
            fig_leave = px.pie(
                df_leave,
                names="status",
                values="count",
                title="Leave Request Breakdown",
            )
            st.plotly_chart(fig_leave, use_container_width=True)
        else:
            st.info("No leave requests recorded yet.")

        st.subheader("Attendance Summary")
        att_data = overview.get("attendance_summary") or []
        if att_data:
            df_att = pd.DataFrame(att_data)
            fig_att = px.pie(
                df_att,
                names="status",
                values="count",
                title="Attendance Records",
            )
            st.plotly_chart(fig_att, use_container_width=True)
        else:
            st.info("No attendance records available.")
