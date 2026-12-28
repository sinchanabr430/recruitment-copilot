import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src.moderation import service as mod
from src.storage import db

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Approval queue", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Approval queue", "Jobs posted by recruiters go live only after you approve them.", "MODERATOR WORKSPACE")

jobs = mod.pending_jobs()
if not jobs:
    st.markdown('<div class="ws-card"><div class="ws-empty">Nothing is waiting for approval.</div></div>',
                unsafe_allow_html=True)
    st.stop()

owners = {u["id"]: u["name"] for u in db.list_users()}
table = pd.DataFrame([{"ID": j.id, "Title": j.title, "Company": j.company or "—",
                       "Posted by": owners.get(j.recruiter_id, "Unknown"),
                       "Required skills": ", ".join(j.required_skills[:5]), "Posted": (j.created_at or "")[:10]}
                      for j in jobs])
picked = ui.selectable_table(table, "appr_tbl")
selected = [jobs[i] for i in picked]

if not selected:
    st.caption("Tick one or more jobs to approve or reject them.")
    st.stop()

if len(selected) == 1:
    j = selected[0]
    with st.container(border=True):
        st.markdown(f"#### {ui.esc(j.title)}")
        st.caption(" · ".join(x for x in (j.company, j.location, j.experience_level) if x))
        st.markdown(f'<div class="cat">Required</div>{ui.chips(j.required_skills)}', unsafe_allow_html=True)
        if j.preferred_skills:
            st.markdown(f'<div class="cat">Preferred</div>{ui.chips(j.preferred_skills, "chip-muted")}', unsafe_allow_html=True)
        if j.description:
            with st.expander("Job description"):
                st.write(j.description)

note = st.text_input("Reason (required when rejecting - the recruiter will see it)")
a, b, _ = st.columns([1.2, 1.2, 4])
if a.button(f"Approve {len(selected)}", type="primary"):
    n = mod.approve_jobs(admin, [j.id for j in selected])
    ui.reset_selection("appr_tbl")
    ui.flash(f"{n} job(s) approved and published.")
    st.rerun()
if b.button("Reject"):
    try:
        n = mod.reject_jobs(admin, [j.id for j in selected], note)
        ui.reset_selection("appr_tbl")
        ui.flash(f"{n} job(s) rejected.", "warning")
        st.rerun()
    except mod.ModerationError as exc:
        st.error(str(exc))
