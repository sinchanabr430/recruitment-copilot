
import streamlit as st
from voice_answer import voice_text_area

import ui
from src.interview import store
from src.interview.question_generator import (
    question_from_dict,
    list_roles,
    generate_questions,
)
from src.interview.report_generator import build_report
from src.interview.simulator import InterviewSession
from src.storage import db


# Recruiter-assigned interview scores remain private.
SHOW_SCORE_TO_CANDIDATE = False

user = ui.require_role("candidate")

ui.brand()
ui.show_flash()
ui.page_header(
    "My Interview",
    "Practise with AI or complete an interview assigned by your recruiter.",
    "INTERVIEW",
)

saved = db.get_candidate_by_user(user["id"])

if not saved:
    st.info(
        f"Please add your resume before starting an interview. "
        f"Your candidate profile is matched using your account email ({user['email']})."
    )
    st.stop()

cid, profile = saved
candidate_name = profile.name or user["name"]


def save_practice_if_needed(session):
    """Save practice separately from recruiter interview results."""
    saved_id = st.session_state.get("practice_saved_session_id")

    if saved_id != session.session_id:
        store.save_practice_session(session)
        st.session_state["practice_saved_session_id"] = session.session_id


# Three separate candidate areas
practice_tab, assigned_tab, history_tab = st.tabs(
    [
        "AI Practice Interview",
        "Recruiter Assigned Interview",
        "Practice History",
    ]
)


# =========================================================
# 1. INDEPENDENT AI PRACTICE INTERVIEW
# =========================================================

with practice_tab:

    st.subheader("Practise with your AI Interviewer")

    st.write(
        "Choose a job role and difficulty level. The AI will generate "
        "role-specific questions and provide feedback after your practice."
    )

    practice_sim = st.session_state.get("practice_sim")

    if practice_sim is None:

        roles = list_roles()

        if not roles:
            st.warning("No interview roles are currently available.")

        else:
            selected_role = st.selectbox(
                "Choose your target job role",
                roles,
                key="practice_role",
            )

            selected_level = st.selectbox(
                "Choose difficulty level",
                ["easy", "medium", "hard"],
                format_func=lambda x: x.capitalize(),
                key="practice_level",
            )

            question_count = st.selectbox(
                "Number of questions",
                [5, 8, 10],
                index=0,
                key="practice_question_count",
            )

            if st.button(
                "Start AI Practice Interview",
                type="primary",
                key="start_practice",
            ):

                with st.spinner("Preparing your interview questions..."):

                    questions = generate_questions(
                        selected_role,
                        level=selected_level,
                        count=question_count,
                        use_llm=None,
                    )

                if not questions:
                    st.error(
                        "Questions could not be generated. Please try again."
                    )

                else:
                    st.session_state["practice_sim"] = InterviewSession(
                        candidate_name,
                        selected_role,
                        selected_level,
                        questions,
                        candidate_id=cid,
                        use_llm=None,
                    )

                    st.session_state.pop(
                        "practice_saved_session_id",
                        None,
                    )

                    st.rerun()

    else:

        sim = practice_sim

        st.markdown(
            f"**Role:** {ui.esc(sim.role)}  \n"
            f"**Difficulty:** {ui.esc(sim.level.capitalize())}"
        )

        if not sim.done:
            st.progress(sim.index / len(sim.questions))
            st.caption(
                f"Question {sim.index + 1} of {len(sim.questions)}"
            )

        with st.chat_message("assistant"):
            st.write(sim.greeting())

        for i, record in enumerate(sim.records, 1):

            with st.chat_message("assistant"):
                st.write(f"Q{i}. {record.question.question}")

            with st.chat_message("user"):
                st.write(record.answer or "(No answer provided)")

        if not sim.done:

            with st.chat_message("assistant"):
                st.write(
                    f"Q{sim.index + 1}. {sim.current.question}"
                )
                st.caption(
                    f"{sim.current.category} · "
                    f"About {sim.current.time_hint}"
                )

            with st.form(
                "practice_answer_form",
                clear_on_submit=True,
            ):

                answer = voice_text_area(
                    "Your answer",
                    height=160,
                    placeholder="Type your answer here...",
                )

                submitted = st.form_submit_button(
                    "Submit answer",
                    type="primary",
                )

            if submitted:

                sim.submit(answer)

                if sim.done:
                    save_practice_if_needed(sim)

                st.rerun()

        else:

            save_practice_if_needed(sim)

            report = build_report(sim)

            st.success("Your AI practice interview is complete!")

            st.divider()
            st.subheader("Your Practice Performance")

            st.metric(
                "Overall score",
                f"{report.overall}/10",
            )

            st.write(
                f"**Questions answered:** {report.questions_answered}"
            )

            st.write(
                f"**Recommendation:** {report.recommendation}"
            )

            if report.category_scores:

                st.subheader("Category-wise Performance")

                for category, score in report.category_scores.items():
                    st.write(f"**{category}:** {score}/10")

            if report.strengths:

                st.subheader("Your Strengths")

                for item in report.strengths:
                    st.markdown(f"- {item}")

            if report.improvements:

                st.subheader("Areas to Improve")

                for item in report.improvements:
                    st.markdown(f"- {item}")

            st.subheader("Question-wise Feedback")

            for i, record in enumerate(sim.records, 1):

                with st.expander(
                    f"Question {i}: {record.question.question}"
                ):

                    st.write("**Your answer:**")
                    st.write(record.answer or "No answer provided")

                    st.write("**Score:**")
                    st.write(f"{record.evaluation.score}/10")

                    st.write("**Feedback:**")
                    st.write(record.evaluation.feedback)

                    if record.evaluation.missing:

                        st.write("**Points you missed:**")

                        for item in record.evaluation.missing:
                            st.markdown(f"- {item}")

            st.divider()

            if st.button(
                "Start Another Practice Interview",
                type="primary",
                key="another_practice",
            ):

                st.session_state.pop("practice_sim", None)
                st.session_state.pop(
                    "practice_saved_session_id",
                    None,
                )

                st.rerun()


