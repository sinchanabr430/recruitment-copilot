import pandas as pd
import streamlit as st

import ui
from src.admin.service import delete_candidate_profiles
from src.storage import db

admin = ui.require_role("admin")
ui.brand()
ui.show_flash()
ui.page_header("Candidate management", "Every candidate profile on the platform. Review the details or remove unwanted records.",
               "ADMINISTRATION")

profiles = db.list_profiles()
meta = {c["id"]: c for c in db.list_candidates()}
apps = {}
for a in db.list_applications():
    apps[a["candidate_id"]] = apps.get(a["candidate_id"], 0) + 1

f1, f2, f3 = st.columns([1.3, 1.3, 2.4])
source = f1.selectbox("Source", ["All", "Self-registered", "Uploaded by recruiter"])
status = f2.selectbox("Profile status", ["All", "Complete", "Needs review"])
query = f3.text_input("Search by name, email or skill", placeholder="e.g. Python").strip().lower()

visible = []
for cid, created, p in profiles:
    linked = meta.get(cid, {}).get("user_id") is not None
    if source == "Self-registered" and not linked:
        continue
    if source == "Uploaded by recruiter" and linked:
        continue
    if status == "Complete" and p.completeness < 0.99:
        continue
    if status == "Needs review" and p.completeness >= 0.99:
        continue
    if query and query not in " ".join([p.name or "", p.email or "", *p.skills]).lower():
        continue
    visible.append((cid, created, p, linked))

m1, m2, m3 = st.columns(3)
m1.metric("Profiles shown", f"{len(visible)} of {len(profiles)}")
m2.metric("Self-registered", sum(1 for v in visible if v[3]))
m3.metric("Need review", sum(1 for v in visible if v[2].completeness < 0.99))

if not visible:
    st.info("No candidate profiles match these filters.")
    st.stop()

table = pd.DataFrame([{
    "ID": cid, "Name": p.name or "—", "Email": p.email or "—",
    "Experience": ui.years_label(p.total_experience_years),
    "Top skills": ", ".join(p.skills[:4]) + (f" +{len(p.skills) - 4}" if len(p.skills) > 4 else ""),
    "Completeness": f"{p.completeness:.0%}", "Applications": apps.get(cid, 0),
    "Source": "Self-registered" if linked else "Recruiter upload", "Added": (created or "")[:10],
} for cid, created, p, linked in visible])
picked = ui.selectable_table(table, "cand_tbl")
selected = [visible[i] for i in picked]

st.write("")
if not selected:
    st.caption("Select a row to view the full profile, or several rows to delete them.")
else:
    if st.button(f"Delete {len(selected)} selected", type="primary"):
        ids = [v[0] for v in selected]

        def _do():
            n = delete_candidate_profiles(admin, ids)
            ui.reset_selection("cand_tbl")
            return f"{n} candidate profile(s) deleted."

        ui.confirm_delete(f"This permanently deletes {len(selected)} candidate profile(s) and their applications.",
                          [f"{v[2].name or 'Unknown'} · {v[2].email or 'no email'} (#{v[0]})" for v in selected], _do,
                          note="A candidate's sign-in account is kept; remove it on the Users page if needed.")
    if len(selected) == 1:
        cid, _, profile, _ = selected[0]
        st.markdown(f"#### {ui.esc(profile.name or 'Unknown candidate')}")
        ui.render_profile(profile, key=f"admin_cand_{cid}", editable=False)
        st.download_button("Download profile (JSON)", profile.to_json(), file_name=f"candidate_{cid}.json",
                           mime="application/json")
