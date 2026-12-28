import pandas as pd
import streamlit as st

import ui
from src.ats.registry import provider_status
from src.interview import config
from src.interview.report_generator import HOLD_AT, SELECT_AT

user = ui.current_user()
if not user or user["role"] not in ("recruiter", "admin"):
    st.warning("Please sign in as a recruiter or administrator.")
    st.stop()
ui.brand()
ui.page_header("Settings", "Interview engine, ATS connections and decision thresholds.", "CONFIGURATION")

st.subheader("Interview engine")
provider = config.llm_provider()
st.markdown(ui.chips([config.mode_label()], "chip-green" if provider != "offline" else "chip-muted"), unsafe_allow_html=True)
if provider == "offline":
    st.markdown("The built-in engine writes questions from a question bank and scores answers by the key points they cover. "
                "To use a language model instead, create a file named `.env` in the project folder:")
    st.code("AZURE_OPENAI_API_KEY=your-key\nAZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com\n"
            "AZURE_OPENAI_DEPLOYMENT=gpt-4o\n", language="text")
    st.caption("Then run `pip install openai` and restart the app. Keep the file private; it is already in .gitignore.")
if st.button("Test the language model", disabled=provider == "offline"):
    try:
        st.success("Reply: " + config.chat("Reply with the single word OK.").strip()[:80])
    except RuntimeError as exc:
        st.error(str(exc))

st.subheader("ATS connections")
st.dataframe(pd.DataFrame([{"System": p["label"], "Configured": "Yes" if p["configured"] else "No",
                            "Settings needed": ", ".join(p["env_vars"]) or "none"} for p in provider_status()]),
             hide_index=True, width="stretch")

st.subheader("Decision thresholds")
st.markdown(f"Overall interview score out of 10: **{SELECT_AT:g} or more = Selected**, **{HOLD_AT:g} to {SELECT_AT:g} = On hold**, "
            f"**below {HOLD_AT:g} = Rejected**.")
