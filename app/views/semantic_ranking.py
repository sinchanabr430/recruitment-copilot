import pandas as pd
import streamlit as st

import ui
from src.embeddings.generator import get_embedder
from src.matching.semantic import RULE_WEIGHT, SEMANTIC_WEIGHT, rank_semantic
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
ui.page_header("Semantic ranking", "Candidates ranked by a hybrid hiring score: explainable rules plus embedding similarity.",
               "MILESTONE 2")

jobs = db.list_jobs(recruiter_id=user["id"])
if not jobs:
    st.info("Post a job first, then come back to rank candidates.")
    st.page_link("views/post_job.py", label="Post a job", icon=":material/add_circle:")
    st.stop()

ids = [j.id for j in jobs]
job_id = st.selectbox("Job", ids, format_func=lambda i: next(j.title for j in jobs if j.id == i))
job = next(j for j in jobs if j.id == job_id)
scope = st.radio("Candidates", ["All candidates", "Applicants only"], horizontal=True)
applicant_ids = db.list_applicant_ids(job.id)
pool = [(cid, p) for cid, _, p in db.list_profiles() if scope == "All candidates" or cid in applicant_ids]
if not pool:
    st.info("No candidates to rank yet.")
    st.stop()

ranked = rank_semantic(job, pool)
m1, m2, m3 = st.columns(3)
m1.metric("Candidates ranked", len(ranked))
m2.metric("Top hiring score", f"{ranked[0].match.hiring_score:.0f} / 100")
m3.metric("Embedding model", get_embedder().name)
st.caption(f"Hiring score = {RULE_WEIGHT:.0%} rule score (skills, experience, education, evidence) + "
           f"{SEMANTIC_WEIGHT:.0%} semantic similarity between the resume and the job text.")

table = pd.DataFrame([{
    "Rank": i, "Candidate": r.profile.name or "—", "Hiring score": r.match.hiring_score,
    "Rule score": round(r.match.rule.score, 1), "Semantic score": r.match.semantic_score, "Match": r.match.label,
    "Missing required": ", ".join(r.match.rule.missing_required) or "—",
} for i, r in enumerate(ranked, 1)])
st.dataframe(table, width="stretch", hide_index=True)
st.bar_chart(table.set_index("Candidate")[["Hiring score", "Rule score", "Semantic score"]])
st.download_button("Download ranking (CSV)", table.to_csv(index=False),
                   file_name=f"semantic_ranking_{job.title.replace(' ', '_')}.csv", mime="text/csv")

st.subheader("Candidate details")
pick = st.selectbox("Select a candidate", [r.candidate_id for r in ranked],
                    format_func=lambda i: next(f"{r.profile.name or 'Unknown'} – {r.match.hiring_score:.0f}/100"
                                               for r in ranked if r.candidate_id == i))
chosen = next(r for r in ranked if r.candidate_id == pick)
c1, c2, c3 = st.columns(3)
c1.metric("Hiring score", f"{chosen.match.hiring_score:.0f}")
c2.metric("Rule score", f"{chosen.match.rule.score:.0f}")
c3.metric("Semantic similarity", f"{chosen.match.similarity:.2f}")
ui.render_match(chosen.match.rule)