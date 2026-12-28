"""Questions, speech-to-text and explainable (rule-based) answer scoring."""
import io
import re

DETAIL_WORDS = ("project", "built", "used", "because", "improved", "tested", "deployed", "designed", "solved", "result")
FILLERS = ("um", "uh", "you know", "basically", "actually")


def make_questions(skills):
    qs = [("Introduce yourself and describe a project you worked on.", "")]
    qs += [(f"How have you used {s}? Describe a problem you solved with it.", s) for s in skills[:3]]
    return qs


def transcribe(wav_bytes, language="en-IN"):
    import speech_recognition as sr
    rec = sr.Recognizer()
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio = rec.record(source)
    return rec.recognize_google(audio, language=language)


def _has(word, text):
    return re.search(rf"(?<!\w){re.escape(word.lower())}(?!\w)", text) is not None


def evaluate(transcript, skill=""):
    text = transcript.lower()
    words = len(text.split())
    if not words:
        return {"technical": 0, "communication": 0, "score": 0}
    detail = min(sum(_has(w, text) for w in DETAIL_WORDS) / 3, 1)
    technical = 50 * _has(skill, text) + 50 * detail if skill else 100 * detail
    fillers = sum(len(re.findall(rf"\b{f}\b", text)) for f in FILLERS)
    communication = max(min(words / 50, 1) * 100 - 3 * fillers, 0)
    return {"technical": round(technical), "communication": round(communication),
            "score": round(0.6 * technical + 0.4 * communication)}
