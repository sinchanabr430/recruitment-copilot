import streamlit as st

import ui
from src.matching.engine import match_candidate_to_job, rank_jobs_for_candidate
from src.matching.learning import build_learning_plan
from src.matching.report import skill_gap_report_md
from src.storage import db

user = ui.require_role("candidate")
ui.brand()
st.title("Skill gap report")
st.caption("See what you already have, what is missing and how to close the gap.")

mine = db.get_candidate_by_user(user["id"])
if not mine:
    st.info("Upload your resume first so we can analyse your skills.")
    st.page_link("views/candidate_profile.py", label="View my profile", icon=":material/badge:")
    st.stop()
candidate_id, profile = mine

jobs = db.list_jobs(status="open")
if not jobs:
    st.info("No open jobs yet. Please check back soon.")
    st.stop()

ordered = [j for j, _ in rank_jobs_for_candidate(profile, jobs)]          # best match first
ids = [j.id for j in ordered]
wanted = st.session_state.get("gap_job_id")
job_id = st.selectbox("Choose a job", ids, index=ids.index(wanted) if wanted in ids else 0,
                      format_func=lambda i: next(f"{j.title} – {j.company}" if j.company else j.title
                                                 for j in ordered if j.id == i))
job = next(j for j in ordered if j.id == job_id)
result = match_candidate_to_job(profile, job)
plan = build_learning_plan(result)

ui.render_match(result)
st.subheader("Recommended learning path")
ui.render_learning_plan(plan)
st.caption("Links point to well-known learning sites; availability can change over time.")

st.download_button("Download report (Markdown)", skill_gap_report_md(profile.name, job, result, plan),
                   file_name=f"skill_gap_{job.title.replace(' ', '_')}.md", mime="text/markdown")
