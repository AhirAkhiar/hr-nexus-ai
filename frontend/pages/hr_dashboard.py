from datetime import date
from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_hr_dashboard(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render the HR Manager / HR Admin dashboard backed by RBAC-protected APIs."""
    role = user.get("role", "employee")
    st.header("HR Management Dashboard")

    try:
        employees = client.list_employees(token)
        departments = client.list_departments(token)
    except httpx.HTTPStatusError as exc:
        st.error(f"Failed to load HR data: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Could not connect to backend: {exc}")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Visible Employees", len(employees))
    col2.metric("Departments", len(departments))
    active_count = sum(1 for emp in employees if emp.get("status") == "active")
    col3.metric("Active Employees", active_count)

    tab_directory, tab_manage, tab_docs, tab_audit = st.tabs(
        [
            "Authorized Employee Directory",
            "Add / Edit Employee",
            "HR Documents",
            "Audit Logs",
        ]
    )

    with tab_directory:
        if role == "manager":
            st.caption("Showing yourself and your direct reports only (Manager RBAC).")
        else:
            st.caption("Showing all company employees (HR Admin RBAC).")
        if employees:
            st.dataframe(employees, use_container_width=True, hide_index=True)
        else:
            st.info("No employee records available for your scope.")

    with tab_manage:
        if role != "hr_admin":
            st.info("Only HR Administrators can create or edit employee records.")
        else:
            dept_map = {d["name"]: d["id"] for d in departments}
            mgr_map = {f"{e['employee_code']} — {e['name']}": e["id"] for e in employees}

            st.subheader("Create Employee")
            with st.form("create_employee_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                emp_code = c1.text_input("Employee Code", placeholder="EMP-1005")
                name = c2.text_input("Full Name", placeholder="Jordan Lee")
                email = c1.text_input("Email", placeholder="jordan.lee@hrnexus.demo")
                phone = c2.text_input("Phone", placeholder="+1-555-0105")
                dept_name = c1.selectbox(
                    "Department", ["(None)"] + list(dept_map.keys())
                )
                mgr_label = c2.selectbox(
                    "Manager", ["(None)"] + list(mgr_map.keys())
                )
                designation = c1.text_input(
                    "Designation", placeholder="Software Engineer"
                )
                joining_date = c2.date_input("Joining Date", value=date.today())
                submitted = st.form_submit_button("Create Employee")

                if submitted:
                    payload = {
                        "employee_code": emp_code.strip(),
                        "name": name.strip(),
                        "email": email.strip(),
                        "phone": phone.strip() or None,
                        "department_id": dept_map.get(dept_name),
                        "manager_id": mgr_map.get(mgr_label),
                        "designation": designation.strip() or None,
                        "joining_date": joining_date.isoformat(),
                    }
                    try:
                        created = client.create_employee(token, payload)
                        st.success(
                            f"Created employee {created['name']} ({created['employee_code']})."
                        )
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Error creating employee: {exc.response.text}")

            st.divider()
            st.subheader("Edit Existing Employee")
            if employees:
                emp_lookup = {
                    f"{e['employee_code']} — {e['name']}": e for e in employees
                }
                selected_key = st.selectbox(
                    "Select Employee to Edit", list(emp_lookup.keys())
                )
                emp = emp_lookup[selected_key]
                dept_names = ["(None)"] + list(dept_map.keys())
                cur_dept = emp.get("department_name")
                dept_idx = dept_names.index(cur_dept) if cur_dept in dept_names else 0

                other_mgrs = {
                    k: v for k, v in mgr_map.items() if v != emp["id"]
                }
                mgr_labels = ["(None)"] + list(other_mgrs.keys())
                cur_mgr_idx = 0
                for idx, lbl in enumerate(mgr_labels[1:], start=1):
                    if other_mgrs[lbl] == emp.get("manager_id"):
                        cur_mgr_idx = idx
                        break

                statuses = ["active", "inactive", "on_leave"]
                status_idx = statuses.index(emp["status"]) if emp.get("status") in statuses else 0

                with st.form(f"edit_employee_form_{emp['id']}"):
                    e1, e2 = st.columns(2)
                    edit_name = e1.text_input("Full Name", value=emp["name"])
                    edit_email = e2.text_input("Email", value=emp["email"])
                    edit_phone = e1.text_input("Phone", value=emp.get("phone") or "")
                    edit_desig = e2.text_input(
                        "Designation", value=emp.get("designation") or ""
                    )
                    edit_dept = e1.selectbox("Department", dept_names, index=dept_idx)
                    edit_mgr = e2.selectbox("Manager", mgr_labels, index=cur_mgr_idx)
                    edit_status = e1.selectbox("Status", statuses, index=status_idx)

                    if st.form_submit_button("Save Changes"):
                        patch_payload = {
                            "name": edit_name.strip(),
                            "email": edit_email.strip(),
                            "phone": edit_phone.strip() or None,
                            "designation": edit_desig.strip() or None,
                            "department_id": dept_map.get(edit_dept),
                            "manager_id": other_mgrs.get(edit_mgr),
                            "status": edit_status,
                        }
                        try:
                            updated = client.update_employee(
                                token, emp["id"], patch_payload
                            )
                            st.success(f"Updated {updated['name']} ({updated['employee_code']}).")
                            st.rerun()
                        except httpx.HTTPStatusError as exc:
                            st.error(f"Update failed: {exc.response.text}")

    with tab_docs:
        st.subheader("Knowledge Base Documents")
        try:
            docs = client.list_documents(token)
            if docs:
                for d in docs:
                    with st.container(border=True):
                        d1, d2 = st.columns([5, 1])
                        d1.markdown(
                            f"**{d['title']}** (`#{d['id']}`) — "
                            f"category: `{d['category']}` · visibility: `{d['access_level']}` · "
                            f"{d['chunk_count']} chunk(s)"
                        )
                        if role == "hr_admin":
                            if d2.button(
                                "Delete",
                                key=f"delete_doc_{d['id']}",
                                use_container_width=True,
                            ):
                                try:
                                    client.delete_document(token, d["id"])
                                    st.success(f"Deleted '{d['title']}'.")
                                    st.rerun()
                                except httpx.HTTPStatusError as exc:
                                    st.error(f"Delete failed: {exc.response.text}")
            else:
                st.info("No documents indexed yet.")
        except httpx.HTTPError as exc:
            st.error(f"Could not fetch documents: {exc}")

        st.divider()
        st.subheader("Upload & Index HR Policy")
        access_options = (
            ["all_employees", "managers_and_hr", "hr_only"]
            if role == "hr_admin"
            else ["all_employees", "managers_and_hr"]
        )
        with st.form("upload_policy_form", clear_on_submit=True):
            title = st.text_input("Document Title", placeholder="Remote Work Policy")
            category = st.text_input("Category", value="policy")
            access_level = st.selectbox("Access Level", access_options)
            uploaded_file = st.file_uploader(
                "Policy File (PDF, DOCX, TXT, MD — max 10 MB)",
                type=["pdf", "docx", "txt", "md"],
            )
            upload_btn = st.form_submit_button("Upload & Index")
            if upload_btn:
                if not uploaded_file:
                    st.error("Please select a file to upload.")
                else:
                    try:
                        doc = client.upload_document(
                            token,
                            filename=uploaded_file.name,
                            file_bytes=uploaded_file.getvalue(),
                            title=title.strip() or uploaded_file.name,
                            category=category.strip() or "policy",
                            access_level=access_level,
                        )
                        st.success(
                            f"Indexed '{doc['title']}' ({doc['chunk_count']} chunks)."
                        )
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Upload failed: {exc.response.text}")

    with tab_audit:
        if role != "hr_admin":
            st.info("Only HR Administrators can view audit logs.")
        else:
            try:
                logs = client.list_audit_logs(token, limit=50)
                if logs:
                    st.dataframe(logs, use_container_width=True, hide_index=True)
                else:
                    st.info("No audit logs recorded yet.")
            except httpx.HTTPStatusError as exc:
                st.error(f"Could not fetch audit logs: {exc.response.text}")
