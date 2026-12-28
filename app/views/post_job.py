import streamlit as st

import ui
from src.jobs.analyzer import analyze_job_description
from src.jobs.service import build_job
from src.models.job import EDUCATION_LABELS
from src.parsing.skills import get_skill_extractor
from src.storage import db

user = ui.require_role("recruiter")
EDU_OPTIONS = list(EDUCATION_LABELS.values())
ALL_SKILLS = sorted(get_skill_extractor().category_of, key=str.lower)

for key, default in (("pj_title", ""), ("pj_company", ""), ("pj_location", ""), ("pj_desc", ""),
                     ("pj_req", []), ("pj_pref", []), ("pj_other", ""), ("pj_exp", 0.0),
                     ("pj_edu", EDU_OPTIONS[0])):
    st.session_state.setdefault(key, default)


def _analyze():
    req = analyze_job_description(st.session_state["pj_desc"])
    st.session_state["pj_req"] = req.required_skills
    st.session_state["pj_pref"] = req.preferred_skills
    st.session_state["pj_exp"] = float(req.min_experience_years)
    st.session_state["pj_edu"] = EDUCATION_LABELS[req.education_level]
    st.session_state["pj_msg"] = ("info", "Skills and requirements extracted. Review and adjust them below.")


def _publish():
    extra = [s.strip() for s in st.session_state["pj_other"].split(",") if s.strip()]
    try:
        job = build_job(st.session_state["pj_title"], st.session_state["pj_company"],
                        st.session_state["pj_location"], st.session_state["pj_desc"],
                        list(st.session_state["pj_req"]) + extra, st.session_state["pj_pref"],
                        st.session_state["pj_exp"], st.session_state["pj_edu"], user["id"])
    except ValueError as exc:
        st.session_state["pj_msg"] = ("error", str(exc))
        return
    db.create_job(job)
    for key, default in (("pj_title", ""), ("pj_company", ""), ("pj_location", ""), ("pj_desc", ""),
                         ("pj_req", []), ("pj_pref", []), ("pj_other", ""), ("pj_exp", 0.0),
                         ("pj_edu", EDU_OPTIONS[0])):
        st.session_state[key] = default
    st.session_state["pj_msg"] = ("success", f"“{job.title}” is published. Candidates can now see it.")


ui.brand()
st.title("Post a job")
st.caption("Describe the role, then choose the skills a candidate needs.")

msg = st.session_state.pop("pj_msg", None)
if msg:
    getattr(st, msg[0])(msg[1])

with st.container(border=True):
    st.markdown("#### Role details")
    a, b, c = st.columns(3)
    a.text_input("Job title", key="pj_title", placeholder="e.g. Machine Learning Engineer")
    b.text_input("Company", key="pj_company")
    c.text_input("Location", key="pj_location")
    st.text_area("Job description (optional – paste it and click Analyze to fill the skills automatically)",
                 key="pj_desc", height=180)
    st.button("Analyze description", on_click=_analyze, disabled=not st.session_state["pj_desc"].strip())

with st.container(border=True):
    st.markdown("#### Requirements")
    st.multiselect("Required skills", ALL_SKILLS, key="pj_req")
    st.multiselect("Preferred skills (nice to have)", ALL_SKILLS, key="pj_pref")
    st.text_input("Other required skills not in the list (comma-separated)", key="pj_other")
    x, y = st.columns(2)
    x.number_input("Minimum experience (years)", min_value=0.0, max_value=40.0, step=0.5, key="pj_exp")
    y.selectbox("Minimum education", EDU_OPTIONS, key="pj_edu")

st.button("Publish job", type="primary", on_click=_publish)
