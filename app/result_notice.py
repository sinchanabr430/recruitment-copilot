import sqlite3
from contextlib import closing
from urllib.parse import quote

import streamlit as st

import ui
from src.config import DB_PATH

MESSAGES = {
    "Selected": "Congratulations! We are pleased to inform you that you have been selected. We will contact you soon with the next steps.",
    "Shortlisted": "Congratulations! You have been shortlisted for the next round. We will contact you soon with the details.",
    "Under review": "Your application is still under review. Please wait; we will update you soon.",
    "Not selected": "We are sorry to inform you that you have not been shortlisted this time. We encourage you to apply for other openings, and we wish you the best.",
}


def _run(sql, args=()):
    with closing(sqlite3.connect(DB_PATH)) as con, con:
        con.row_factory = sqlite3.Row
        con.execute("CREATE TABLE IF NOT EXISTS result_notices"
                    "(email TEXT PRIMARY KEY, result TEXT, message TEXT)")
        return con.execute(sql, args).fetchall()


def show(page=""):
    user = ui.current_user()
    if not user or str(user["role"]).lower() != "candidate" or "interview" not in page.lower():
        return
    for row in _run("SELECT result, message FROM result_notices WHERE email=?", (user["email"],)):
        with st.container(border=True):
            st.subheader("?? Message from the Recruitment Team")
            box = {"Selected": st.success, "Shortlisted": st.success,
                   "Under review": st.warning}.get(row["result"], st.info)
            box(f"Application status: **{row['result']}**")
            st.markdown(row["message"].replace("\n", "  \n"))


def show_hr():
    """HR: write and send a result at the bottom."""
    user = ui.current_user()
    if not user or str(user["role"]).lower() == "candidate":
        return
    people = {}
    for row in _run("SELECT * FROM users WHERE lower(role)='candidate' ORDER BY email"):
        data = dict(row)
        name = data.get("name") or data.get("full_name")
        people[data["email"]] = name or data["email"].split("@")[0].replace(".", " ").title()
    st.divider()
    st.subheader("Send interview result")
    email = st.selectbox("Candidate", list(people), index=None, key="rn_email")
    result = st.selectbox("Result", list(MESSAGES), index=None, key="rn_result")
    company = st.text_input("Company name", "Our Company", key="rn_company")
    if not (email and result):
        st.caption("Choose a candidate and a result to create the message.")
        return
    draft = (f"Dear {people[email]},\n\nThis is from {company}. Thank you for completing the interview.\n\n"
             f"{MESSAGES[result]}\n\nRegards,\nRecruitment Team, {company}")
    message = st.text_area("Message (you can edit it)", draft, height=260,
                           key=f"rn_{email}_{result}_{company}")
    left, right = st.columns(2)
    if left.button("Send to candidate", type="primary", key="rn_send"):
        _run("INSERT OR REPLACE INTO result_notices VALUES(?,?,?)", (email, result, message))
        st.success(f"Sent to {email}. It now shows in the candidate's account.")
    right.link_button("Open as email in Gmail",
                      "https://mail.google.com/mail/?view=cm&fs=1"
                      f"&to={quote(email)}&su={quote('Your interview result')}&body={quote(message)}")
