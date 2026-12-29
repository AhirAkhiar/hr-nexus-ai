from datetime import date
from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_attendance_page(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render daily check-in/check-out controls and authorized attendance logs."""
    st.header("Attendance")
    my_emp_id = user.get("employee_id")

    try:
        records = client.list_attendance(token, limit=100)
    except httpx.HTTPStatusError as exc:
        st.error(f"Could not load attendance logs: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Backend connection error: {exc}")
        return

    today_iso = date.today().isoformat()
    today_record = next(
        (
            r
            for r in records
            if r["employee_id"] == my_emp_id and r["date"] == today_iso
        ),
        None,
    )

    st.subheader(f"Today ({today_iso})")
    c1, c2, c3 = st.columns(3)
    if today_record:
        c1.metric("Status", today_record["status"].title())
        c2.metric("Check-in", today_record["check_in"] or "-")
        c3.metric("Check-out", today_record["check_out"] or "Active")
    else:
        c1.metric("Status", "Not checked in")
        c2.metric("Check-in", "-")
        c3.metric("Check-out", "-")

    if my_emp_id is not None:
        action_col1, action_col2, action_col3 = st.columns([2, 1, 1])
        work_mode = action_col1.selectbox(
            "Work Mode", ["present", "remote"], disabled=today_record is not None
        )
        if action_col2.button(
            "Check In",
            type="primary",
            disabled=today_record is not None,
            use_container_width=True,
        ):
            try:
                created = client.check_in(token, status=work_mode)
                st.success(f"Checked in at {created['check_in']} ({created['status']}).")
                st.rerun()
            except httpx.HTTPStatusError as exc:
                st.error(f"Check-in failed: {exc.response.text}")

        if action_col3.button(
            "Check Out",
            disabled=today_record is None or today_record.get("check_out") is not None,
            use_container_width=True,
        ):
            try:
                updated = client.check_out(token)
                st.success(f"Checked out at {updated['check_out']}.")
                st.rerun()
            except httpx.HTTPStatusError as exc:
                st.error(f"Check-out failed: {exc.response.text}")

    st.divider()
    st.subheader("Attendance History")
    if records:
        st.dataframe(
            [
                {
                    "Date": r["date"],
                    "Employee": r["employee_name"],
                    "Check In": r["check_in"] or "-",
                    "Check Out": r["check_out"] or "-",
                    "Status": r["status"],
                }
                for r in records
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No attendance records found yet.")
