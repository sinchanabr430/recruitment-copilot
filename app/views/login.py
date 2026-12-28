import streamlit as st

import ui
from src.auth.service import AuthError, authenticate, register_user

PORTALS = {
    "Candidate": {"role": "candidate", "text": "Upload your resume, see job matches and find out which skills to build next."},
    "Recruiter / HR": {"role": "recruiter", "text": "Post jobs, review applicants and rank candidates by hiring score."},
    "Admin": {"role": "admin", "text": "Manage users, candidates and job postings across the platform."},
}

if ui.current_user():
    st.success("You are already signed in.")
    st.stop()


left, right = st.columns([1, 1.05], gap="large")

with left:
    with st.container(key="auth_left"):
        tick = lambda name: ui.icon(name, 20)  # noqa: E731
        st.markdown(ui.html_block(f"""
            <div class="auth-brand"><span class="logo logo-light">RC</span>Recruitment Copilot</div>
            <div class="auth-title">AI-driven smart hiring platform</div>
            <div class="auth-lead">Automate resume screening, candidate matching and skill-gap analysis in one place.</div>
            <ul class="auth-points">
              <li>{tick("file")} Resume parsing for PDF and DOCX</li>
              <li>{tick("users")} Structured candidate profiles</li>
              <li>{tick("chart")} Recruitment analytics dashboard</li>
              <li>{tick("shield")} Role-based access and admin oversight</li>
            </ul>"""), unsafe_allow_html=True)

with right:
    with st.container(key="auth_card"):
        st.markdown('<p class="auth-card-title">Welcome back</p><p class="auth-card-sub">Choose your portal to continue</p>',
                    unsafe_allow_html=True)
        options = list(PORTALS)
        start = st.session_state.get("portal_choice", options[0])
        portal = st.segmented_control("Portal", options, default=start if start in options else options[0],
                                      key="portal_widget", label_visibility="collapsed") or start
        st.session_state["portal_choice"] = portal
        cfg = PORTALS[portal]
        st.markdown(f'<p class="portal-desc">{cfg["text"]}</p>', unsafe_allow_html=True)

        # Admin accounts are provisioned by the organisation, so only the other portals offer sign-up.
        if cfg["role"] == "admin":
            tab_in, tab_up = st.container(), None
        else:
            tab_in, tab_up = st.tabs(["Sign in", "Create account"])

        with tab_in:
            with st.form(f"signin_{cfg['role']}", border=False):
                email = st.text_input("Email", key="si_email", placeholder="you@company.com")
                password = st.text_input("Password", type="password", key="si_password", placeholder="Your password")
                submitted = st.form_submit_button(f"Sign in as {portal.split(' /')[0]}", type="primary", width="stretch")
            if submitted:
                try:
                    user = authenticate(email, password, expected_role=cfg["role"])
                    st.session_state.pop("portal_choice", None)
                    ui.login(user)
                    st.rerun()
                except AuthError as exc:
                    st.error(str(exc))
            if cfg["role"] == "admin":
                st.caption("Administrator accounts are created by your organisation and cannot be self-registered.")

        if tab_up is not None:
            with tab_up:
                with st.form(f"signup_{cfg['role']}", border=False):
                    name = st.text_input("Full name", key="su_name")
                    email_new = st.text_input("Email", key="su_email")
                    pw1 = st.text_input("Password (min 8 characters)", type="password", key="su_pw1")
                    pw2 = st.text_input("Confirm password", type="password", key="su_pw2")
                    created = st.form_submit_button(f"Create {portal.split(' /')[0].lower()} account", type="primary",
                                                    width="stretch")
                if created:
                    if pw1 != pw2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            user = register_user(name, email_new, pw1, cfg["role"])
                            st.session_state.pop("portal_choice", None)
                            ui.login(user)
                            st.rerun()
                        except AuthError as exc:
                            st.error(str(exc))

        st.markdown(ui.html_block(f'<div class="secure-note">{ui.icon("lock", 14)} Passwords are salted and hashed (PBKDF2-SHA256).</div>'),
                    unsafe_allow_html=True)