"""Interview simulation (Milestone 3, Part B): a conversation that asks one question at a time."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.interview.evaluator import Evaluation, evaluate_answer
from src.interview.question_generator import Question, generate_questions


@dataclass
class AnswerRecord:
    question: Question
    answer: str
    evaluation: Evaluation


@dataclass
class InterviewSession:
    candidate_name: str
    role: str
    level: str
    questions: List[Question]
    candidate_id: Optional[int] = None
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    records: List[AnswerRecord] = field(default_factory=list)
    use_llm: Optional[bool] = None

    @property
    def index(self) -> int:
        return len(self.records)

    @property
    def done(self) -> bool:
        return self.index >= len(self.questions)

    @property
    def current(self) -> Optional[Question]:
        return None if self.done else self.questions[self.index]

    def greeting(self) -> str:
        name = self.candidate_name.split()[0] if self.candidate_name else "there"
        return (f"Hello {name}, I'm your AI interviewer today for the {self.role} role. "
                f"We have {len(self.questions)} questions. Take your time and answer in your own words. "
                f"Let's begin.")

    def submit(self, answer: str) -> Evaluation:
        if self.done:
            raise ValueError("The interview is already finished.")
        q = self.current
        ev = evaluate_answer(q, answer, use_llm=self.use_llm)
        self.records.append(AnswerRecord(q, (answer or "").strip(), ev))
        return ev

    def transition(self, ev: Evaluation) -> str:
        """Short interviewer remark between questions."""
        if self.done:
            return "Thank you, that was the last question. I'm preparing your interview report."
        if ev.score >= 8:
            return "Great answer. Next question."
        if ev.score >= 5:
            return "Thanks. Let's move on."
        return "Thanks for trying. Let's continue."

    def transcript(self) -> List[dict]:
        """Chat messages in order: [{'role': 'interviewer'|'candidate', 'text': ...}]"""
        msgs = [{"role": "interviewer", "text": self.greeting()}]
        for i, r in enumerate(self.records):
            msgs.append({"role": "interviewer", "text": f"Q{i + 1}. {r.question.question}"})
            msgs.append({"role": "candidate", "text": r.answer})
            msgs.append({"role": "interviewer", "text": self.transition(r.evaluation) if i < len(self.questions) - 1
                         else "Thank you, that was the last question."})
        if not self.done:
            msgs.append({"role": "interviewer", "text": f"Q{self.index + 1}. {self.current.question}"})
        return msgs


# in-memory registry used by the REST API (the Streamlit page keeps its session in st.session_state)
SESSIONS: Dict[str, InterviewSession] = {}


def start_session(candidate_name: str, role: str, level: str = "medium", count: int = 8,
                  questions: Optional[List[Question]] = None, candidate_id: Optional[int] = None,
                  skills=None, gaps=None, use_llm: Optional[bool] = None) -> InterviewSession:
    qs = questions or generate_questions(role, level, count, skills=skills, gaps=gaps, use_llm=use_llm)
    session = InterviewSession(candidate_name or "Candidate", role, level, qs, candidate_id, use_llm=use_llm)
    SESSIONS[session.session_id] = session
    return session
