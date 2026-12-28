from datetime import date, datetime, time, timedelta

import streamlit as st

import ui
import workspace as ws
from src.moderation import pipeline
from src.moderation.service import ModerationError

admin = ui.require_role("admin")
ui.show_flash()
ws.topbar("Interview studio", *st.session_state.get("_ats_top", ("off", "ATS not connected")))
ui.page_header("Interview studio", "Schedule interviews and track their outcome.", "MODERATOR WORKSPACE")

apps = [a for a in pipeline.list_applications() if a["stage"] not in ("rejected", "hired")]
with st.container(border=True):
    st.markdown("##### Schedule an interview")
    if not apps:
        st.info("There are no open applications to schedule yet.")
    else:
        with st.form("sched", border=False):
            aid = st.selectbox("Application", [a["id"] for a in apps],
                               format_func=lambda i: next(f"{a['candidate']} — {a['job']}" for a in apps if a["id"] == i))
            c1, c2, c3 = st.columns(3)
            day = c1.date_input("Date", date.today() + timedelta(days=1), min_value=date.today())
            at = c2.time_input("Time", time(11, 0), step=900)
            mode = c3.selectbox("Mode", pipeline.INTERVIEW_MODES)
            who = st.text_input("Interviewer")
            notes = st.text_area("Notes (optional)", height=70)
            if st.form_submit_button("Schedule", type="primary"):
                try:
                    pipeline.schedule_interview(admin, aid, datetime.combine(day, at), mode, who, notes)
                    ui.flash("Interview scheduled and application moved to the Interview stage.")
                    st.rerun()
                except ModerationError as exc:
                    st.error(str(exc))

st.write("")
interviews = pipeline.list_interviews()
st.markdown("##### All interviews")
if not interviews:
    st.caption("No interviews yet.")
    st.stop()
for iv in interviews:
    left, right = st.columns([6, 2], vertical_alignment="center")
    left.markdown(ws.row_html(ws.avatar(iv["scheduled_at"][8:10] or "•"), f"{iv['candidate']} — {iv['job']}",
                              f"{iv['scheduled_at']} · {iv['mode']} · {iv['interviewer']}",
                              ws.pill(iv["status"], iv["status"].replace("_", " ").title())), unsafe_allow_html=True)
    if iv["status"] == "scheduled":
        new = right.selectbox("Outcome", ["Update…", "completed", "cancelled", "no_show"], key=f"iv_{iv['id']}",
                              label_visibility="collapsed")
        if new != "Update…":
            pipeline.set_interview_status(admin, iv["id"], new)
            st.rerun()