# =========================================================
# 2. RECRUITER-ASSIGNED INTERVIEW
# =========================================================

with assigned_tab:

    st.subheader("Recruiter Assigned Interviews")

    mine = store.list_assignments(candidate_id=cid)

    pending = [
        a for a in mine
        if a["status"] != "completed"
    ]

    done = [
        a for a in mine
        if a["status"] == "completed"
    ]

    assigned_sim = st.session_state.get("my_sim")

    if assigned_sim is None:

        if pending:

            pick = st.selectbox(
                "Your assigned interviews",
                [a["id"] for a in pending],
                format_func=lambda i: next(
                    f"{a['job_role']} · "
                    f"{len(a['questions'])} questions · "
                    f"sent {a['created_at']}"
                    for a in pending
                    if a["id"] == i
                ),
                key="assigned_interview_pick",
            )

            chosen = next(
                a for a in pending
                if a["id"] == pick
            )

            st.write(
                f"This interview has **{len(chosen['questions'])} questions**. "
                "Answer in your own words and give examples where possible. "
                "You cannot return to a previous question."
            )

            if st.button(
                "Start Assigned Interview",
                type="primary",
                key="start_assigned",
            ):

                questions = [
                    question_from_dict(q)
                    for q in chosen["questions"]
                ]

                st.session_state["my_sim"] = InterviewSession(
                    candidate_name,
                    chosen["job_role"],
                    chosen["level"],
                    questions,
                    candidate_id=cid,
                    use_llm=None,
                )

                st.session_state["my_assignment"] = chosen["id"]

                st.rerun()

        else:

            st.info(
                "You currently have no pending recruiter-assigned interviews. "
                "You can use AI Practice Interview to practise independently."
            )

        if done:

            st.subheader("Completed Assigned Interviews")

            for assignment in done:

                line = (
                    f"{assignment['job_role']} · "
                    f"completed {assignment['completed_at']}"
                )

                if SHOW_SCORE_TO_CANDIDATE and assignment["session_id"]:

                    rows = store.get_interview_rows(
                        assignment["session_id"]
                    )

                    if rows:
                        average = (
                            sum(r["score"] for r in rows) / len(rows)
                        )

                        line += f" · score {average:.1f}/10"

                st.markdown(f"- {line}")

    else:

        sim = assigned_sim

        st.markdown(
            f"**{ui.esc(sim.role)}** · "
            f"Question {min(sim.index + 1, len(sim.questions))} "
            f"of {len(sim.questions)}"
        )

        if not sim.done:
            st.progress(sim.index / len(sim.questions))

        with st.chat_message("assistant"):
            st.write(sim.greeting())

        for i, record in enumerate(sim.records, 1):

            with st.chat_message("assistant"):
                st.write(f"Q{i}. {record.question.question}")

            with st.chat_message("user"):
                st.write(record.answer or "(No answer provided)")

                if SHOW_SCORE_TO_CANDIDATE:
                    st.caption(
                        f"Score {record.evaluation.score}/10. "
                        f"{record.evaluation.feedback}"
                    )

        if not sim.done:

            with st.chat_message("assistant"):
                st.write(
                    f"Q{sim.index + 1}. {sim.current.question}"
                )
                st.caption(
                    f"{sim.current.category} · "
                    f"About {sim.current.time_hint}"
                )

            with st.form(
                "assigned_answer_form",
                clear_on_submit=True,
            ):

                answer = voice_text_area(
                    "Your answer",
                    height=160,
                    placeholder="Type your answer here...",
                )

                submitted = st.form_submit_button(
                    "Submit answer",
                    type="primary",
                )

            if submitted:

                sim.submit(answer)

                if sim.done:

                    store.save_session(sim)

                    store.complete_assignment(
                        st.session_state["my_assignment"],
                        sim.session_id,
                    )

                st.rerun()

        else:

            st.success(
                "Thank you! Your interview is complete "
                "and has been sent to your recruiter."
            )

            if SHOW_SCORE_TO_CANDIDATE:
                report = build_report(sim)

                st.metric(
                    "Overall score",
                    f"{report.overall}/10",
                )

            if st.button(
                "Back to Assigned Interviews",
                key="back_to_assigned",
            ):

                st.session_state.pop("my_sim", None)
                st.session_state.pop("my_assignment", None)

                st.rerun()


