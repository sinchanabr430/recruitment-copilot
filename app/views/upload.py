import streamlit as st

import ui
from src.pipeline import ResumeParsingError, parse_resume
from src.storage import db

ui.require_role("recruiter")
st.session_state.setdefault("profiles", {})
ui.brand()
st.markdown('<p class="eyebrow">CANDIDATE WORKSPACE</p>', unsafe_allow_html=True)
st.title("Upload resumes")
st.markdown('<p class="lead">Add candidates to your talent pool by uploading their resumes. We’ll organize the details into profiles you can review.</p>',
            unsafe_allow_html=True)

with st.container(border=True):
    st.markdown("#### Upload resumes")
    st.caption("PDF or DOCX · up to 10 MB each")
    files = st.file_uploader("Resume files", type=["pdf", "docx"], accept_multiple_files=True,
                             label_visibility="collapsed")
    label = "Analyze resume" if len(files or []) <= 1 else f"Analyze {len(files)} resumes"
    if files and st.button(label, type="primary"):
        for f in files:
            with st.spinner(f"Reading {f.name}…"):
                try:
                    st.session_state.profiles[f.name] = parse_resume(f, filename=f.name)
                except ResumeParsingError as exc:
                    st.error(f"{f.name}: {exc}")

profiles = st.session_state.profiles
if profiles:
    st.write("")
    top_l, top_r = st.columns([4, 1])
    top_l.subheader("Review results")
    if top_r.button("Clear results"):
        st.session_state.profiles = {}
        st.rerun()

    for fname, profile in list(profiles.items()):
        with st.expander(f"{profile.name or 'Unknown candidate'} · {fname}", expanded=len(profiles) == 1):
            ui.render_profile(profile, key=fname, editable=True)
            c1, c2, _ = st.columns([1.3, 1.3, 4])
            if c1.button("Save to candidates", type="primary", key=f"save_{fname}"):
                profile.compute_completeness()
                db.save_profile(profile)
                st.toast(f"Saved {profile.name or fname}")
            c2.download_button("Download JSON", profile.to_json(), file_name=f"{fname.rsplit('.', 1)[0]}.json",
                               mime="application/json", key=f"dl_{fname}")
    st.page_link("views/candidates.py", label="Go to candidates", icon=":material/group:")
