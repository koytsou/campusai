import pytest

from app.services.chat.rag import rag_search


class DummyCondition:
    def __init__(self, name):
        self.name = name


class DummyColumn:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return DummyCondition(f"{self.name}=={other}")


class DummyDistance:
    def __init__(self):
        self.labels = []

    def label(self, name):
        self.labels.append(name)
        return self

    def asc(self):
        return self


class DummyEmbedding:
    def cosine_distance(self, _):
        return DummyDistance()

    def isnot(self, value):
        return DummyCondition(f"embedding_isnot_{value}")


class DummyDocument:
    embedding_oa = DummyEmbedding()
    course_id = DummyColumn("document_course_id")


class DummyCourse:
    id = DummyColumn("course_id")
    program_id = DummyColumn("course_program_id")


class DummyProgram:
    id = DummyColumn("program_id")


class DummyQuery:
    def __init__(self, rows):
        self.rows = rows

    def filter(self, *args, **kwargs):
        return self

    def join(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def limit(self, *_):
        return self

    def all(self):
        return self.rows


class DummySession:
    def __init__(self, rows):
        self.rows = rows

    def query(self, *args, **kwargs):
        return DummyQuery(self.rows)


class DummyDocInstance:
    def __init__(self, doc_id, course_id=None):
        self.id = doc_id
        self.course_id = course_id
        self.extracted_text = ""
        self.content = "content"
        self.title = f"Doc {doc_id}"


@pytest.fixture
def dummy_rows():
    doc = DummyDocInstance(1)
    return [(doc, 0.1)]


def test_rag_search_returns_empty_when_question_blank(dummy_rows, monkeypatch):
    session = DummySession(dummy_rows)

    monkeypatch.setattr("app.services.chat.rag.embed_text_openai", lambda q: [])

    docs, ctx = rag_search(session, question="   ", top_k=5)
    assert docs == []
    assert ctx == ""


def test_rag_search_filters_by_course_id(dummy_rows, monkeypatch):
    captured_filters = {"count": 0}

    def fake_filter(self, *args, **kwargs):
        captured_filters["count"] += 1
        return self

    monkeypatch.setattr("app.services.chat.rag.embed_text_openai", lambda q: [0.1])
    monkeypatch.setattr("app.services.chat.rag.Document", DummyDocument)
    monkeypatch.setattr("app.services.chat.rag.Course", DummyCourse)
    monkeypatch.setattr(DummyQuery, "filter", fake_filter)

    session = DummySession(dummy_rows)
    rag_search(session, question="hello", top_k=5, course_id=10)

    assert captured_filters["count"] >= 1


def test_rag_search_filters_by_program_id(dummy_rows, monkeypatch):
    captured = {"joins": 0}

    def fake_join(self, *args, **kwargs):
        captured["joins"] += 1
        return self

    monkeypatch.setattr("app.services.chat.rag.embed_text_openai", lambda q: [0.1])
    monkeypatch.setattr("app.services.chat.rag.Document", DummyDocument)
    monkeypatch.setattr("app.services.chat.rag.Course", DummyCourse)
    monkeypatch.setattr("app.services.chat.rag.Program", DummyProgram)
    monkeypatch.setattr(DummyQuery, "join", fake_join)

    session = DummySession(dummy_rows)
    rag_search(session, question="hello", top_k=5, program_id=7)

    assert captured["joins"] >= 1
