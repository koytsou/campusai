import pytest

from app.services.materials.chunking import chunk_text


def test_chunk_text_splits_long_text():
    text = "\n\n".join(["Paragraph " + str(i) + " " + ("x" * 400) for i in range(5)])

    chunks = chunk_text(text, max_chars=300, overlap=50)

    assert len(chunks) > 1
    # κάθε chunk πρέπει να είναι μικρότερο ή ίσο με max_chars μετά τα trims
    assert all(len(chunk) <= 300 for chunk in chunks)


def test_chunk_text_keeps_overlap_between_windows():
    base = "abcdefghijklmnopqrstuvwxyz" * 5  # 130 chars
    text = base * 3

    overlap = 20
    chunks = chunk_text(text, max_chars=80, overlap=overlap)

    assert len(chunks) >= 2
    first, second = chunks[0], chunks[1]
    assert first[-overlap:] == second[:overlap]


@pytest.mark.parametrize("payload", ["single paragraph", "multi\n\nparagraphs", "   spaced   text   "])
def test_chunk_text_returns_non_empty_chunks(payload):
    chunks = chunk_text(payload, max_chars=50)
    assert len(chunks) >= 1
    assert all(chunk for chunk in chunks)
