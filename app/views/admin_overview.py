
from collections import Counter

import pandas as pd
import streamlit as st

import ui
from src.storage import db
from src.interview import store


# ---------------------------------------------------------
# ACCESS AND PAGE SETUP
# ---------------------------------------------------------

user = ui.require_role("admin")
ui.brand()
ui.show_flash()

st.markdown("""
<style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }

    .moderator-hero {
        background: linear-gradient(115deg, #102b55 0%, #1d4f91 60%, #3277bd 100%);
        padding: 30px 32px;
        border-radius: 16px;
        color: white;
        margin-bottom: 24px;
    }

    .moderator-hero h1 {
        color: white;
        font-size: 29px;
        margin: 0 0 8px 0;
        font-weight: 700;
    }

    .moderator-hero p {
        color: #e3edfa;
        margin: 0;
        font-size: 14px;
    }

    .section-heading {
        font-size: 19px;
        font-weight: 700;
        color: #183657;
        margin: 22px 0 12px 0;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #e3eaf2;
        border-radius: 13px;
        padding: 17px 18px;
        box-shadow: 0 2px 8px rgba(20, 50, 85, 0.04);
    }

    div[data-testid="stMetricLabel"] {
        color: #64748b;
        font-size: 13px;
    }

    div[data-testid="stMetricValue"] {
        color: #15365c;
        font-weight: 700;
    }

    .attention-card {
        background: #f7faff;
        border: 1px solid #e0eaf7;
        border-radius: 12px;
        padding: 17px;
        min-height: 95px;
    }

    .attention-number {
        font-size: 25px;
        font-weight: 700;
        color: #1d4f91;
    }

    .attention-label {
        font-size: 12px;
        color: #64748b;
        margin-top: 4px;
    }

    .small-note {
        color: #64748b;
        font-size: 12px;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# LOAD LIVE PLATFORM DATA
# ---------------------------------------------------------

stats = db.platform_stats()
users = db.list_users()
profiles = db.list_profiles()
jobs = db.list_jobs()
counts = db.application_counts()

# Only recruiter-managed interview records are displayed.
# Candidate independent practice sessions remain private.
interviews = store.list_interviews()

interview_df = pd.DataFrame(interviews)

if not interview_df.empty:
    if "overall" in interview_df.columns:
        interview_df["overall"] = pd.to_numeric(
            interview_df["overall"], errors="coerce"
        )
        average_score = interview_df["overall"].mean()
    else:
        average_score = 0
else:
    average_score = 0


# ---------------------------------------------------------
# CALCULATE PLATFORM INSIGHTS
# ---------------------------------------------------------

needs_review = sum(
    1 for _, _, profile in profiles
    if profile.completeness < 0.99
)

no_applicants = sum(
    1 for job in jobs
    if job.status == "open" and not counts.get(job.id, 0)
)

candidates_no_resume = sum(
    1 for account in users
    if account["role"] == "candidate"
    and db.get_candidate_by_user(account["id"]) is None
)

total_applications = stats["applications"]
total_candidates = stats["candidates_accounts"]
total_jobs = stats["jobs"]
open_jobs = stats["open_jobs"]


# ---------------------------------------------------------
# HERO HEADER
# ---------------------------------------------------------

st.markdown("""
<div class="moderator-hero">
    <h1>HR Moderator Dashboard</h1>
    <p>
        Welcome to your recruitment command centre.
        Monitor candidates, job postings, applications
        and interview activity from one place.
    </p>
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# MAIN KPI CARDS
# ---------------------------------------------------------


# ---------------------------------------------------------
# CLICKABLE MAIN KPI CARDS
# ---------------------------------------------------------

st.markdown(
    '<div class="section-heading">Recruitment Overview</div>',
    unsafe_allow_html=True
)

col1, col2, col3, col4 = st.columns(4)

with col1:
    if st.button(
        f"👥  Total Candidates\n\n{total_candidates:,}\n\nView Candidates →",
        key="card_candidates",
        width="stretch"
    ):
        st.switch_page("views/admin_candidates.py")

with col2:
    if st.button(
        f"💼  Active Job Postings\n\n{open_jobs:,}\n\nManage Jobs →",
        key="card_jobs",
        width="stretch"
    ):
        st.switch_page("views/admin_jobs.py")

with col3:
    if st.button(
        f"📋  Total Applications\n\n{total_applications:,}\n\nView Applications →",
        key="card_applications",
        width="stretch"
    ):
        st.session_state["admin_open_applications"] = True
        st.switch_page("views/admin_jobs.py")

with col4:
    if st.button(
        f"🏢  Recruiters\n\n{stats['recruiters']:,}\n\nManage Users →",
        key="card_recruiters",
        width="stretch"
    ):
        st.switch_page("views/admin_users.py")



# ---------------------------------------------------------
# SECONDARY KPI CARDS
# ---------------------------------------------------------

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Candidate Profiles", stats["profiles"])

with col2:
    st.metric("Total Job Postings", total_jobs)

with col3:
    st.metric("Recruiter Interviews", len(interviews))

with col4:
    st.metric("Average Interview Score",
              f"{average_score:.1f}/10" if pd.notna(average_score) else "N/A")


# ---------------------------------------------------------
# PLATFORM ATTENTION
# ---------------------------------------------------------

st.markdown(
    '<div class="section-heading">Platform Attention</div>',
    unsafe_allow_html=True
)

attention1, attention2, attention3, attention4 = st.columns(4)

attention_items = [
    (attention1, needs_review, "Incomplete candidate profiles"),
    (attention2, no_applicants, "Open jobs without applicants"),
    (attention3, candidates_no_resume, "Accounts without linked resumes"),
    (attention4, stats["disabled"], "Disabled accounts"),
]

for column, number, label in attention_items:
    with column:
        st.markdown(f"""
        <div class="attention-card">
            <div class="attention-number">{number:,}</div>
            <div class="attention-label">{label}</div>
        </div>
        """, unsafe_allow_html=True)


# ---------------------------------------------------------
# RECRUITMENT ANALYTICS
# ---------------------------------------------------------

st.markdown(
    '<div class="section-heading">Recruitment Analytics</div>',
    unsafe_allow_html=True
)

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.markdown("#### Applications by job")

        application_rows = [
            (job.title, counts.get(job.id, 0))
            for job in jobs
            if counts.get(job.id, 0) > 0
        ]

        if application_rows:
            application_df = pd.DataFrame(
                application_rows,
                columns=["Job", "Applications"]
            ).set_index("Job")

            st.bar_chart(
                application_df,
                horizontal=True
            )
        else:
            st.info("Application statistics will appear here when candidates apply.")

with right:
    with st.container(border=True):
        st.markdown("#### Candidate skills")

        skill_counts = Counter(
            str(skill).strip()
            for _, _, profile in profiles
            for skill in (profile.skills or [])
            if str(skill).strip()
        )

        if skill_counts:
            skills_df = pd.DataFrame(
                skill_counts.most_common(8),
                columns=["Skill", "Candidates"]
            ).set_index("Skill")

            st.bar_chart(
                skills_df,
                horizontal=True
            )
        else:
            st.info("Candidate skill analytics will appear here.")


# ---------------------------------------------------------
# USER AND INTERVIEW ANALYTICS
# ---------------------------------------------------------

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.markdown("#### User registration activity")

        if users:
            registration_df = pd.DataFrame(users)

            if "created_at" in registration_df.columns and "role" in registration_df.columns:
                registration_df["Day"] = (
                    registration_df["created_at"]
                    .fillna("")
                    .astype(str)
                    .str[:10]
                )

                registration_df = registration_df[
                    registration_df["Day"] != ""
                ]

                if not registration_df.empty:
                    by_day = (
                        registration_df.groupby(["Day", "role"])
                        .size()
                        .unstack(fill_value=0)
                        .sort_index()
                    )

                    st.bar_chart(by_day)
                else:
                    st.info("Registration dates are not available.")
            else:
                st.info("Registration information is incomplete.")
        else:
            st.info("No registered users yet.")

with right:
    with st.container(border=True):
        st.markdown("#### Interview performance by role")

        if not interview_df.empty and {
            "job_role", "overall"
        }.issubset(interview_df.columns):

            role_scores = (
                interview_df.groupby("job_role")["overall"]
                .mean()
                .dropna()
            )

            if not role_scores.empty:
                st.bar_chart(role_scores)
            else:
                st.info("Interview scores are not available.")
        else:
            st.info("Recruiter-managed interview records will appear here.")


# ---------------------------------------------------------
# RECENT RECRUITER-MANAGED INTERVIEWS
# ---------------------------------------------------------

st.markdown(
    '<div class="section-heading">Recent Interview Activity</div>',
    unsafe_allow_html=True
)

if not interview_df.empty:
    recent_interviews = interview_df.copy()

    rename_columns = {
        "candidate_name": "Candidate",
        "job_role": "Job Role",
        "answered": "Questions Answered",
        "overall": "Score / 10",
        "taken_at": "Interview Date"
    }

    recent_interviews = recent_interviews.rename(
        columns=rename_columns
    )

    display_columns = [
        column for column in [
            "Candidate",
            "Job Role",
            "Questions Answered",
            "Score / 10",
            "Interview Date"
        ]
        if column in recent_interviews.columns
    ]

    if display_columns:
        st.dataframe(
            recent_interviews[display_columns].head(8),
            hide_index=True,
            width="stretch"
        )
    else:
        st.info("Interview records are available, but their display fields are incomplete.")
else:
    st.info("No recruiter-managed interviews yet.")


# ---------------------------------------------------------
# ADMIN ACTIVITY AND LATEST USERS
# ---------------------------------------------------------

st.markdown(
    '<div class="section-heading">Platform Activity</div>',
    unsafe_allow_html=True
)

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.markdown("#### Recent administrative actions")

        activity_log = db.list_admin_log(8)

        if activity_log:
            log_df = pd.DataFrame(activity_log)

            log_df = log_df.rename(columns={
                "admin_name": "Admin",
                "action": "Action",
                "target": "Target",
                "created_at": "Date"
            })

            st.dataframe(
                log_df,
                hide_index=True,
                width="stretch"
            )
        else:
            st.info("Administrative activity will appear here.")

with right:
    with st.container(border=True):
        st.markdown("#### Latest registrations")

        if users:
            latest_users = pd.DataFrame(users[:8])

            display_columns = [
                column for column in [
                    "name", "email", "role", "created_at"
                ]
                if column in latest_users.columns
            ]

            latest_users = latest_users[display_columns].copy()

            if "role" in latest_users.columns:
                latest_users["role"] = latest_users["role"].map(
                    ui.role_label
                )

            latest_users = latest_users.rename(columns={
                "name": "Name",
                "email": "Email",
                "role": "Role",
                "created_at": "Joined"
            })

            st.dataframe(
                latest_users,
                hide_index=True,
                width="stretch"
            )
        else:
            st.info("No registrations available.")


# ---------------------------------------------------------
# FOOTER
# ---------------------------------------------------------

st.markdown("""
<p class="small-note" style="text-align:center; margin-top:28px;">
    Recruitment Copilot | HR Administration & Monitoring
</p>
""", unsafe_allow_html=True)