# =========================================================
# 3. PRIVATE CANDIDATE PRACTICE HISTORY
# =========================================================

with history_tab:

    st.subheader("My Practice History")

    practice_history = store.list_practice_sessions(
        candidate_id=cid
    )

    if not practice_history:

        st.info(
            "You have not completed any independent AI practice interviews yet."
        )

    else:

        st.write(
            "Only your independent practice interviews are displayed here."
        )

        for item in practice_history:

            practice_report = item["report"]

            st.markdown(
                f"**{item['job_role']}** · "
                f"{item['level'].capitalize()} · "
                f"Score: {practice_report['overall']}/10 · "
                f"{item['created_at']}"
            )

        st.divider()

        selected_session = st.selectbox(
            "View a previous practice report",
            [item["session_id"] for item in practice_history],
            format_func=lambda session_id: next(
                f"{item['job_role']} · {item['created_at']}"
                for item in practice_history
                if item["session_id"] == session_id
            ),
            key="practice_history_pick",
        )

        selected_item = next(
            item for item in practice_history
            if item["session_id"] == selected_session
        )

        previous_report = selected_item["report"]

        st.subheader("Previous Practice Report")

        st.metric(
            "Overall score",
            f"{previous_report['overall']}/10",
        )

        st.write(
            f"**Questions answered:** "
            f"{previous_report['questions_answered']}"
        )

        for i, detail in enumerate(
            previous_report["details"],
            1,
        ):

            with st.expander(
                f"Question {i}: {detail['question']}"
            ):

                st.write("**Your answer:**")
                st.write(detail["answer"] or "No answer provided")

                st.write(
                    f"**Score:** {detail['score']}/10"
                )

                st.write("**Feedback:**")
                st.write(detail["feedback"])

                if detail["missing"]:

                    st.write("**Points you missed:**")

                    for point in detail["missing"]:
                        st.markdown(f"- {point}")
