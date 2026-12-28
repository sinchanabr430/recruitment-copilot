import pandas as pd
import streamlit as st

import ui
from src.matching.engine import rank_candidates
from src.storage import db
from src.voice import store

user = ui.require_role("recruiter")
st.title("Interviews & analytics")
jobs = db.list_jobs(recruiter_id=user["id"])
if not jobs:
    st.info("Post a job first.")
    st.stop()
job = st.selectbox("Job", jobs, format_func=lambda j: j.title)
applied = db.list_applicant_ids(job.id)
done = store.interviews(job.id)
pool = [(cid, p) for cid, _, p in db.list_profiles() if cid in applied]

rows = []
for rc in rank_candidates(job, pool):
    part = {c.key: (c.score if c.applicable else 1) * 100 for c in rc.result.components}
    voice = done.get(rc.candidate_id, (0, ""))[0]
    final = (0.4 * part.get("required_skills", 100) + 0.3 * part.get("experience", 100)
             + 0.2 * part.get("education", 100) + 0.1 * voice)
    rows.append({"Candidate": rc.profile.name, "Match": rc.result.score, "Voice": done.get(rc.candidate_id, (None,))[0],
                 "Final": round(final, 1), "id": rc.candidate_id})

c1, c2, c3 = st.columns(3)
c1.metric("Applied", len(rows))
c2.metric("Shortlisted (match 65+)", sum(r["Match"] >= 65 for r in rows))
c3.metric("Interviewed", len(done))
if rows:
    df = pd.DataFrame(rows).sort_values("Final", ascending=False)
    st.dataframe(df.drop(columns="id"), hide_index=True)
    st.bar_chart(df, x="Candidate", y="Final")
    st.download_button("Download report (CSV)", df.drop(columns="id").to_csv(index=False), "report.csv")
    for r in rows:
        if r["id"] in done:
            with st.expander(f"Transcript: {r['Candidate']}"):
                st.text(done[r["id"]][1])
pct, n = store.satisfaction()
st.metric("User satisfaction (target 85%)", f"{pct:.1f}%" if n else "No responses", f"{n} responses", delta_color="off")
