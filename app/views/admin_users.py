import pandas as pd
import streamlit as st

import ui
from src.admin.service import AdminError, delete_accounts, set_account_active
from src.storage import db

admin = ui.require_role("admin")
ui.brand()
ui.show_flash()
ui.page_header("User management", "Candidates, recruiters and administrators. Tick rows to disable, enable or delete accounts.",
               "ADMINISTRATION")

users = db.list_users()
jobs_by_owner = {}
for j in db.list_jobs():
    jobs_by_owner[j.recruiter_id] = jobs_by_owner.get(j.recruiter_id, 0) + 1
has_resume = {u["id"] for u in users if u["role"] == "candidate" and db.get_candidate_by_user(u["id"])}

f1, f2, f3 = st.columns([1.2, 1.2, 2.6])
role_filter = f1.selectbox("Role", ["All", "Candidate", "Recruiter", "Administrator"])
status_filter = f2.selectbox("Status", ["All", "Active", "Disabled"])
query = f3.text_input("Search by name or email", placeholder="e.g. rita@company.com").strip().lower()

role_map = {"Candidate": "candidate", "Recruiter": "recruiter", "Administrator": "admin"}
visible = [u for u in users
           if (role_filter == "All" or u["role"] == role_map[role_filter])
           and (status_filter == "All" or bool(u["active"]) == (status_filter == "Active"))
           and (not query or query in f"{u['name']} {u['email']}".lower())]

m1, m2, m3 = st.columns(3)
m1.metric("Accounts shown", f"{len(visible)} of {len(users)}")
m2.metric("Active", sum(1 for u in visible if u["active"]))
m3.metric("Disabled", sum(1 for u in visible if not u["active"]))

if not visible:
    st.info("No accounts match these filters.")
    st.stop()


def _activity(u):
    if u["role"] == "recruiter":
        return f"{jobs_by_owner.get(u['id'], 0)} job(s) posted"
    if u["role"] == "candidate":
        return "Resume uploaded" if u["id"] in has_resume else "No resume yet"
    return "—"


table = pd.DataFrame([{
    "ID": u["id"], "Name": u["name"], "Email": u["email"], "Role": ui.role_label(u["role"]),
    "Status": "Active" if u["active"] else "Disabled", "Activity": _activity(u), "Joined": (u["created_at"] or "")[:10],
} for u in visible])
picked = ui.selectable_table(table, "users_tbl")
selected = [visible[i] for i in picked]

st.write("")
if not selected:
    st.caption("Select one or more rows in the table to manage them.")
else:
    st.markdown(f"**{len(selected)} selected**")
    b1, b2, b3, _ = st.columns([1.2, 1.2, 1.2, 3])
    if b1.button("Disable", disabled=not any(u["active"] for u in selected)):
        try:
            for u in selected:
                if u["active"]:
                    set_account_active(admin, u["id"], False)
            ui.flash("Selected accounts disabled. They can no longer sign in.")
            ui.reset_selection("users_tbl")
            st.rerun()
        except AdminError as exc:
            st.error(str(exc))
    if b2.button("Enable", disabled=all(u["active"] for u in selected)):
        try:
            for u in selected:
                if not u["active"]:
                    set_account_active(admin, u["id"], True)
            ui.flash("Selected accounts enabled.")
            ui.reset_selection("users_tbl")
            st.rerun()
        except AdminError as exc:
            st.error(str(exc))
    if b3.button("Delete", type="primary"):
        ids = [u["id"] for u in selected]

        def _do():
            n = delete_accounts(admin, ids)
            ui.reset_selection("users_tbl")
            return f"{n} account(s) deleted together with their data."

        ui.confirm_delete(f"This permanently deletes {len(selected)} account(s) and everything they own.",
                          [f"{u['name']} · {u['email']} ({ui.role_label(u['role'])})" for u in selected], _do,
                          note="Candidates lose their profile and applications. Recruiters lose their job postings "
                               "and the applications to them. This cannot be undone.")
