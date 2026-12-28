"""Candidate reviews - the moderator's list of profiles waiting for (or past) review."""
import streamlit as st

import ui
import workspace as ws
from src.moderation import service as mod
from src.storage import db

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Candidate reviews", *st.session_state.get("_ats_top", ("off", "ATS not connected")))

PAGE = 10
STATUS_OPTIONS = ["All statuses"] + list(mod.STATUS_LABELS.values())


# ------------------------------------------------------------------ review dialog
@st.dialog("Review candidate", width="large")
def review_dialog(cid: int):
    profile = db.get_profile(cid)
    row = next((r for r in mod.list_reviews() if r.id == cid), None)
    if profile is None or row is None:
        st.error("This candidate no longer exists.")
        return
    st.markdown(ws.pill(row.status, row.status_label) + f"  &nbsp; source: **{row.source}**", unsafe_allow_html=True)
    if row.note:
        st.caption(f"Last note ({row.reviewed_by}, {row.reviewed_at}): {row.note}")

    with st.container(border=True):
        st.markdown("##### Contact details")
        if not (profile.name and profile.email):
            st.warning("The parser could not read the name and/or e-mail. Fill them in before approving.")
        a, b, c = st.columns(3)
        name = a.text_input("Name", profile.name or "", key=f"rv_name_{cid}")
        email = b.text_input("E-mail", profile.email or "", key=f"rv_mail_{cid}")
        phone = c.text_input("Phone", profile.phone or "", key=f"rv_tel_{cid}")
        if st.button("Save contact details", key=f"rv_save_{cid}"):
            try:
                mod.update_contact(admin, cid, name, email, phone)
                ui.flash("Contact details saved.")
                st.rerun()
            except mod.ModerationError as exc:
                st.error(str(exc))

    with st.expander("Full parsed profile", expanded=False):
        ui.render_profile(profile, key=f"rv_prof_{cid}", editable=False)

    note = st.text_area("Note (required to reject or request changes)", key=f"rv_note_{cid}", height=80)
    b1, b2, b3, b4 = st.columns(4)
    can_approve = bool((profile.name or "").strip())
    if b1.button("Approve", type="primary", width="stretch", disabled=not can_approve,
                 help=None if can_approve else "Add a name first"):
        mod.approve_candidates(admin, [cid], note)
        ui.flash("Candidate approved - now visible to recruiters.")
        st.rerun()
    if b2.button("Request changes", width="stretch"):
        try:
            mod.request_changes(admin, [cid], note)
            ui.flash("Changes requested.", "warning")
            st.rerun()
        except mod.ModerationError as exc:
            st.error(str(exc))
    if b3.button("Reject", width="stretch"):
        try:
            mod.reject_candidates(admin, [cid], note)
            ui.flash("Candidate rejected.", "warning")
            st.rerun()
        except mod.ModerationError as exc:
            st.error(str(exc))
    if b4.button("Close", width="stretch"):
        st.rerun()


# ------------------------------------------------------------------ filters
counts = mod.review_counts()
ui.page_header("Candidate reviews", "Check every new profile before recruiters can see it.")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Pending review", counts["pending"])
m2.metric("Approved", counts["approved"])
m3.metric("Changes requested", counts["changes_requested"])
m4.metric("Rejected", counts["rejected"])

f1, f2 = st.columns([3, 1])
query = f1.text_input("Search", placeholder="Search by name, email, ID or file", label_visibility="collapsed")
filter_key = "candidate_review_status_filter_v3"
if filter_key not in st.session_state:
    st.session_state[filter_key] = "All statuses"

status_label = f2.selectbox(
    "Status", STATUS_OPTIONS,
    key=filter_key,
    label_visibility="collapsed"
)
status = mod.LABEL_TO_STATUS.get(status_label)

rows = mod.list_reviews(status=status, query=query)

# ------------------------------------------------------------------ candidate list
if not rows:
    st.info("No candidates found for the selected status.")
    st.stop()

st.markdown("**Candidate Name**")

header1, header2, header3 = st.columns([5, 2, 1])
header1.markdown("**Candidate**")
header2.markdown("**Status**")
header3.markdown("**Action**")

limit = st.session_state.get("rv_limit", PAGE)
shown = rows[:limit]

for r in shown:
    name_col, status_col, action_col = st.columns([5, 2, 1], vertical_alignment="center")

    with name_col:
        st.write(r.name or "Name unavailable")

    with status_col:
        st.markdown(ws.pill(r.status, r.status_label), unsafe_allow_html=True)

    with action_col:
        if st.button("Review", key=f"rv_{r.id}", width="stretch"):
            review_dialog(r.id)

st.caption(f"Showing {len(shown)} of {len(rows)} candidates")

if len(rows) > limit and st.button("Show more"):
    st.session_state["rv_limit"] = limit + PAGE
    st.rerun()
