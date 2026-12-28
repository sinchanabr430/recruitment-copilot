import pandas as pd
import streamlit as st

import ui
from src.ats.base import ATSError, STATUSES
from src.ats.registry import PROVIDERS, get_client
from src.ats.sync import status_for_score, push_interview_result, sync_candidates
from src.interview import store

user = ui.require_role("recruiter")
ui.brand()
ui.show_flash()
ui.page_header("ATS Integration", "Load candidates from your applicant tracking system and send interview decisions back.",
               "MILESTONE 3")

keys = list(PROVIDERS)
provider = st.selectbox("ATS system", keys, format_func=lambda k: PROVIDERS[k].label)
client = get_client(provider)

if client.configured():
    st.markdown(ui.chips(["Credentials found"], "chip-green"), unsafe_allow_html=True)
else:
    st.markdown(ui.chips(["Not configured"], "chip-amber"), unsafe_allow_html=True)
    st.info("Add these lines to a file named `.env` in the project folder, then restart the app:\n\n"
            + "\n".join(f"`{v}=your-value`" for v in client.env_vars) + "\n\nThe **Demo ATS** needs no setup.")

b1, b2, _ = st.columns([1.2, 1.4, 3])
if b1.button("Test connection"):
    ok, msg = client.test_connection()
    (st.success if ok else st.error)(msg)
if b2.button("Sync candidates", type="primary", disabled=not client.configured()):
    try:
        with st.spinner("Loading candidates from the ATS…"):
            n = sync_candidates(client)
        ui.flash(f"{n} candidate(s) loaded from {client.label}.")
        st.rerun()
    except ATSError as exc:
        st.error(str(exc))

rows = store.list_ats_candidates(provider)
if not rows:
    st.info("No candidates loaded yet. Click **Sync candidates**.")
    st.stop()

counts = pd.Series([r["status"] for r in rows]).value_counts()
cols = st.columns(4)
cols[0].metric("Candidates", len(rows))
cols[1].metric("In interview", int(sum(counts.get(s, 0) for s in ("Interview scheduled", "Interview in progress"))))
cols[2].metric("Selected", int(counts.get("Selected", 0)))
cols[3].metric("Rejected", int(counts.get("Rejected", 0)))

wanted = st.multiselect("Filter by status", sorted(counts.index), default=list(sorted(counts.index)))
shown = [r for r in rows if r["status"] in wanted]
table = pd.DataFrame([{"Name": r["candidate_name"], "Email": r["email"], "Role": r["job_role"], "Status": r["status"],
                       "Interview score": r["interview_score"], "Local profile": "Yes" if r["profile_id"] else "No",
                       "Updated": r["updated_at"]} for r in shown])
st.dataframe(table, hide_index=True, width="stretch")
st.bar_chart(counts.rename("Candidates"))
st.download_button("Export candidates (CSV)", table.to_csv(index=False), file_name="ats_candidates.csv", mime="text/csv")

# ---------------------------------------------------------------- push an interview decision
st.subheader("Send an interview result to the ATS")
pick = st.selectbox("Candidate", [r["id"] for r in rows],
                    format_func=lambda i: next(f"{r['candidate_name']} · {r['status']}" for r in rows if r["id"] == i))
row = next(r for r in rows if r["id"] == pick)
interviews = [i for i in store.list_interviews_for(user["id"]) if row["profile_id"] and i["candidate_id"] == row["profile_id"]]
if interviews:
    choice = st.selectbox("Interview", [i["session_id"] for i in interviews],
                          format_func=lambda s: next(f"{i['job_role']} · {i['overall']}/10 · {i['taken_at']}"
                                                     for i in interviews if i["session_id"] == s))
    score = float(next(i["overall"] for i in interviews if i["session_id"] == choice))
    st.write(f"Interview score: **{score}/10**")
else:
    st.caption("No saved interview is linked to this candidate (the e-mail must match an uploaded resume). "
               "Enter a score manually, or run an interview in Interview Assistant first.")
    score = st.slider("Interview score", 0.0, 10.0, 7.0, 0.5)
decision = status_for_score(score)
st.markdown(f"Decision for this score: {ui.chips([decision], 'chip-green' if decision == 'Selected' else 'chip-amber' if decision == 'On hold' else 'chip-red')}",
            unsafe_allow_html=True)
if st.button(f"Send “{decision}” to {client.label}", type="primary", disabled=not client.configured()):
    try:
        status, ok = push_interview_result(client, row["id"], score)
        ui.flash(f"{row['candidate_name']} is now “{status}” in {client.label}.")
        st.rerun()
    except ATSError as exc:
        st.error(str(exc))
