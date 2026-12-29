from datetime import date, timedelta
from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_leave_management(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render Leave Balances, Application Form, and Manager/HR Approval Queue."""
    st.header("Leave Management")
    role = user.get("role", "employee")
    my_employee_id = user.get("employee_id")

    try:
        balances = client.get_leave_balances(token)
        leave_types = client.list_leave_types(token)
        requests = client.list_leave_requests(token)
    except httpx.HTTPStatusError as exc:
        st.error(f"Could not load leave data: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Backend connection error: {exc}")
        return

    st.subheader("My Leave Balances")
    if balances:
        cols = st.columns(len(balances))
        for col, bal in zip(cols, balances):
            col.metric(
                bal["leave_type_name"],
                f"{bal['remaining']} days left",
                delta=f"{bal['used']} used / {bal['allocated']} allocated",
                delta_color="off",
            )
    else:
        st.info("No leave balances configured for your profile this year.")

    st.divider()
    tab_apply, tab_history, tab_approvals = st.tabs(
        ["Apply for Leave", "Leave Requests", "Pending Approvals"]
    )

    with tab_apply:
        if not leave_types:
            st.warning("No leave types configured.")
        else:
            type_map = {lt["name"]: lt["id"] for lt in leave_types}
            with st.form("submit_leave_form", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                selected_type = c1.selectbox("Leave Type", list(type_map.keys()))
                default_start = date.today() + timedelta(days=1)
                start_dt = c2.date_input("Start Date", value=default_start)
                end_dt = c3.date_input("End Date", value=default_start)
                reason = st.text_area(
                    "Reason", placeholder="Brief reason for leave request..."
                )
                submitted = st.form_submit_button("Submit Leave Request")

                if submitted:
                    payload = {
                        "leave_type_id": type_map[selected_type],
                        "start_date": start_dt.isoformat(),
                        "end_date": end_dt.isoformat(),
                        "reason": reason.strip() or None,
                    }
                    try:
                        created = client.submit_leave_request(token, payload)
                        st.success(
                            f"Submitted pending request #{created['id']} for {created['days_requested']} working day(s)."
                        )
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Could not submit leave request: {exc.response.text}")

    with tab_history:
        if requests:
            st.dataframe(
                [
                    {
                        "ID": r["id"],
                        "Employee": f"{r['employee_name']} ({r['employee_code']})",
                        "Type": r["leave_type_name"],
                        "Start": r["start_date"],
                        "End": r["end_date"],
                        "Working Days": r["days_requested"],
                        "Status": r["status"],
                        "Approver": r["approver_name"] or "-",
                        "Notes": r["decision_notes"] or "-",
                    }
                    for r in requests
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No leave requests found.")

    with tab_approvals:
        if role not in ("manager", "hr_admin"):
            st.info("Only authorized managers and HR administrators can approve leave.")
            return

        pending = [
            r
            for r in requests
            if r["status"] == "pending" and r["employee_id"] != my_employee_id
        ]
        if not pending:
            st.info("No pending leave requests awaiting your approval.")
            return

        for req in pending:
            with st.container(border=True):
                st.markdown(
                    f"**#{req['id']} — {req['employee_name']} ({req['employee_code']})** | "
                    f"{req['leave_type_name']} | {req['start_date']} to {req['end_date']} "
                    f"({req['days_requested']} working day(s))"
                )
                if req.get("reason"):
                    st.caption(f"Reason: {req['reason']}")

                notes = st.text_input(
                    "Decision notes (optional)",
                    key=f"decision_notes_{req['id']}",
                )
                btn_col1, btn_col2, _ = st.columns([1, 1, 4])
                if btn_col1.button("Approve", key=f"approve_{req['id']}", type="primary"):
                    try:
                        client.decide_leave_request(
                            token, req["id"], approve=True, notes=notes or None
                        )
                        st.success(f"Approved request #{req['id']}.")
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Approval failed: {exc.response.text}")

                if btn_col2.button("Reject", key=f"reject_{req['id']}"):
                    try:
                        client.decide_leave_request(
                            token, req["id"], approve=False, notes=notes or None
                        )
                        st.warning(f"Rejected request #{req['id']}.")
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Rejection failed: {exc.response.text}")
