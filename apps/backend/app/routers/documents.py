import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.document import Document
from app.models.user import User
from app.schemas.document import (
    DocumentCreate,
    DocumentOut,
    DocumentSearchIn,
    DocumentSearchHit,
)
from app.core.openai_embeddings import embed_text_openai
from app.core.openai_chat import chat_answer, NO_INFO
from app.schemas.document import AITextOut, DocumentAskIn


router = APIRouter(prefix="/documents", tags=["documents"])


def _pick_doc_text(doc: Document) -> str:
    return (getattr(doc, "extracted_text", None) or doc.content or "").strip()


def _build_course_docs_context(
    db: Session,
    course_id: int,
    max_docs: int = 8,
    max_chars_per_doc: int = 2500,
) -> str:
    docs = (
        db.query(Document)
        .filter(Document.course_id == course_id)
        .order_by(Document.is_syllabus.desc(), Document.created_at.desc(), Document.id.desc())
        .limit(max_docs)
        .all()
    )

    blocks = []
    for d in docs:
        body = _pick_doc_text(d)
        if not body:
            continue

        body = body[:max_chars_per_doc]
        blocks.append(f"DOC[{d.id}] {d.title}\n{body}")

    return "\n\n---\n".join(blocks).strip()


def _build_single_doc_context(doc: Document, max_chars: int = 5000) -> str:
    body = _pick_doc_text(doc)
    if not body:
        return ""
    return f"DOC[{doc.id}] {doc.title}\n{body[:max_chars]}"


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    body = (getattr(payload, "extracted_text", None) or payload.content or "").strip()
    text_for_embedding = f"{payload.title}\n\n{body}"

    try:
        vector_oa = embed_text_openai(text_for_embedding)
    except Exception:
        vector_oa = None

    doc = Document(
        title=payload.title,
        content=payload.content,
        extracted_text=getattr(payload, "extracted_text", None),
        mime_type=getattr(payload, "mime_type", None),
        source_type=getattr(payload, "source_type", None),
        source_kind=getattr(payload, "source_kind", None) or "text",
        doc_type=getattr(payload, "doc_type", None),
        is_syllabus=bool(getattr(payload, "is_syllabus", False)),
        original_filename=getattr(payload, "original_filename", None),
        file_path=getattr(payload, "file_path", None),
        size_bytes=getattr(payload, "size_bytes", None),
        preview_file_path=getattr(payload, "preview_file_path", None),
        preview_mime_type=getattr(payload, "preview_mime_type", None),
        embedding_oa=vector_oa,
        course_id=getattr(payload, "course_id", None),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Document).order_by(Document.id.desc()).all()


@router.get("/by-course/{course_id}", response_model=list[DocumentOut])
def list_documents_by_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    docs = (
        db.query(Document)
        .filter(Document.course_id == course_id)
        .order_by(
            Document.is_syllabus.desc(),
            Document.created_at.desc(),
            Document.id.desc(),
        )
        .all()
    )
    return docs


@router.post("/course/{course_id}/summary", response_model=AITextOut)
def summarize_course_documents(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    docs_ctx = _build_course_docs_context(db, course_id)
    if not docs_ctx:
        return AITextOut(text=NO_INFO)

    prompt = (
        "Με βάση ΜΟΝΟ το παρακάτω υλικό μαθήματος, γράψε μία σύντομη και καθαρή περίληψη στα ελληνικά "
        "σε 6-10 προτάσεις. "
        "Πες τι καλύπτει συνολικά το μάθημα, ποιες είναι οι βασικές ενότητες και τι πρέπει να κρατήσει ο φοιτητής."
    )

    text = chat_answer(
        question=prompt,
        context=docs_ctx,
        mode="campus",
    )

    return AITextOut(text=text)


@router.post("/course/{course_id}/study-guide", response_model=AITextOut)
def study_guide_course_documents(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    docs_ctx = _build_course_docs_context(db, course_id)
    if not docs_ctx:
        return AITextOut(text=NO_INFO)

    prompt = (
        "Με βάση ΜΟΝΟ το παρακάτω υλικό μαθήματος, φτιάξε study guide στα ελληνικά. "
        "Η απάντηση να έχει ακριβώς αυτές τις 3 ενότητες:\n"
        "1. Βασικές έννοιες\n"
        "2. Σημαντικά σημεία για διάβασμα\n"
        "3. Πιθανά θέματα ή σημεία που χρειάζονται προσοχή\n"
        "Να είναι πρακτικό, σύντομο και χρήσιμο για φοιτητή."
    )

    text = chat_answer(
        question=prompt,
        context=docs_ctx,
        mode="campus",
    )

    return AITextOut(text=text)


@router.get("/{doc_id}/file")
def get_document_file(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not doc.file_path:
        raise HTTPException(status_code=404, detail="No file available for this document")

    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="Stored file not found on disk")

    media_type = doc.mime_type or "application/octet-stream"
    filename = doc.original_filename or f"document-{doc.id}"

    return FileResponse(
        path=doc.file_path,
        media_type=media_type,
        filename=filename,
    )




@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.post("/{doc_id}/ask", response_model=AITextOut)
def ask_specific_document(
    doc_id: int,
    payload: DocumentAskIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    ctx = _build_single_doc_context(doc)
    if not ctx:
        return AITextOut(text=NO_INFO)

    text = chat_answer(
        question=payload.question,
        context=ctx,
        mode="campus",
    )

    return AITextOut(text=text)


@router.post("/search", response_model=list[DocumentSearchHit])
def search_documents(
    payload: DocumentSearchIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query_vec = embed_text_openai(payload.query)
    distance = Document.embedding_oa.cosine_distance(query_vec)

    q = (
        db.query(Document, distance.label("score"))
        .filter(Document.embedding_oa.isnot(None))
    )

    if payload.course_id is not None:
        q = q.filter(Document.course_id == payload.course_id)

    rows = q.order_by(distance.asc()).limit(payload.top_k).all()

    return [
        DocumentSearchHit(
            id=doc.id,
            title=doc.title,
            content=(doc.extracted_text or doc.content),
            created_at=doc.created_at,
            score=float(score),
            course_id=doc.course_id,
            doc_type=doc.doc_type,
            is_syllabus=doc.is_syllabus,
            original_filename=doc.original_filename,
            size_bytes=doc.size_bytes,
        )
        for doc, score in rows
    ]