from __future__ import annotations

import os
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.document import Document
from app.core.openai_embeddings import embed_text_openai


from app.services.materials.extract import extract_text_from_upload, guess_doc_type

router = APIRouter(prefix="/documents", tags=["documents"])

UPLOAD_DIR = os.getenv("DOCUMENT_UPLOAD_DIR", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_document(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    course_id: Optional[int] = Form(None),
    is_syllabus: bool = Form(False),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    # 1) save to disk
    ext = os.path.splitext(file.filename)[1].lower()
    safe_name = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(UPLOAD_DIR, safe_name)

    try:
        with open(path, "wb") as f:
            f.write(file.file.read())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File save failed: {e}")

    # 2) extract text
    mime = file.content_type or "application/octet-stream"
    doc_type = guess_doc_type(file.filename, mime)

    try:
        extracted = extract_text_from_upload(path, doc_type=doc_type)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Text extraction failed: {e}")

    # 3) embedding from extracted text (fallback to filename)
    final_title = title or file.filename
    body = (extracted or "").strip()
    if not body:
        body = f"(empty extraction) filename={file.filename}"

    text_for_embedding = f"{final_title}\n\n{body[:12000]}"  # κόφτης για safety

    try:
        vec = embed_text_openai(text_for_embedding)
    except Exception:
        vec = None

    doc = Document(
        title=final_title,
        content="",
        extracted_text=extracted,
        mime_type=mime,
        doc_type=doc_type,
        source_type="upload",
        source_kind=doc_type or "file",
        is_syllabus=bool(is_syllabus),
        course_id=course_id,
        embedding_oa=vec,
        original_filename=file.filename,
        file_path=path,
        size_bytes=os.path.getsize(path) if os.path.exists(path) else None,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {"id": doc.id, "title": doc.title, "course_id": doc.course_id, "doc_type": doc.doc_type}