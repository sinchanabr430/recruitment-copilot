from src.voice.screener import evaluate, make_questions


def test_detailed_answer_beats_short_one():
    good = "I used Python in a project because we needed automation. I built and tested it. " * 4
    assert evaluate(good, "Python")["score"] > 80 > evaluate("yes", "Python")["score"]


def test_empty_answer_and_questions():
    assert evaluate("", "SQL")["score"] == 0
    assert len(make_questions(["a", "b", "c", "d"])) == 4
