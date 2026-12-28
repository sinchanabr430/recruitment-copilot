import streamlit as st

import ui
from src.models.job import EDUCATION_LABELS
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
st.title("My jobs")

jobs = db.list_jobs(recruiter_id=user["id"])
if not jobs:
    st.info("You haven’t posted any jobs yet.")
    st.page_link("views/post_job.py", label="Post a job", icon=":material/add_circle:")
    st.stop()

counts = db.application_counts()
for job in jobs:
    with st.container(border=True):
        left, right = st.columns([4, 1])
        left.markdown(f"#### {ui.esc(job.title)}")
        left.caption(" · ".join(x for x in (job.company, job.location, job.experience_level) if x))
        right.markdown(ui.chips(["Open" if job.status == "open" else "Closed"],
                                "chip-green" if job.status == "open" else "chip-muted"), unsafe_allow_html=True)
        right.caption(f"{counts.get(job.id, 0)} applicant(s)")
        st.markdown(f'<div class="cat">Required</div>{ui.chips(job.required_skills)}', unsafe_allow_html=True)
        if job.preferred_skills:
            st.markdown(f'<div class="cat">Preferred</div>{ui.chips(job.preferred_skills, "chip-muted")}',
                        unsafe_allow_html=True)
        st.caption(f"Experience: {job.min_experience_years:g}+ years · Education: "
                   f"{EDUCATION_LABELS.get(job.education_level, 'Not specified')}")
        b1, b2, b3, _ = st.columns([1.3, 1, 1, 3])
        if b1.button("Rank candidates", key=f"rank_{job.id}", type="primary"):
            st.session_state["rank_job_id"] = job.id
            st.switch_page("views/rank_candidates.py")
        if b2.button("Close job" if job.status == "open" else "Reopen", key=f"toggle_{job.id}"):
            db.set_job_status(job.id, "closed" if job.status == "open" else "open")
            st.rerun()
        if b3.button("Delete", key=f"del_{job.id}"):
            db.delete_job(job.id)
            st.rerun()
