import streamlit as st

import result_notice
import ui

user = ui.require_role("candidate")
st.title("Interview result")
st.caption("Updates about your application from the recruitment team.")
rows = result_notice._run("SELECT result, message FROM result_notices WHERE email=?", (user["email"],))
if not rows:
    st.info("No result has been published yet. Please check again later.", icon=":material/schedule:")
for row in rows:
    box, icon = {"Selected": (st.success, "check_circle"), "Shortlisted": (st.success, "check_circle"),
                 "Under review": (st.warning, "schedule")}.get(row["result"], (st.info, "info"))
    box(f"Application status: **{row['result']}**", icon=f":material/{icon}:")
    with st.container(border=True):
        st.markdown(row["message"].replace("\n", "  \n"))
