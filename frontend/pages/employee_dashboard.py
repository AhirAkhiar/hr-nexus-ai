from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_employee_dashboard(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render the self-service Employee Portal."""
    st.header("Employee Portal")
    employee = user.get("employee")

    if not employee:
        st.warning("No employee profile is currently linked to your account.")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Employee Code", employee.get("employee_code", "-"))
    col2.metric("Department", employee.get("department_name") or "Unassigned")
    col3.metric("Status", employee.get("status", "active").title())

    st.subheader("My Profile")
    profile_col1, profile_col2 = st.columns(2)
    with profile_col1:
        st.write(f"**Full Name:** {employee.get('name', '-')}")
        st.write(f"**Email:** {employee.get('email', '-')}")
        st.write(f"**Phone:** {employee.get('phone') or '-'}")
    with profile_col2:
        st.write(f"**Designation:** {employee.get('designation') or '-'}")
        st.write(f"**Joining Date:** {employee.get('joining_date') or '-'}")
        st.write(f"**Role:** `{user.get('role', 'employee')}`")

    st.divider()
    st.subheader("Authorized HR Policies")
    try:
        docs = client.list_documents(token)
        if docs:
            st.dataframe(
                [
                    {
                        "Title": d["title"],
                        "Category": d["category"],
                        "Visibility": d["access_level"],
                        "Chunks": d["chunk_count"],
                    }
                    for d in docs
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No HR policy documents have been indexed yet.")
    except httpx.HTTPError as exc:
        st.error(f"Could not fetch HR policies: {exc}")
