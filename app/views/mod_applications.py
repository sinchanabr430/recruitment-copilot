import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src.moderation import pipeline
from src.storage import db

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Applications", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Applications", "Every application across all jobs, with its pipeline stage.", "MODERATOR WORKSPACE")

jobs = {j.id: j.title for j in db.list_jobs()}
f1, f2 = st.columns(2)
stage_label = f1.selectbox("Stage", ["All"] + [pipeline.STAGE_LABELS[s] for s in pipeline.STAGES])
job_id = f2.selectbox("Job", [0] + list(jobs), format_func=lambda i: "All jobs" if i == 0 else jobs[i])
stage = next((s for s in pipeline.STAGES if pipeline.STAGE_LABELS[s] == stage_label), None)

apps = pipeline.list_applications(stage=stage, job_id=job_id or None)
if not apps:
    st.info("No applications match these filters.")
    st.stop()

table = pd.DataFrame([{"ID": a["id"], "Candidate": a["candidate"], "Job": a["job"], "Company": a["company"] or "—",
                       "Stage": pipeline.STAGE_LABELS.get(a["stage"], a["stage"]),
                       "Source": a["source"], "Applied": (a["applied_at"] or "")[:10]} for a in apps])
picked = ui.selectable_table(table, "apps_tbl")
selected = [apps[i] for i in picked]
if selected:
    c1, c2, _ = st.columns([2, 1, 3])
    new = c1.selectbox("Move to stage", pipeline.STAGES, format_func=pipeline.STAGE_LABELS.get, key="apps_new")
    if c2.button(f"Move {len(selected)}", type="primary"):
        pipeline.set_stage(admin, [a["id"] for a in selected], new)
        ui.reset_selection("apps_tbl")
        ui.flash("Stage updated.")
        st.rerun()
else:
    st.caption("Tick applications to change their stage.")
