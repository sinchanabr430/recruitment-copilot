
"""Recruitment Copilot – entry point. Run from the project root: streamlit run app/main.py"""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

import ui  # noqa: E402
from src.storage import db  # noqa: E402

st.set_page_config(
    page_title="Recruitment Copilot",
    page_icon="ðŸ§©",
    layout="wide"
)

ui.inject_css()
db.init_db()

LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="230" height="44" viewBox="0 0 230 44">'
    '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#1e3a8a"/><stop offset="0.55" stop-color="#2563eb"/>'
    '<stop offset="1" stop-color="#7c3aed"/></linearGradient></defs>'
    '<rect x="2" y="4" width="36" height="36" rx="9" fill="url(#g)"/>'
    '<text x="20" y="28" font-family="Arial, sans-serif" font-size="15" font-weight="700" '
    'fill="#ffffff" text-anchor="middle">RC</text>'
    '<text x="48" y="28" font-family="Arial, sans-serif" font-size="17" font-weight="700" '
    'fill="#0f172a">Recruitment Copilot</text></svg>'
)

try:
    st.logo(LOGO_SVG)
except Exception:
    pass

user = ui.current_user()

if user and user["role"] == "candidate":
    db.link_profile_to_user(user["id"], user["email"])

if user is None:

    pages = [
        st.Page(
            "views/login.py",
            title="Sign in",
            icon=":material/login:",
            default=True
        )
    ]

elif user["role"] == "admin":

    pages = {
        "Main": [
            st.Page("views/admin_overview.py", title="Dashboard", icon=":material/dashboard:", default=True),
            st.Page("views/mod_approvals.py", title="Approval Queue", icon=":material/verified:"),
            st.Page("views/admin_jobs.py", title="Manage Jobs", icon=":material/work:"),
            st.Page("views/mod_reviews.py", title="Candidate Reviews", icon=":material/rate_review:"),
            st.Page("views/admin_candidates.py", title="Candidates & Matching", icon=":material/group:"),
            st.Page("views/mod_applications.py", title="Applications", icon=":material/assignment:"),
            st.Page("views/mod_interviews.py", title="Interview Studio", icon=":material/event:"),
            st.Page("views/mod_screening.py", title="Screening Tools", icon=":material/manage_search:"),
            st.Page("views/mod_reports.py", title="Hiring Reports", icon=":material/analytics:"),
            st.Page("views/mod_data_removal.py", title="Data Removal", icon=":material/delete:"),
        ],
    }
elif user["role"] == "candidate":

    pages = {
        "Main": [
            st.Page(
                "views/candidate_profile.py",
                title="My profile",
                icon=":material/badge:"
            ),
        ],

        "Matching": [
            st.Page(
                "views/job_matches.py",
                title="Job matches",
                icon=":material/work:"
            ),
            st.Page(
                "views/skill_gap.py",
                title="Skill gap report",
                icon=":material/insights:"
            ),
        ],

        "Interview": [
            st.Page(
                "views/my_interview.py",
                title="My Interview",
                icon=":material/record_voice_over:"
            ), st.Page("views/interview_result.py", title="Interview result", icon=":material/mark_email_read:"),
        ],
    }

else:

    pages = {
        "Main": [
            st.Page(
                "views/dashboard.py",
                title="Dashboard",
                icon=":material/dashboard:"
            ),
            st.Page(
                "views/upload.py",
                title="Resume Upload",
                icon=":material/upload_file:"
            ),
            st.Page(
                "views/candidates.py",
                title="Candidates",
                icon=":material/group:"
            ),
        ],

        "Jobs": [
            st.Page(
                "views/post_job.py",
                title="Post a job",
                icon=":material/add_circle:"
            ),
            st.Page(
                "views/my_jobs.py",
                title="My jobs",
                icon=":material/work:"
            ),
        ],

        "Matching & Analysis": [
            st.Page(
                "views/rank_candidates.py",
                title="Rank candidates",
                icon=":material/leaderboard:"
            ),
            st.Page(
                "views/semantic_ranking.py",
                title="Semantic ranking",
                icon=":material/hub:"
            ),
            st.Page(
                "views/gap_reports.py",
                title="Gap reports",
                icon=":material/fact_check:"
            ),
            st.Page(
                "views/model_evaluation.py",
                title="Model evaluation",
                icon=":material/analytics:"
            ),
        ],

        "Interview & ATS": [
            st.Page(
                "views/interview_assistant.py",
                title="Interview Assistant",
                icon=":material/record_voice_over:"
            ),
            st.Page(
                "views/ats_integration.py",
                title="ATS Integration",
                icon=":material/sync_alt:"
            ),
            st.Page(
                "views/settings.py",
                title="Settings",
                icon=":material/settings:"
            ),
        ],
    }

# Navigation
nav = st.navigation(
    pages,
    position="sidebar" if user else "hidden"
)

if user:
    with st.sidebar:
        st.markdown(
            ui.html_block(
                f'<div class="side-user"><b>{html.escape(user["name"])}</b>'
                f'<small>{html.escape(user["email"])}</small>'
                f'<span class="role-badge {"admin" if user["role"] == "admin" else ""}">'
                f'{ui.role_label(user["role"])}</span></div>'
            ),
            unsafe_allow_html=True
        )

        if st.button("Log out", width="stretch"):
            ui.logout()
            st.rerun()

import result_notice
nav.run()






