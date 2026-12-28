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
    """HR: the score fills in from this recruiter's interview and picks the result."""
    user = ui.current_user()
    if not user or str(user["role"]).lower() == "candidate":
        return
    from src.interview import store
    emails = [r["email"] for r in _run("SELECT email FROM users WHERE lower(role)='candidate' ORDER BY email")]
    st.divider()
    st.subheader("Send interview result")
    email = st.selectbox("Candidate", emails, index=None, key="rn_email")
    company = st.text_input("Company name", "Our Company", key="rn_company")
    if not email:
        st.caption("Choose a candidate.")
        return
    ids = {r["id"] for r in _run("SELECT id FROM candidates WHERE lower(email)=lower(?) OR user_id IN "
                                 "(SELECT id FROM users WHERE lower(email)=lower(?))", (email, email))}
    mine = [i for i in store.list_interviews_for(user["id"]) if i["candidate_id"] in ids]
    found = float(mine[0]["overall"]) if mine else None
    if found is None:
        st.caption("No completed interview from you for this candidate. Type a score to continue.")
    score = st.number_input("Interview score (out of 10)", 0.0, 10.0, value=found, step=0.1,
                            key=f"rn_score_{email}")
    if score is None:
        return
    auto = ("Selected" if score >= 8.5 else "Shortlisted" if score >= 7
            else "Under review" if score >= 5 else "Not selected")
    result = st.selectbox("Result (chosen from the score, you can change it)", list(MESSAGES),
                          index=list(MESSAGES).index(auto), key=f"rn_result_{email}_{score}")
    row = _run("SELECT name FROM users WHERE lower(email)=lower(?)", (email,))
    draft = (f"Dear {row[0]['name']},\n\nThis is from {company}. Thank you for completing the interview.\n\n"
             f"{MESSAGES[result]}\n\nRegards,\nRecruitment Team, {company}")
    message = st.text_area("Message (you can edit it)", draft, height=260,
                           key=f"rn_{email}_{result}_{company}")
    left, right = st.columns(2)
    if left.button("Send to candidate", type="primary", key="rn_send"):
        _run("INSERT OR REPLACE INTO result_notices VALUES(?,?,?)", (email, result, message))
        st.success(f"Sent to {email}.")
    right.link_button("Open as email in Gmail",
                      "https://mail.google.com/mail/?view=cm&fs=1"
                      f"&to={quote(email)}&su={quote('Your interview result')}&body={quote(message)}")
