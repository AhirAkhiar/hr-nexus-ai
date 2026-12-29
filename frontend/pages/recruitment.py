from datetime import date, datetime, time, timedelta
from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def render_recruitment_page(
    client: APIClient, token: str, user: dict[str, Any]
) -> None:
    """Render Recruitment, CV Screening, and Interview Scheduling (HR Admin / Assigned Manager)."""
    st.header("Recruitment & CV Screening")
    role = user.get("role", "employee")
    if role not in ("hr_admin", "manager"):
        st.warning("Recruitment tools are restricted to HR Administrators and Hiring Managers.")
        return

    try:
        jobs = client.list_jobs(token)
        applications = client.list_applications(token)
        interviews = client.list_interviews(token)
        departments = client.list_departments(token)
    except httpx.HTTPStatusError as exc:
        st.error(f"Could not load recruitment data: {exc.response.text}")
        return
    except httpx.RequestError as exc:
        st.error(f"Backend connection error: {exc}")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Authorized Positions", len(jobs))
    c2.metric("Applications", len(applications))
    c3.metric("Scheduled Interviews", len(interviews))

    tab_jobs, tab_upload, tab_review, tab_interviews = st.tabs(
        ["Positions", "Upload & Screen CV", "Applications Review", "Interviews"]
    )

    with tab_jobs:
        if jobs:
            st.dataframe(
                [
                    {
                        "ID": j["id"],
                        "Title": j["title"],
                        "Department": j.get("department_name") or "-",
                        "Hiring Manager": j.get("hiring_manager_name") or "-",
                        "Requirements": j.get("requirements") or "-",
                        "Status": j["status"],
                    }
                    for j in jobs
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No job positions in your authorized scope.")

        st.divider()
        st.subheader("Create Job Position")
        dept_map = {d["name"]: d["id"] for d in departments}
        with st.form("create_job_form", clear_on_submit=True):
            title = st.text_input("Job Title", placeholder="Senior Python Engineer")
            dept_name = st.selectbox("Department", ["(None)"] + list(dept_map.keys()))
            requirements = st.text_input(
                "Key Requirements (comma-separated)",
                placeholder="Python, FastAPI, PostgreSQL, Docker",
            )
            description = st.text_area("Role Description")
            submitted = st.form_submit_button("Open Position")
            if submitted:
                payload: dict[str, Any] = {
                    "title": title.strip(),
                    "department_id": dept_map.get(dept_name),
                    "requirements": requirements.strip() or None,
                    "description": description.strip() or None,
                }
                if role == "manager":
                    payload["hiring_manager_id"] = user.get("employee_id")
                try:
                    created = client.create_job(token, payload)
                    st.success(f"Opened job #{created['id']} ({created['title']}).")
                    st.rerun()
                except httpx.HTTPStatusError as exc:
                    st.error(f"Could not create job: {exc.response.text}")

    with tab_upload:
        if not jobs:
            st.info("Open a job position first before uploading candidate CVs.")
        else:
            job_map = {f"#{j['id']} — {j['title']}": j["id"] for j in jobs}
            with st.form("upload_cv_form", clear_on_submit=True):
                selected_job = st.selectbox("Target Position", list(job_map.keys()))
                col_a, col_b = st.columns(2)
                cand_name = col_a.text_input(
                    "Candidate Name", placeholder="Demo Candidate C"
                )
                cand_email = col_b.text_input(
                    "Candidate Email", placeholder="candidate.c@example.com"
                )
                cand_phone = col_a.text_input("Phone (optional)", placeholder="+1-555-0199")
                cv_file = st.file_uploader(
                    "Candidate CV (PDF, DOCX, TXT, MD)",
                    type=["pdf", "docx", "txt", "md"],
                )
                upload_btn = st.form_submit_button("Upload & Screen CV")
                if upload_btn:
                    if not cv_file:
                        st.error("Please select a CV file.")
                    else:
                        try:
                            app = client.upload_cv(
                                token,
                                job_id=job_map[selected_job],
                                candidate_name=cand_name.strip(),
                                candidate_email=cand_email.strip(),
                                candidate_phone=cand_phone.strip() or None,
                                filename=cv_file.name,
                                file_bytes=cv_file.getvalue(),
                            )
                            st.success(
                                f"Screened CV for {app['candidate_name']} — extracted {len(app['extracted_skills'])} skills."
                            )
                            st.rerun()
                        except httpx.HTTPStatusError as exc:
                            st.error(f"CV screening failed: {exc.response.text}")

    with tab_review:
        st.caption(
            "AI summaries and interview topics are advisory only — recruiters retain all hiring decisions."
        )
        if not applications:
            st.info("No applications in your scope.")
        else:
            statuses = ["received", "screening", "interview", "offer", "rejected", "hired"]
            for app in applications:
                with st.container(border=True):
                    st.markdown(
                        f"**#{app['id']} — {app['candidate_name']}** (`{app['candidate_email']}`) "
                        f"for *{app['job_title']}* | Status: **`{app['status']}`**"
                    )
                    skills = ", ".join(app.get("extracted_skills") or []) or "None extracted"
                    st.write(f"**Extracted Skills:** {skills}")
                    st.write(f"**Summary:** {app.get('ai_summary') or '-'}")
                    if app.get("suggested_questions"):
                        with st.expander("Suggested Interview Topics"):
                            for q in app["suggested_questions"]:
                                st.markdown(f"- {q}")

                    col_s, col_n, col_b = st.columns([2, 3, 1])
                    cur_idx = statuses.index(app["status"]) if app["status"] in statuses else 0
                    new_status = col_s.selectbox(
                        "Decision Status",
                        statuses,
                        index=cur_idx,
                        key=f"app_status_{app['id']}",
                    )
                    notes = col_n.text_input(
                        "Recruiter Notes",
                        value=app.get("recruiter_notes") or "",
                        key=f"app_notes_{app['id']}",
                    )
                    if col_b.button("Save", key=f"save_app_{app['id']}"):
                        try:
                            client.update_application_status(
                                token,
                                app["id"],
                                status=new_status,
                                recruiter_notes=notes or None,
                            )
                            st.success(f"Updated application #{app['id']}.")
                            st.rerun()
                        except httpx.HTTPStatusError as exc:
                            st.error(f"Update failed: {exc.response.text}")

    with tab_interviews:
        if interviews:
            st.dataframe(
                [
                    {
                        "ID": iv["id"],
                        "Candidate": iv["candidate_name"],
                        "Position": iv["job_title"],
                        "Scheduled At": iv["scheduled_at"],
                        "Interviewer": iv.get("interviewer_name") or "-",
                        "Status": iv["status"],
                    }
                    for iv in interviews
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No interviews scheduled yet.")

        if applications:
            st.divider()
            st.subheader("Schedule Interview")
            app_map = {
                f"#{a['id']} — {a['candidate_name']} ({a['job_title']})": a["id"]
                for a in applications
            }
            with st.form("schedule_interview_form", clear_on_submit=True):
                selected_app = st.selectbox("Application", list(app_map.keys()))
                c_dt, c_tm = st.columns(2)
                iv_date = c_dt.date_input(
                    "Interview Date", value=date.today() + timedelta(days=2)
                )
                iv_time = c_tm.time_input("Interview Time", value=time(10, 0))
                feedback = st.text_input("Notes / Agenda")
                if st.form_submit_button("Schedule Interview"):
                    scheduled_dt = datetime.combine(iv_date, iv_time)
                    try:
                        created_iv = client.schedule_interview(
                            token,
                            {
                                "application_id": app_map[selected_app],
                                "scheduled_at": scheduled_dt.isoformat(),
                                "feedback": feedback.strip() or None,
                            },
                        )
                        st.success(
                            f"Scheduled interview #{created_iv['id']} for {created_iv['candidate_name']}."
                        )
                        st.rerun()
                    except httpx.HTTPStatusError as exc:
                        st.error(f"Could not schedule interview: {exc.response.text}")
