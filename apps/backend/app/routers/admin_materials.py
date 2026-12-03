from __future__ import annotations
from pathlib import Path
import os
import shutil
import mimetypes
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.course import Course
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.core.openai_embeddings import embed_text_openai

from app.services.materials.extract import (
    extract_text_from_pdf,
    extract_text_from_pptx,
    extract_text_from_txt,
)
from app.services.materials.chunking import chunk_text

router = APIRouter(prefix="/admin", tags=["admin-materials"])

STORAGE_ROOT = Path("storage/materials")


class AdminMaterialUpdateIn(BaseModel):
    title: Optional[str] = None


def _require_admin(user: User):
    if getattr(user, "role", None) != "admin":
        raise HTTPException(status_code=403, detail="Admin only")


@router.post("/courses/{course_id}/materials/upload")
def upload_course_material(
    course_id: int,
    title: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    filename = file.filename or "upload"
    ext = (Path(filename).suffix or "").lower()

    if ext not in {".pdf", ".pptx", ".txt"}:
        raise HTTPException(
            status_code=400,
            detail="Only .pdf, .pptx, .txt supported",
        )

    source_kind = "pdf" if ext == ".pdf" else ("pptx" if ext == ".pptx" else "text")
    mime = (
        file.content_type
        or mimetypes.guess_type(filename)[0]
        or "application/octet-stream"
    )

    course_dir = STORAGE_ROOT / f"course_{course_id}"
    course_dir.mkdir(parents=True, exist_ok=True)

    safe_name = filename.replace("/", "_").replace("\\", "_")
    target_path = course_dir / safe_name

    if target_path.exists():
        target_path = course_dir / f"{target_path.stem}_{os.urandom(4).hex()}{target_path.suffix}"

    with target_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    size_bytes = target_path.stat().st_size

    if source_kind == "pdf":
        extracted = extract_text_from_pdf(target_path)
    elif source_kind == "pptx":
        extracted = extract_text_from_pptx(target_path)
    else:
        extracted = extract_text_from_txt(target_path)

    if not extracted.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not extract any text from file",
        )

    # IMPORTANT:
    # Βάζουμε embedding και στο ίδιο το Document για να δουλεύει το current RAG.
    doc_embedding = None
    try:
        doc_embedding = embed_text_openai(f"{title.strip()}\n\n{extracted[:12000]}")
    except Exception:
        doc_embedding = None

    doc = Document(
        title=title.strip(),
        content=extracted,
        extracted_text=extracted,
        course_id=course_id,
        source_kind=source_kind,
        mime_type=mime,
        original_filename=filename,
        file_path=str(target_path),
        size_bytes=int(size_bytes),
        embedding_oa=doc_embedding,
    )
    db.add(doc)
    db.flush()  # get doc.id

    chunks = chunk_text(extracted, max_chars=900, overlap=120)
    if not chunks:
        raise HTTPException(status_code=400, detail="Chunking produced no chunks")

    for idx, ch in enumerate(chunks):
        vec = None
        try:
            vec = embed_text_openai(f"{doc.title}\n\n{ch}")
        except Exception:
            vec = None

        db.add(
            DocumentChunk(
                document_id=doc.id,
                course_id=course_id,
                chunk_index=idx,
                content=ch,
                embedding_oa=vec,
            )
        )

    db.commit()
    return {
        "ok": True,
        "document_id": doc.id,
        "chunks": len(chunks),
        "file_path": doc.file_path,
    }


@router.get("/courses/{course_id}/materials")
def list_course_materials(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    docs = (
        db.query(Document)
        .filter(Document.course_id == course_id)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .all()
    )

    return [
        {
            "id": d.id,
            "title": d.title,
            "course_id": d.course_id,
            "mime_type": d.mime_type,
            "source_kind": d.source_kind,
            "original_filename": d.original_filename,
            "file_path": d.file_path,
            "size_bytes": d.size_bytes,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.delete("/materials/{doc_id}", status_code=204)
def delete_material(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).delete()

    if doc.file_path and os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except Exception:
            pass

    db.delete(doc)
    db.commit()
    return


@router.get("/materials/{doc_id}/file")
def admin_open_material_file(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not doc.file_path or not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="Stored file not found")

    return FileResponse(
        path=doc.file_path,
        media_type=doc.mime_type or "application/octet-stream",
        filename=doc.original_filename or f"document-{doc.id}",
    )


@router.patch("/materials/{doc_id}")
def update_material(
    doc_id: int,
    payload: AdminMaterialUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if payload.title is not None:
        doc.title = payload.title.strip()

    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "title": doc.title,
        "course_id": doc.course_id,
        "mime_type": doc.mime_type,
        "source_kind": doc.source_kind,
        "original_filename": doc.original_filename,
        "file_path": doc.file_path,
        "size_bytes": doc.size_bytes,
        "created_at": doc.created_at,
    }