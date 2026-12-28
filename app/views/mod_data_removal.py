import streamlit as st

import ui
import workspace as ws
from src.moderation import service as mod
from src.storage import db

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Data removal", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Data removal", "Handle a candidate's request to have their personal data erased.", "MODERATOR WORKSPACE")

st.markdown('<div class="danger-note">Erasure cannot be undone. People imported from an ATS are remembered by their '
            'external ID only, so the next sync does not bring them back. Delete them in the ATS as well.</div>',
            unsafe_allow_html=True)
st.write("")
query = st.text_input("Find the candidate", placeholder="e-mail, name or ID")
matches = mod.find_candidates(query)
if query and not matches:
    st.info("No candidate matches that search.")
if matches:
    cid = st.selectbox("Select", [m.id for m in matches],
                       format_func=lambda i: next(f"{m.title} · {m.email or 'no e-mail'} (#{m.id})" for m in matches if m.id == i))
    mode = st.radio("What should happen?", ["Delete everything", "Anonymise (keep anonymous skills for statistics)"])
    reason = st.text_input("Reason / request reference (kept in the audit log)")
    sure = st.checkbox("I have verified the identity of the person making this request.")
    if st.button("Erase data", type="primary", disabled=not sure):
        try:
            msg = mod.erase_candidate(admin, cid, "delete" if mode.startswith("Delete") else "anonymise", reason)
            ui.flash(msg)
            st.rerun()
        except mod.ModerationError as exc:
            st.error(str(exc))

st.write("")
st.markdown("##### Removal log")
log = [e for e in db.list_admin_log(200) if e["action"].startswith("Erased")]
if log:
    st.dataframe([{"When": e["created_at"], "By": e["admin_name"], "Action": e["action"], "Reference": e["target"]}
                  for e in log], hide_index=True, width="stretch")
else:
    st.caption("No removals recorded yet.")
