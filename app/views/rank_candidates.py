import pandas as pd
import streamlit as st

import ui
from src.matching.engine import rank_candidates
from src.matching.learning import build_learning_plan
from src.matching.report import ranking_csv, skill_gap_report_md
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
st.title("Rank candidates")
st.caption("Candidates ordered by hiring score for the selected job.")

jobs = db.list_jobs(recruiter_id=user["id"])
if not jobs:
    st.info("Post a job first, then come back to rank candidates.")
    st.page_link("views/post_job.py", label="Post a job", icon=":material/add_circle:")
    st.stop()

ids = [j.id for j in jobs]
wanted = st.session_state.get("rank_job_id")
job_id = st.selectbox("Job", ids, index=ids.index(wanted) if wanted in ids else 0,
                      format_func=lambda i: next(j.title for j in jobs if j.id == i))
job = next(j for j in jobs if j.id == job_id)

c1, c2 = st.columns([2, 2])
scope = c1.radio("Candidates", ["Applicants only", "All candidates"], horizontal=True)
min_score = c2.slider("Minimum score", 0, 100, 0, step=5)

applicant_ids = db.list_applicant_ids(job.id)
pool = [(cid, p) for cid, _, p in db.list_profiles() if scope == "All candidates" or cid in applicant_ids]
ranked = [rc for rc in rank_candidates(job, pool) if rc.result.score >= min_score]

if not pool:
    st.info("No applicants yet. Switch to “All candidates” to rank everyone in the talent pool.")
    st.stop()
if not ranked:
    st.caption("No candidates reach this minimum score.")
    st.stop()

table = pd.DataFrame([{
    "Rank": i,
    "Candidate": rc.profile.name or "—",
    "Score": rc.result.score,
    "Match": rc.result.label,
    "Required skills": f"{len(rc.result.matched_required) + len(rc.result.related_required)}/{rc.result.required_total}",
    "Experience": ui.years_label(rc.profile.total_experience_years),
    "Applied": "Yes" if rc.candidate_id in applicant_ids else "No",
} for i, rc in enumerate(ranked, 1)])
st.dataframe(table, width="stretch", hide_index=True)
st.download_button("Download ranking (CSV)", ranking_csv(ranked, applicant_ids),
                   file_name=f"ranking_{job.title.replace(' ', '_')}.csv", mime="text/csv")

st.subheader("Candidate details")
pick = st.selectbox("Select a candidate", [rc.candidate_id for rc in ranked],
                    format_func=lambda i: next(f"{rc.profile.name or 'Unknown'} – {rc.result.score:.0f}/100"
                                               for rc in ranked if rc.candidate_id == i))
chosen = next(rc for rc in ranked if rc.candidate_id == pick)
ui.render_match(chosen.result)

plan = build_learning_plan(chosen.result)
with st.expander("Skill gaps and what this candidate would need to learn"):
    ui.render_learning_plan(plan)
with st.expander("Full candidate profile"):
    ui.render_profile(chosen.profile, key=f"rank{pick}", editable=False)
st.download_button("Download candidate report (Markdown)",
                   skill_gap_report_md(chosen.profile.name, job, chosen.result, plan),
                   file_name=f"candidate_{pick}_report.md", mime="text/markdown")
