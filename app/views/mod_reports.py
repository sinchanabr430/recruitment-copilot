import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src.moderation import pipeline

ui.require_role("admin")
ws.topbar("Hiring reports", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Hiring reports", "Funnel and per-job performance. Download as CSV.", "MODERATOR WORKSPACE")

f = pipeline.funnel()
cols = st.columns(len(pipeline.STAGES))
for col, s in zip(cols, pipeline.STAGES):
    col.metric(pipeline.STAGE_LABELS[s], f[s])

rows = pipeline.per_job_report()
if not rows:
    st.info("No jobs yet.")
    st.stop()
df = pd.DataFrame(rows).rename(columns={"title": "Job", "company": "Company", "status": "Status", "source": "Source",
                                        "applications": "Applications", "interviewing": "Interviewing",
                                        "offers": "Offers", "hired": "Hired"}).drop(columns=["id"])
df = df.fillna(0)
st.dataframe(df, hide_index=True, width="stretch")
st.download_button("Download CSV", df.to_csv(index=False), file_name="hiring_report.csv", mime="text/csv")
