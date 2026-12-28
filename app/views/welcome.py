from datetime import date

import streamlit as st

import ui
from src.storage import db

user = ui.current_user()

# Small extra styling for the portal panel (kept in this file so only welcome.py needs replacing)
st.markdown("""
<style>
.st-key-hero_portals {background:#fff; border-radius:22px; padding:1.5rem 1.5rem 1.2rem;
                      box-shadow:0 30px 60px -20px rgba(15,23,42,.45);}
.st-key-hero_portals [data-testid="stBaseButton-secondary"] {background:#f8fafc !important; border:1px solid #e2e8f0 !important;
                      justify-content:flex-start; padding:.7rem 1rem;}
.st-key-hero_portals [data-testid="stBaseButton-secondary"] p {color:#0f172a !important; font-weight:600 !important;}
.st-key-hero_portals [data-testid="stBaseButton-secondary"]:hover {border-color:#2563eb !important; background:#eff6ff !important;}
.portal-title {font-size:1.15rem; font-weight:800; color:#0f172a; margin:0;}
.portal-sub {color:#64748b; font-size:.9rem; margin:.1rem 0 .8rem;}
</style>
""", unsafe_allow_html=True)


def go_login(portal):
    st.session_state["portal_choice"] = portal
    st.switch_page("views/login.py")


# ===================================================================== signed-out landing page
if user is None:
    nav_l, nav_r = st.columns([6, 1.1], vertical_alignment="center")
    nav_l.markdown(ui.html_block('<div class="nav-brand"><span class="logo">RC</span><div>Recruitment Copilot</div></div>'),
                   unsafe_allow_html=True)
    if nav_r.button("Sign in", key="nav_signin", width="stretch"):
        go_login("Candidate")
    st.write("")

    with st.container(key="hero"):
        left, right = st.columns([1.2, 1], gap="large", vertical_alignment="center")
        with left:
            check = ui.icon("check", 16)
            st.markdown(ui.html_block(f"""
                <span class="hero-tag">AI-DRIVEN SMART HIRING PLATFORM</span>
                <div class="hero-title">Hire with confidence.<br><em>Close every skill gap.</em></div>
                <div class="hero-lead">Upload a resume, match it against open jobs and see exactly which skills
                are missing, with a transparent hiring score and a learning path.</div>
                <ul class="hero-points">
                  <li>{check} Resume parsing for PDF and DOCX</li>
                  <li>{check} Explainable 0&ndash;100 match score</li>
                  <li>{check} Personalised skill-gap learning paths</li>
                </ul>"""), unsafe_allow_html=True)
        with right:
            with st.container(key="hero_portals"):
                st.markdown('<p class="portal-title">Choose your portal</p>'
                            '<p class="portal-sub">Sign in or create an account to continue</p>', unsafe_allow_html=True)
                if st.button("Candidate  ·  view profile, see matches", key="p_cand", icon=":material/person:", width="stretch"):
                    go_login("Candidate")
                if st.button("Recruiter / HR  ·  upload resumes, rank candidates", key="p_rec", icon=":material/work:", width="stretch"):
                    go_login("Recruiter / HR")
                if st.button("Admin  ·  manage users and data", key="p_admin", icon=":material/admin_panel_settings:", width="stretch"):
                    go_login("Admin")

    st.markdown(ui.html_block("""
        <div class="stat-strip">
          <div class="stat"><b>PDF &amp; DOCX</b><span>Resume parsing into structured profiles</span></div>
          <div class="stat"><b>Explainable scoring</b><span>Every point of the score can be traced</span></div>
          <div class="stat"><b>Skill-gap reports</b><span>Learning paths with effort estimates</span></div>
          <div class="stat"><b>Role-based access</b><span>Candidate, recruiter and admin portals</span></div>
        </div>"""), unsafe_allow_html=True)

    st.markdown(ui.html_block(f"""
        <div class="site-foot"><div><b>Recruitment Copilot</b> &middot; AI-driven smart hiring</div>
        <div>&copy; {date.today().year} Recruitment Copilot. All rights reserved.</div></div>"""), unsafe_allow_html=True)
    st.stop()


# ===================================================================== signed-in home
ui.brand()
ui.show_flash()
st.markdown(f'<p class="eyebrow">{ui.role_label(user["role"]).upper()} WORKSPACE</p>', unsafe_allow_html=True)
st.title(f"Welcome back, {user['name'].split()[0]}")

if user["role"] == "admin":
    stats = db.platform_stats()
    st.markdown('<p class="lead">Oversee the platform: review users, candidates and job postings, and remove anything '
                'that is no longer needed.</p>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Users", stats["users"])
    c2.metric("Candidate profiles", stats["profiles"])
    c3.metric("Open jobs", f"{stats['open_jobs']} / {stats['jobs']}")
    c4.metric("Applications", stats["applications"])
    st.write("")
    b1, b2, b3, b4, _ = st.columns([1.3, 1.1, 1.2, 1.1, 1.6])
    if b1.button("Admin overview  →", type="primary"):
        st.switch_page("views/admin_overview.py")
    if b2.button("Users"):
        st.switch_page("views/admin_users.py")
    if b3.button("Candidates"):
        st.switch_page("views/admin_candidates.py")
    if b4.button("Jobs"):
        st.switch_page("views/admin_jobs.py")
elif user["role"] == "candidate":
    mine = db.get_candidate_by_user(user["id"])
    if not mine:
        st.markdown('<p class="lead">Your resume has not been added yet. A recruiter uploads it and we connect it to '
                    'your account by e-mail.</p>', unsafe_allow_html=True)
        if st.button("View my profile  →", type="primary"):
            st.switch_page("views/candidate_profile.py")
    else:
        st.markdown('<p class="lead">Your profile is ready. See which jobs fit you best.</p>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1.3, 1.5, 4])
        if b1.button("View job matches  →", type="primary"):
            st.switch_page("views/job_matches.py")
        if b2.button("See my skill gaps"):
            st.switch_page("views/skill_gap.py")
else:
    st.markdown('<p class="lead">Post a job, then rank candidates by how well they fit.</p>', unsafe_allow_html=True)
    b1, b2, b3, _ = st.columns([1.2, 1.5, 1.4, 3])
    if b1.button("Post a job  →", type="primary"):
        st.switch_page("views/post_job.py")
    if b2.button("Rank candidates"):
        st.switch_page("views/rank_candidates.py")
    if b3.button("Dashboard"):
        st.switch_page("views/dashboard.py")