from datetime import date
from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_payroll_page(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render My Payroll breakdown and HR Admin payroll management."""
    st.header("Payroll Assistant")
    role = user.get("role", "employee")
    my_emp_id = user.get("employee_id")

    try:
        records = client.list_payroll(token)
    except httpx.HTTPStatusError as exc:
        st.error(f"Could not load payroll records: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Backend connection error: {exc}")
        return

    own_records = [r for r in records if r["employee_id"] == my_emp_id]
    if own_records:
        latest = own_records[0]
        st.subheader(f"My Latest Payslip ({latest['month']})")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Base Salary", f"${latest['base_salary']:,.2f}")
        c2.metric("Allowances", f"+${latest['allowances']:,.2f}")
        c3.metric("Deductions", f"-${latest['deductions']:,.2f}")
        c4.metric("Net Salary", f"${latest['net_salary']:,.2f}")
    else:
        st.info("No payslip records found for your profile yet.")

    st.divider()
    if role == "hr_admin":
        tab_records, tab_create, tab_missing = st.tabs(
            ["Authorized Payroll Records", "Generate Payroll Entry", "Missing Payroll Check"]
        )
    else:
        tab_records = st.container()
        tab_create = None
        tab_missing = None

    with tab_records:
        if records:
            st.dataframe(
                [
                    {
                        "Employee": f"{r['employee_name']} ({r['employee_code']})",
                        "Month": r["month"],
                        "Base": f"${r['base_salary']:,.2f}",
                        "Allowances": f"${r['allowances']:,.2f}",
                        "Deductions": f"${r['deductions']:,.2f}",
                        "Net Salary": f"${r['net_salary']:,.2f}",
                    }
                    for r in records
                ],
                use_container_width=True,
                hide_index=True,
            )

    if tab_create is not None:
        with tab_create:
            try:
                employees = client.list_employees(token)
            except httpx.HTTPError as exc:
                st.error(f"Could not load employees: {exc}")
                employees = []

            if employees:
                emp_map = {
                    f"{e['employee_code']} — {e['name']}": e["id"]
                    for e in employees
                }
                with st.form("create_payroll_form", clear_on_submit=True):
                    selected_emp = st.selectbox("Employee", list(emp_map.keys()))
                    month_val = st.text_input(
                        "Month (YYYY-MM)",
                        value=date.today().strftime("%Y-%m"),
                    )
                    c1, c2, c3 = st.columns(3)
                    base_salary = c1.number_input("Base Salary", min_value=0.0, value=5000.0, step=100.0)
                    allowances = c2.number_input("Allowances", min_value=0.0, value=500.0, step=50.0)
                    deductions = c3.number_input("Deductions", min_value=0.0, value=450.0, step=50.0)
                    notes = st.text_input("Notes (optional)")
                    if st.form_submit_button("Calculate & Save Payroll"):
                        try:
                            created = client.create_payroll(
                                token,
                                {
                                    "employee_id": emp_map[selected_emp],
                                    "month": month_val.strip(),
                                    "base_salary": base_salary,
                                    "allowances": allowances,
                                    "deductions": deductions,
                                    "notes": notes.strip() or None,
                                },
                            )
                            st.success(
                                f"Saved payroll for {created['employee_name']} ({created['month']}): "
                                f"Net ${created['net_salary']:,.2f}"
                            )
                            st.rerun()
                        except httpx.HTTPStatusError as exc:
                            st.error(f"Payroll creation failed: {exc.response.text}")

    if tab_missing is not None:
        with tab_missing:
            check_month = st.text_input(
                "Check Month (YYYY-MM)",
                value=date.today().strftime("%Y-%m"),
                key="missing_payroll_month",
            )
            if st.button("Check Missing Records"):
                try:
                    missing = client.list_missing_payroll(token, check_month.strip())
                    if missing:
                        st.warning(
                            f"{len(missing)} active employee(s) missing payroll for {check_month}:"
                        )
                        st.dataframe(
                            [
                                {
                                    "Code": e["employee_code"],
                                    "Name": e["name"],
                                    "Department": e.get("department_name") or "-",
                                }
                                for e in missing
                            ],
                            use_container_width=True,
                            hide_index=True,
                        )
                    else:
                        st.success(f"All active employees have payroll records for {check_month}.")
                except httpx.HTTPStatusError as exc:
                    st.error(f"Check failed: {exc.response.text}")
