from types import SimpleNamespace

from app.routers.quiz import _get_last_attempt_wrong_topics
from app.models.quiz import QuizAttempt, QuizQuestion, Quiz


class FakeQuery:
    def __init__(self, first=None, all_=None):
        self._first = first
        self._all = all_

    def join(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def first(self):
        return self._first

    def all(self):
        return self._all


class FakeQuestion(SimpleNamespace):
    pass


class FakeSession:
    def __init__(self, attempt, questions):
        self.attempt = attempt
        self.questions = questions

    def query(self, entity, *rest):
        if entity is QuizAttempt:
            return FakeQuery(first=self.attempt)
        return FakeQuery(all_=self.questions)


def make_attempt(answers):
    return SimpleNamespace(quiz_id=1, answers=answers)


def make_question(qid, correct, topic):
    return FakeQuestion(id=qid, correct_option=correct, topic=topic)


def test_get_last_attempt_wrong_topics_collects_incorrect_topics():
    answers = {"1": "A", "2": "C"}
    attempt = make_attempt(answers)
    questions = [
        make_question(1, "B", "Loops"),
        make_question(2, "C", "Graphs"),
    ]
    session = FakeSession(attempt=attempt, questions=questions)

    topics = _get_last_attempt_wrong_topics(session, user_id=1, course_id=1, limit=5)

    assert topics == ["loops"]


def test_get_last_attempt_wrong_topics_ignores_correct_answers():
    answers = {"1": "B"}
    attempt = make_attempt(answers)
    questions = [
        make_question(1, "B", "Data Structures"),
    ]
    session = FakeSession(attempt=attempt, questions=questions)

    topics = _get_last_attempt_wrong_topics(session, user_id=1, course_id=1, limit=5)

    assert topics == []
