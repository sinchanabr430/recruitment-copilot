import streamlit as st

import ui
from src.matching.engine import rank_jobs_for_candidate
from src.storage import db

user = ui.require_role("candidate")
ui.brand()
st.title("Job matches")
st.caption("Open jobs ranked by how well your profile fits.")

mine = db.get_candidate_by_user(user["id"])
if not mine:
    st.info("Upload your resume first so we can match you with jobs.")
    st.page_link("views/candidate_profile.py", label="View my profile", icon=":material/badge:")
    st.stop()
candidate_id, profile = mine

jobs = db.list_jobs(status="open")
if not jobs:
    st.info("No open jobs yet. Please check back soon.")
    st.stop()

applied = db.applied_job_ids(candidate_id)
min_score = st.slider("Show jobs with a match of at least", 0, 100, 0, step=5)
ranked = [(j, r) for j, r in rank_jobs_for_candidate(profile, jobs) if r.score >= min_score]
if not ranked:
    st.caption("No jobs match this filter.")

for job, result in ranked:
    with st.container(border=True):
        top, side = st.columns([4, 1])
        meta = " · ".join(x for x in (job.company, job.location, job.experience_level) if x)
        top.markdown(f"#### {ui.esc(job.title)}")
        top.caption(meta)
        top.markdown(f"{ui.match_chip(result.label)} **{result.score:.0f}/100**", unsafe_allow_html=True)
        if result.missing_required:
            top.markdown(f'<div class="cat">Missing required skills</div>{ui.chips(result.missing_required, "chip-red")}',
                         unsafe_allow_html=True)
        if job.id in applied:
            side.success("Applied")
        elif side.button("Apply", key=f"apply_{job.id}", type="primary"):
            db.apply_to_job(job.id, candidate_id)
            st.toast(f"Applied to {job.title}")
            st.rerun()
        with st.expander("Why this score?"):
            ui.render_match(result)
        if st.button("Skill gap & learning path", key=f"gap_{job.id}"):
            st.session_state["gap_job_id"] = job.id
            st.switch_page("views/skill_gap.py")
