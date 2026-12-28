import io

import streamlit as st

import ui
from src.storage import db
from src.voice import screener, store

user = ui.require_role("candidate")
st.title("Voice interview")
me = db.get_candidate_by_user(user["id"])
jobs = [j for j in db.list_jobs() if me and j.id in db.applied_job_ids(me[0])]
if not jobs:
    st.info("Upload your resume and apply to a job first.")
    st.stop()
job = st.selectbox("Job", jobs, format_func=lambda j: j.title)
if me[0] in store.interviews(job.id):
    st.success("Interview submitted for this job.")
    st.stop()

answers = []
for i, (question, skill) in enumerate(screener.make_questions(job.required_skills)):
    st.subheader(f"Q{i + 1}. {question}")
    if st.button("🔊 Play question", key=f"play{job.id}_{i}"):
        from gtts import gTTS
        buf = io.BytesIO()
        try:
            gTTS(question).write_to_fp(buf)
            st.audio(buf.getvalue(), format="audio/mp3", autoplay=True)
        except Exception:
            st.warning("Audio is unavailable. Please read the question.")
    audio = st.audio_input("Record your answer", key=f"a{job.id}_{i}")
    if audio:
        key = f"t{audio.file_id}"
        if key not in st.session_state:
            try:
                with st.spinner("Transcribing..."):
                    st.session_state[key] = screener.transcribe(audio.getvalue())
            except Exception:
                st.error("Could not transcribe. Check the internet connection and record again.")
        if key in st.session_state:
            st.write(st.session_state[key])
            answers.append((question, skill, st.session_state[key]))

total = len(screener.make_questions(job.required_skills))
if st.button("Submit interview", type="primary", disabled=len(answers) < total):
    score = sum(screener.evaluate(t, s)["score"] for _, s, t in answers) / total
    store.save_interview(me[0], job.id, round(score, 1), "\n\n".join(f"{q}\n{t}" for q, _, t in answers))
    st.rerun()
