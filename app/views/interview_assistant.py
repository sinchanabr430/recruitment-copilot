import pandas as pd
import streamlit as st

import ui
from src.interview import config, store
from src.interview.question_generator import CATEGORIES, generate_questions, list_roles, resolve_role
from src.interview.report_generator import build_report, report_csv, report_markdown
from src.interview.simulator import start_session
from src.storage import db

user = ui.require_role("recruiter")
ui.brand()
ui.show_flash()
ui.page_header("Interview Assistant", "Generate role-specific questions, run an AI interview simulation and review the reports.",
               "MILESTONE 3")
st.caption(f"Interview engine: **{config.mode_label()}**" +
           ("" if config.llm_available() else "  ·  add an Azure OpenAI key in Settings to switch to a language model"))

profiles = db.list_profiles()                              # [(id, created, profile)]
names = {cid: (p.name or f"Candidate {cid}") for cid, _, p in profiles}
tab_q, tab_sim, tab_rep = st.tabs(["Question generator", "Interview simulation", "Interview reports"])

# ============================================================== question generator
with tab_q:
    jobs = db.list_jobs(recruiter_id=user["id"])
    c1, c2 = st.columns(2)
    source = c1.radio("Job position from", ["Standard role", "My posted job", "Custom title"], horizontal=True)
    skills, job = None, None
    if source == "Standard role":
        role = c1.selectbox("Job position", list_roles())
    elif source == "My posted job":
        if jobs:
            job_id = c1.selectbox("Job position", [j.id for j in jobs],
                                  format_func=lambda i: next(f"{j.title} · {j.company or 'no company'}" for j in jobs if j.id == i))
            job = next(j for j in jobs if j.id == job_id)
            role, skills = job.title, job.required_skills
        else:
            c1.info("You have no posted jobs yet. Choose a standard role or post a job first.")
            role = list_roles()[0]
    else:
        role = c1.text_input("Job title", placeholder="e.g. Senior Data Scientist")
    level = c2.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    d1, d2 = c2.columns(2)
    category = d1.selectbox("Question type", ["All"] + CATEGORIES)
    count = d2.slider("Number of questions", 5, 25, 15)
    cand_id = st.selectbox("Tailor to a candidate's skill gaps (optional)", [None] + [cid for cid, _, _ in profiles],
                           format_func=lambda i: "No candidate" if i is None else names[i])

    if st.button("Generate questions", type="primary", disabled=not (role or "").strip()):
        gaps = []
        if cand_id is not None:
            prof = next(p for cid, _, p in profiles if cid == cand_id)
            wanted = skills or resolve_role(role)["skills"]
            gaps = [s for s in wanted if s not in prof.skills]
        with st.spinner("Generating questions…"):
            qs = generate_questions(role, level.lower(), count, skills=skills, gaps=gaps, category=category)
        st.session_state["iq"] = {"role": role, "level": level.lower(), "questions": qs, "candidate_id": cand_id}

    data = st.session_state.get("iq")
    if data:
        qs = data["questions"]
        st.markdown(f"#### {len(qs)} questions for {ui.esc(data['role'])} · {data['level'].title()}")
        for i, q in enumerate(qs, 1):
            with st.container(border=True):
                st.markdown(f"**{i}. {ui.esc(q.question)}**")
                tags = [q.category, q.difficulty.title(), q.time_hint] + ([q.skill] if q.skill else [])
                html = ui.chips(tags, "chip-muted") + (ui.chips(["Skill gap"], "chip-amber") if q.focus else "")
                st.markdown(html, unsafe_allow_html=True)
        table = pd.DataFrame([q.to_dict() for q in qs])[["id", "category", "difficulty", "question", "time_hint"]]
        a, b, c = st.columns([1.2, 1.2, 3])
        a.download_button("Download (CSV)", table.to_csv(index=False), file_name="interview_questions.csv", mime="text/csv")
        md = "\n".join(f"{i}. {q.question}  _({q.category}, {q.difficulty}, {q.time_hint})_" for i, q in enumerate(qs, 1))
        b.download_button("Download (Markdown)", f"# {data['role']} interview questions\n\n{md}\n",
                          file_name="interview_questions.md", mime="text/markdown")
        if c.button("Save questions to the database"):
            ui.flash(f"{store.save_questions(data['role'], qs)} questions saved.")
            st.rerun()
        st.markdown("##### Send this interview to a candidate")
        st.caption("The candidate sees it under **My Interview** when they sign in, answers the questions, and the result "
                   "appears in Interview reports.")
        if profiles:
            t1, t2 = st.columns([3, 1.2], vertical_alignment="bottom")
            target = t1.selectbox("Candidate", [cid for cid, _, _ in profiles], format_func=lambda i: names[i],
                                  index=([cid for cid, _, _ in profiles].index(data["candidate_id"])
                                         if data.get("candidate_id") in names else 0), key="assign_to")
            if t2.button("Assign interview", type="primary"):
                store.create_assignment(target, user["id"], data["role"], data["level"], qs)
                ui.flash(f"Interview assigned to {names[target]}. They will see it under My Interview.")
                st.rerun()
        else:
            st.info("Upload candidate resumes first, then you can assign an interview.")

