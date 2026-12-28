import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src.ats import registry
from src.ats.sync import last_runs
from src.moderation import pipeline
from src.moderation import service as mod
from src.storage import db

ui.require_role("admin")
ui.show_flash()
ws.topbar("Dashboard", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Dashboard", "What needs your attention today.", "MODERATOR WORKSPACE")

badge = mod.sidebar_counts()
reviews = mod.review_counts()
stats = db.platform_stats()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Candidates to review", badge["reviews_pending"])
c2.metric("Jobs awaiting approval", badge["jobs_pending"])
c3.metric("Interviews scheduled", badge["interviews_scheduled"])
c4.metric("Open jobs", stats["open_jobs"])

st.write("")
left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("##### Hiring funnel")
    f = pipeline.funnel()
    if sum(f.values()):
        st.bar_chart(pd.DataFrame({"Applications": [f[s] for s in pipeline.STAGES]},
                                  index=[pipeline.STAGE_LABELS[s] for s in pipeline.STAGES]))
    else:
        st.caption("No applications yet.")
with right, st.container(border=True):
    st.markdown("##### Review status")
    if reviews["total"]:
        st.bar_chart(pd.DataFrame({"Candidates": [reviews[k] for k in mod.STATUS_LABELS]},
                                  index=list(mod.STATUS_LABELS.values())))
    else:
        st.caption("No candidate profiles yet.")

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("##### ATS synchronisation")
    runs = last_runs(1)
    if not registry.is_configured():
        st.caption("No ATS connected. Open **ATS integration** to set it up.")
    elif runs:
        r = runs[0]
        st.markdown(f"Last sync: **{r['status']}** · {r['started_at']} · trigger: {r['trigger']}")
        if r["error"]:
            st.error(r["error"])
    else:
        st.caption("Connected, but no sync has run yet.")
with right, st.container(border=True):
    st.markdown("##### Recent activity")
    log = db.list_admin_log(8)
    if log:
        st.dataframe(pd.DataFrame(log).rename(columns={"admin_name": "By", "action": "Action", "target": "Target",
                                                       "created_at": "When"}), hide_index=True, width="stretch")
    else:
        st.caption("Moderator actions are recorded here.")
