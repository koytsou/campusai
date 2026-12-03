# app/services/chat/rag.py
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.course import Course
from app.models.program import Program
from app.core.openai_embeddings import embed_text_openai


def make_snippet(text: str, max_len: int = 260) -> str:
    text = (text or "").strip().replace("\n", " ")
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + "…"


def rag_search(
    db: Session,
    question: str,
    top_k: int,
    course_id: Optional[int] = None,
    program_id: Optional[int] = None,
    department_id: Optional[int] = None,
) -> Tuple[list[tuple[Document, float]], str]:
    q = (question or "").strip()
    if not q:
        return [], ""

    qvec = embed_text_openai(q)
    if not qvec:
        return [], ""

    distance = Document.embedding_oa.cosine_distance(qvec)

    qy = (
        db.query(Document, distance.label("score"))
        .filter(Document.embedding_oa.isnot(None))
    )

    # 1. Αν έχει δοθεί course_id, ψάξε μόνο εκεί
    if course_id is not None:
        qy = qy.filter(Document.course_id == course_id)

    # 2. Αλλιώς, αν έχει δοθεί program_id, ψάξε μόνο στα docs μαθημάτων του program
    elif program_id is not None:
        qy = (
            qy.join(Course, Course.id == Document.course_id)
            .filter(Course.program_id == program_id)
        )

    # 3. Αλλιώς, αν έχει δοθεί department_id, ψάξε μόνο στα docs μαθημάτων του department
    elif department_id is not None:
        qy = (
            qy.join(Course, Course.id == Document.course_id)
            .join(Program, Program.id == Course.program_id)
            .filter(Program.department_id == department_id)
        )

    rows = qy.order_by(distance.asc()).limit(top_k).all()

    docs = [r[0] for r in rows]
    ctx = build_documents_context(docs) if docs else ""
    scored = [(r[0], float(r[1])) for r in rows]
    return scored, ctx


def build_documents_context(docs: List[Document], max_chars: int = 6000) -> str:
    parts = []
    total = 0

    for d in docs:
        body = (d.extracted_text or d.content or "").strip()
        if not body:
            continue

        chunk = f"DOC[{d.id}] {d.title}\n{body}\n"
        if total + len(chunk) > max_chars:
            break

        parts.append(chunk)
        total += len(chunk)

    return "\n---\n".join(parts)