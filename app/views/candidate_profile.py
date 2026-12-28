import streamlit as st

import ui
from src.storage import db

user = ui.require_role("candidate")
ui.brand()
st.title("My profile")

saved = db.get_candidate_by_user(user["id"])
if not saved:
    st.markdown('<p class="lead">Your profile will appear here once a recruiter has added your resume.</p>',
                unsafe_allow_html=True)
    st.info(f"No resume is linked to your account yet. Resumes are added by recruiters, and they are matched to "
            f"your account by e-mail, so please make sure the resume carries **{user['email']}**.")
    st.stop()

_, profile = saved
st.markdown('<p class="lead">This profile was built from the resume your recruiter uploaded.</p>', unsafe_allow_html=True)
ui.render_profile(profile, key="saved", editable=False)
c1, c2, _ = st.columns([1.6, 1.6, 3])
c1.page_link("views/job_matches.py", label="See jobs that match you", icon=":material/work:")
c2.page_link("views/skill_gap.py", label="See my skill gaps", icon=":material/insights:")