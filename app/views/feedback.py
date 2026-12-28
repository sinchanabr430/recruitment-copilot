import streamlit as st

import ui
from src.voice import store

user = ui.current_user()
st.title("Feedback")
rating = st.slider("How satisfied are you? (1 = poor, 5 = excellent)", 1, 5, 3)
if st.button("Submit"):
    store.save_feedback(user["id"], rating)
    st.success("Thank you!")
