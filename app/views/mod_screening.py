import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src.matching.engine import rank_candidates
from src.moderation import pipeline
from src.moderation import service as mod
from src.storage import db

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Screening tools", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Screening tools", "Score the whole pool against a job and act on the result in bulk.", "MODERATOR WORKSPACE")

jobs = db.list_jobs(status="open")
if not jobs:
    st.info("There are no open jobs to screen against.")
    st.stop()

c1, c2 = st.columns([3, 2])
job_id = c1.selectbox("Job", [j.id for j in jobs], format_func=lambda i: next(j.title for j in jobs if j.id == i))
threshold = c2.slider("Shortlist threshold", 0, 100, 65, step=5)
job = next(j for j in jobs if j.id == job_id)

reviews = {r.id: r for r in mod.list_reviews()}
pool = [(cid, p) for cid, _, p in db.list_profiles() if reviews.get(cid) and reviews[cid].status != "rejected"]
if not pool:
    st.info("No candidate profiles to screen yet.")
    st.stop()

ranked = rank_candidates(job, pool)
table = pd.DataFrame([{"Rank": i, "ID": rc.candidate_id, "Candidate": mod.display_name(rc.profile.name, rc.candidate_id),
                       "Score": round(rc.result.score), "Match": rc.result.label,
                       "Review": reviews[rc.candidate_id].status_label,
                       "Missing required": ", ".join(rc.result.missing_required[:4]) or "—"}
                      for i, rc in enumerate(ranked, 1)])
st.dataframe(table, hide_index=True, width="stretch")

above = [rc for rc in ranked if rc.result.score >= threshold]
pending_above = [rc.candidate_id for rc in above if reviews[rc.candidate_id].status == "pending"
                 and reviews[rc.candidate_id].name and reviews[rc.candidate_id].email]
applicants = db.list_applicant_ids(job.id)
st.markdown(f"**{len(above)}** candidate(s) score {threshold}+ · **{len(pending_above)}** of them are pending review "
            "with a name and e-mail.")
a, b, _ = st.columns([1.6, 1.6, 3])
if a.button(f"Approve {len(pending_above)} pending", disabled=not pending_above, type="primary"):
    mod.approve_candidates(admin, pending_above, f"Screened ≥{threshold} for {job.title}")
    ui.flash(f"{len(pending_above)} profile(s) approved.")
    st.rerun()
to_move = [a_["id"] for a_ in pipeline.list_applications(stage="applied", job_id=job.id)
           if a_["candidate_id"] in {rc.candidate_id for rc in above}]
if b.button(f"Move {len(to_move)} applicant(s) to Screening", disabled=not to_move):
    pipeline.set_stage(admin, to_move, "screening")
    ui.flash("Applications moved to Screening.")
    st.rerun()
st.caption("Scores come from the explainable rule-based engine (see README). Nothing is changed until you click a button.")
