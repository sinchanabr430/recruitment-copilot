import pandas as pd
import streamlit as st

import ui
from src.storage import db

ui.require_role("recruiter")
ui.brand()
st.title("Candidates")
st.caption("Everyone in your talent pool – candidates who signed up and resumes you uploaded.")

rows = db.list_profiles()
if not rows:
    st.info("No candidates saved yet. Upload a resume to get started.")
    st.page_link("views/upload.py", label="Upload a resume", icon=":material/upload_file:")
    st.stop()

query = st.text_input("Search by name, email or skill", placeholder="e.g. Python").strip().lower()
visible = [(cid, created, p) for cid, created, p in rows
           if not query or query in " ".join([p.name or "", p.email or "", *p.skills]).lower()]

table = pd.DataFrame([{
    "ID": cid,
    "Name": p.name or "—",
    "Email": p.email or "—",
    "Experience": ui.years_label(p.total_experience_years),
    "Top skills": ", ".join(p.skills[:5]) + (f" +{len(p.skills) - 5}" if len(p.skills) > 5 else ""),
    "Completeness": f"{p.completeness:.0%}",
    "Added": (created or "")[:10],
} for cid, created, p in visible])
st.dataframe(table, width="stretch", hide_index=True)

if visible:
    st.write("")
    chosen = st.selectbox("View candidate", [cid for cid, _, _ in visible],
                          format_func=lambda i: next(f"{p.name or 'Unknown'} (#{i})" for c, _, p in visible if c == i))
    profile = next(p for c, _, p in visible if c == chosen)
    ui.render_profile(profile, key=f"cand{chosen}", editable=False)
    st.download_button("Download JSON", profile.to_json(), file_name=f"candidate_{chosen}.json",
                       mime="application/json")
    if st.button("Delete this candidate"):
        db.delete_candidate(chosen)
        st.rerun()
else:
    st.caption("No candidates match your search.")