# ============================================================== simulation
with tab_sim:
    if not profiles:
        st.info("Upload candidate resumes first (Resume Upload), then run an interview simulation.")
    else:
        sim = st.session_state.get("sim")
        if sim is None:
            generated = st.session_state.get("iq")
            s1, s2 = st.columns(2)
            cid = s1.selectbox("Candidate", [cid for cid, _, _ in profiles], format_func=lambda i: names[i])
            use_generated = bool(generated) and s2.checkbox(
                f"Use the {len(generated['questions'])} questions generated for {generated['role']}", value=True)
            if use_generated:
                role, level, questions = generated["role"], generated["level"], generated["questions"]
                n = len(questions)
            else:
                role = s2.selectbox("Job position", list_roles(), key="sim_role")
                level = s2.selectbox("Difficulty", ["easy", "medium", "hard"], index=1, key="sim_level")
                n = s2.slider("Number of questions", 3, 15, 6, key="sim_n")
                questions = None
            if st.button("Start interview", type="primary"):
                prof = next(p for i, _, p in profiles if i == cid)
                gaps = [s for s in resolve_role(role)["skills"] if s not in prof.skills] if not use_generated else None
                st.session_state["sim"] = start_session(names[cid], role, level, n, questions=questions, candidate_id=cid,
                                                        gaps=gaps)
                st.session_state["sim_saved"] = False
                st.rerun()
        else:
            top = st.columns([4, 1])
            top[0].markdown(f"**Candidate:** {ui.esc(sim.candidate_name)}  ·  **Role:** {ui.esc(sim.role)}  ·  "
                            f"**Question {min(sim.index + 1, len(sim.questions))} of {len(sim.questions)}**")
            if top[1].button("End session"):
                st.session_state.pop("sim")
                st.rerun()
            st.progress(sim.index / len(sim.questions))
            with st.chat_message("assistant"):
                st.write(sim.greeting())
            for i, r in enumerate(sim.records, 1):
                with st.chat_message("assistant"):
                    st.write(f"Q{i}. {r.question.question}")
                with st.chat_message("user"):
                    st.write(r.answer or "(no answer)")
                    st.caption(f"Evaluator: {r.evaluation.score}/10. {r.evaluation.feedback}")
            if not sim.done:
                with st.chat_message("assistant"):
                    st.write(f"Q{sim.index + 1}. {sim.current.question}")
                    st.caption(f"{sim.current.category} · {sim.current.difficulty} · about {sim.current.time_hint}")
                with st.form("answer_form", clear_on_submit=True):
                    answer = st.text_area("Your answer", height=140, placeholder="Type the candidate's answer here…")
                    sent = st.form_submit_button("Send", type="primary")
                if sent:
                    sim.submit(answer)
                    st.rerun()
            else:
                rep = build_report(sim)
                if not st.session_state.get("sim_saved"):
                    store.save_session(sim); store.mark_owner(sim.session_id, user["id"])
                    st.session_state["sim_saved"] = True
                st.success("Interview finished. The result was saved.")
                m1, m2, m3 = st.columns(3)
                m1.metric("Overall score", f"{rep.overall}/10")
                m2.metric("Recommendation", rep.recommendation)
                m3.metric("Questions answered", rep.questions_answered)
                if rep.category_scores:
                    st.bar_chart(pd.Series(rep.category_scores, name="Score"))
                left, right = st.columns(2)
                left.markdown("**Strengths**")
                for s in rep.strengths or ["No answer scored 7.5 or higher."]:
                    left.markdown(f"- {s}")
                right.markdown("**Areas to improve**")
                for s in rep.improvements or ["No answer scored below 6."]:
                    right.markdown(f"- {s}")
                d1, d2, d3 = st.columns([1.3, 1.3, 3])
                d1.download_button("Report (Markdown)", report_markdown(rep), file_name="interview_report.md",
                                   mime="text/markdown")
                d2.download_button("Report (CSV)", report_csv(rep), file_name="interview_report.csv", mime="text/csv")
                if d3.button("Start a new interview"):
                    st.session_state.pop("sim")
                    st.rerun()
                st.info("To send this decision to your ATS, open **ATS Integration** in the sidebar.")

# ============================================================== reports (HR view)
with tab_rep:
    assigned = store.list_assignments(); assigned = [x for x in assigned if x["recruiter_id"] == user["id"]]
    if assigned:
        st.markdown("##### Assigned interviews")
        st.dataframe(pd.DataFrame([{"Candidate": r["candidate_name"] or "—", "Role": r["job_role"], "Level": r["level"].title(),
                                    "Questions": len(r["questions"]),
                                    "Status": "Completed" if r["status"] == "completed" else "Waiting for candidate",
                                    "Assigned": r["created_at"], "Completed": r["completed_at"] or "—"} for r in assigned]),
                     hide_index=True, width="stretch")
    rows = store.list_interviews_for(user["id"])
    if not rows:
        st.info("No interviews have been completed yet.")
    else:
        df = pd.DataFrame(rows).rename(columns={"candidate_name": "Candidate", "job_role": "Role", "answered": "Questions",
                                                 "overall": "Score /10", "taken_at": "Date"})
        m1, m2 = st.columns(2)
        m1.metric("Interviews completed", len(df))
        m2.metric("Average score", f"{df['Score /10'].mean():.1f}/10")
        st.dataframe(df[["Candidate", "Role", "Questions", "Score /10", "Date"]], hide_index=True, width="stretch")
        pick = st.selectbox("Open an interview", [r["session_id"] for r in rows],
                            format_func=lambda s: next(f"{r['candidate_name']} · {r['job_role']} · {r['overall']}/10"
                                                       for r in rows if r["session_id"] == s))
        detail = store.get_interview_rows(pick)
        for i, r in enumerate(detail, 1):
            with st.expander(f"{i}. {r['question']}  ({r['score']}/10)"):
                st.markdown(f"**Answer:** {ui.esc(r['answer'] or '(no answer)')}")
                st.markdown(f"**Feedback:** {ui.esc(r['feedback'] or '')}")


import result_notice
result_notice.show_hr()
