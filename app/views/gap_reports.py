import pandas as pd
import streamlit as st

import ui
from src.matching.batch import generate_gap_reports, reports_zip, summary_csv
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
ui.page_header("Skill-gap reports", "A gap report and learning path for every candidate, in one click.", "MILESTONE 2")

jobs = db.list_jobs(recruiter_id=user["id"])
if not jobs:
    st.info("Post a job first, then come back to generate reports.")
    st.page_link("views/post_job.py", label="Post a job", icon=":material/add_circle:")
    st.stop()

ids = [j.id for j in jobs]
job_id = st.selectbox("Job", ids, format_func=lambda i: next(j.title for j in jobs if j.id == i))
job = next(j for j in jobs if j.id == job_id)
scope = st.radio("Candidates", ["All candidates", "Applicants only"], horizontal=True)
applicant_ids = db.list_applicant_ids(job.id)
pool = [(cid, p) for cid, _, p in db.list_profiles() if scope == "All candidates" or cid in applicant_ids]
if not pool:
    st.info("No candidates yet.")
    st.stop()

result = generate_gap_reports(job, pool)
m1, m2, m3 = st.columns(3)
m1.metric("Reports generated", f"{len(result.reports)} of {result.total_candidates}")
m2.metric("Coverage", f"{result.coverage:.0%}")
m3.metric("Candidates with no gaps", sum(1 for r in result.reports if r.gap_count == 0))

table = pd.DataFrame([{
    "Candidate": r.name, "Score": round(r.match.score), "Match": r.match.label,
    "Missing required": len(r.match.missing_required), "Missing preferred": len(r.match.missing_preferred),
    "Learning hours": r.plan.total_hours, "Weeks": r.plan.weeks,
} for r in result.reports])
st.dataframe(table, width="stretch", hide_index=True)

d1, d2, _ = st.columns([1.4, 1.4, 3])
d1.download_button("Download all reports (ZIP)", reports_zip(job, result),
                   file_name=f"gap_reports_{job.title.replace(' ', '_')}.zip", mime="application/zip")
d2.download_button("Summary (CSV)", summary_csv(result),
                   file_name=f"gap_summary_{job.title.replace(' ', '_')}.csv", mime="text/csv")

st.subheader("Read a report")
pick = st.selectbox("Candidate", [r.candidate_id for r in result.reports],
                    format_func=lambda i: next(f"{r.name} – {r.match.score:.0f}/100" for r in result.reports
                                               if r.candidate_id == i))
chosen = next(r for r in result.reports if r.candidate_id == pick)
ui.render_match(chosen.match)
with st.expander("Learning path", expanded=True):
    ui.render_learning_plan(chosen.plan)
with st.expander("Report as Markdown"):
    st.code(chosen.markdown, language="markdown")