import pandas as pd
import streamlit as st

import ui
from src.admin.service import delete_job_postings, set_job_open
from src.models.job import EDUCATION_LABELS
from src.storage import db

admin = ui.require_role("admin")
ui.brand()
ui.show_flash()
ui.page_header("Job postings", "Every job posted by every recruiter. Close, reopen or remove postings.", "ADMINISTRATION")

jobs = db.list_jobs()
owners = {u["id"]: u["name"] for u in db.list_users()}
counts = db.application_counts()

f1, f2, f3 = st.columns([1.2, 1.6, 2.4])
status = f1.selectbox("Status", ["All", "Open", "Closed"])
recruiter = f2.selectbox("Recruiter", ["All"] + sorted({owners.get(j.recruiter_id, "Unknown") for j in jobs}))
query = f3.text_input("Search by title, company or skill", placeholder="e.g. Data Analyst").strip().lower()

visible = [j for j in jobs
           if (status == "All" or j.status == status.lower())
           and (recruiter == "All" or owners.get(j.recruiter_id, "Unknown") == recruiter)
           and (not query or query in " ".join([j.title, j.company, *j.required_skills]).lower())]

m1, m2, m3 = st.columns(3)
m1.metric("Jobs shown", f"{len(visible)} of {len(jobs)}")
m2.metric("Open", sum(1 for j in visible if j.status == "open"))
m3.metric("Applications", sum(counts.get(j.id, 0) for j in visible))

if not visible:
    st.info("No job postings match these filters.")
    st.stop()

table = pd.DataFrame([{
    "ID": j.id, "Title": j.title, "Company": j.company or "—", "Recruiter": owners.get(j.recruiter_id, "Unknown"),
    "Location": j.location or "—", "Required skills": len(j.required_skills), "Applicants": counts.get(j.id, 0),
    "Status": "Open" if j.status == "open" else "Closed", "Posted": (j.created_at or "")[:10],
} for j in visible])
picked = ui.selectable_table(table, "jobs_tbl")
selected = [visible[i] for i in picked]

st.write("")
if not selected:
    st.caption("Select one or more rows to manage them, or a single row to see its details.")
else:
    st.markdown(f"**{len(selected)} selected**")
    b1, b2, b3, _ = st.columns([1.1, 1.1, 1.1, 3])
    if b1.button("Close", disabled=all(j.status == "closed" for j in selected)):
        set_job_open(admin, [j.id for j in selected], False)
        ui.flash("Selected jobs closed.")
        ui.reset_selection("jobs_tbl")
        st.rerun()
    if b2.button("Reopen", disabled=all(j.status == "open" for j in selected)):
        set_job_open(admin, [j.id for j in selected], True)
        ui.flash("Selected jobs reopened.")
        ui.reset_selection("jobs_tbl")
        st.rerun()
    if b3.button("Delete", type="primary"):
        ids = [j.id for j in selected]

        def _do():
            n = delete_job_postings(admin, ids)
            ui.reset_selection("jobs_tbl")
            return f"{n} job posting(s) deleted."

        ui.confirm_delete(f"This permanently deletes {len(selected)} job posting(s) and all applications to them.",
                          [f"{j.title} · {j.company or 'no company'} (#{j.id})" for j in selected], _do)

    if len(selected) == 1:
        job = selected[0]
        with st.container(border=True):
            st.markdown(f"#### {ui.esc(job.title)}")
            st.caption(" · ".join(x for x in (job.company, job.location, job.experience_level,
                                              f"Posted by {owners.get(job.recruiter_id, 'Unknown')}") if x))
            st.markdown(f'<div class="cat">Required</div>{ui.chips(job.required_skills)}', unsafe_allow_html=True)
            if job.preferred_skills:
                st.markdown(f'<div class="cat">Preferred</div>{ui.chips(job.preferred_skills, "chip-muted")}',
                            unsafe_allow_html=True)
            st.caption(f"Experience: {job.min_experience_years:g}+ years · Education: "
                       f"{EDUCATION_LABELS.get(job.education_level, 'Not specified')}")
            if job.description:
                with st.expander("Job description"):
                    st.write(job.description)
            applicants = [a for a in db.list_applications() if a["job_id"] == job.id]
            st.markdown("**Applicants**")
            if applicants:
                st.dataframe(pd.DataFrame(applicants)[["candidate", "applied_at"]]
                             .rename(columns={"candidate": "Candidate", "applied_at": "Applied"}),
                             hide_index=True, width="stretch")
            else:
                st.caption("No applications yet.")
