import html

import streamlit as st

import ui
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
st.title("Dashboard")
st.caption("Overview of your hiring activity")

rows = db.list_profiles()
jobs = db.list_jobs(recruiter_id=user["id"])
counts = db.application_counts()
open_jobs = [j for j in jobs if j.status == "open"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Open jobs", len(open_jobs))
c2.metric("Candidates in pool", len(rows))
c3.metric("Applications received", sum(counts.get(j.id, 0) for j in jobs))
c4.metric("Unique skills in pool", len({s for _, _, p in rows for s in p.skills}))

st.write("")
with st.container(border=True):
    st.markdown("#### Your open jobs")
    if not open_jobs:
        st.info("No open jobs yet.")
        st.page_link("views/post_job.py", label="Post a job", icon=":material/add_circle:")
    else:
        body = "".join(
            f"<tr><td>{html.escape(j.title)}</td><td>{html.escape(j.company or '—')}</td>"
            f"<td>{ui.chips(j.required_skills[:4])}{ui.chips([f'+{len(j.required_skills) - 4}'], 'chip-muted') if len(j.required_skills) > 4 else ''}</td>"
            f"<td>{counts.get(j.id, 0)}</td></tr>" for j in open_jobs[:8])
        st.markdown('<table class="tbl"><thead><tr><th>Job</th><th>Company</th><th>Required skills</th>'
                    f'<th>Applicants</th></tr></thead><tbody>{body}</tbody></table>', unsafe_allow_html=True)

st.write("")
with st.container(border=True):
    st.markdown("#### Recent candidates")
    if not rows:
        st.info("No candidates yet. Candidates appear here after they upload a resume, or when you upload resumes.")
    else:
        body = ""
        for _, _, p in rows[:8]:
            shown = ui.chips(p.skills[:3]) + (ui.chips([f"+{len(p.skills) - 3}"], "chip-muted") if len(p.skills) > 3 else "")
            status = ui.chips(["Complete"], "chip-green") if p.completeness >= 0.99 else ui.chips(["Needs review"], "chip-amber")
            body += (f"<tr><td>{html.escape(p.name or '—')}</td><td>{html.escape(p.email or '—')}</td>"
                     f"<td>{html.escape(ui.years_label(p.total_experience_years))}</td><td>{shown}</td><td>{status}</td></tr>")
        st.markdown('<table class="tbl"><thead><tr><th>Candidate name</th><th>Email</th><th>Experience</th>'
                    f'<th>Key skills</th><th>Status</th></tr></thead><tbody>{body}</tbody></table>',
                    unsafe_allow_html=True)
