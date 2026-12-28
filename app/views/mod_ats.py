import pandas as pd
import streamlit as st

import ui
import workspace as ws
from src import config
from src.ats import ATSError, registry
from src.ats.sync import last_runs, run_sync

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("ATS integration", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("ATS integration", "Pull live jobs, candidates and applications from your applicant tracking system.",
               "SETTINGS")

if not registry.is_configured():
    st.warning("No ATS is connected yet. Credentials are read from environment variables - never typed into this page "
               "or stored in the database.")
    with st.expander("How to connect Greenhouse (Harvest v3)", expanded=True):
        st.markdown("""
1. In Greenhouse open **Configure → Dev Center → API Credential Management → Create new API credential**
   and choose **Harvest V3 (OAuth)**. Grant read access to *jobs*, *candidates* and *applications*
   (`harvest:jobs:list`, `harvest:candidates:list`, `harvest:applications:list`).
2. Copy the **Client ID** and **Client Secret** (the secret is shown once).
3. Put them in `.env` next to `app/` (copy `.env.example`), or in your host's secret manager:
```
ATS_PROVIDER=greenhouse
GREENHOUSE_CLIENT_ID=...
GREENHOUSE_CLIENT_SECRET=...
```
4. Restart the app and come back to this page.

Greenhouse retired the old API-key Harvest v1/v2 on 31 Aug 2026, so only v3 OAuth credentials work.""")
    st.stop()

try:
    provider = registry.get_provider()
except ATSError as exc:
    st.error(str(exc))
    st.stop()

with st.container(border=True):
    st.markdown(f"##### {provider.label}")
    st.caption(f"API: {config.GREENHOUSE_API_BASE} · environment: {config.APP_ENV} · "
               f"imports {'are auto-approved' if config.ATS_AUTO_APPROVE_IMPORTS else 'wait in Candidate reviews'}")
    c1, c2, c3 = st.columns([1.2, 1.2, 1.2])
    if c1.button("Test connection"):
        with st.spinner("Contacting the ATS…"):
            status = provider.check_connection()
        st.session_state["_ats_top"] = ("on" if status.ok else "bad", "Greenhouse connected" if status.ok else "ATS error")
        (st.success if status.ok else st.error)(f"{status.message}  ({status.latency_ms} ms)")
        for d in status.detail:
            st.caption(f"✓ {d}")
    full = c3.checkbox("Full re-sync", help="Re-read everything instead of only changes since the last successful run.")
    if c2.button("Sync now", type="primary"):
        try:
            with st.spinner("Syncing - this can take a minute for large accounts…"):
                s = run_sync(provider, trigger=f"manual:{admin['name']}", full=full)
            st.success(f"Done: jobs +{s.jobs_created} / ~{s.jobs_updated}, candidates +{s.candidates_created} / "
                       f"~{s.candidates_updated}, applications +{s.applications_created} / ~{s.applications_updated}"
                       f"{' (incremental)' if s.incremental else ''}.")
            for w in s.warnings:
                st.warning(w)
            if s.candidates_created:
                st.info(f"{s.candidates_created} new candidate(s) are waiting in **Candidate reviews**.")
        except ATSError as exc:
            st.error(str(exc))

st.write("")
st.markdown("##### Sync history")
runs = last_runs(15)
if runs:
    st.dataframe(pd.DataFrame(runs)[["id", "started_at", "finished_at", "trigger", "status", "error"]]
                 .rename(columns={"id": "Run", "started_at": "Started (UTC)", "finished_at": "Finished",
                                  "trigger": "Trigger", "status": "Status", "error": "Error"}),
                 hide_index=True, width="stretch")
else:
    st.caption("No syncs yet.")
st.caption("Schedule `python scripts/ats_sync.py` (cron / Task Scheduler) for automatic syncs.")
