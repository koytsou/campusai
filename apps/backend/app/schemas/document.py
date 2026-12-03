from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    title: str
    content: str
    course_id: Optional[int] = None

    # ingestion / metadata
    extracted_text: Optional[str] = None
    mime_type: Optional[str] = None
    source_type: Optional[str] = None
    source_kind: Optional[str] = None
    doc_type: Optional[str] = None
    is_syllabus: Optional[bool] = False

    # file metadata
    original_filename: Optional[str] = None
    size_bytes: Optional[int] = None


class DocumentOut(BaseModel):
    id: int
    title: str
    content: str
    created_at: datetime
    course_id: Optional[int] = None

    extracted_text: Optional[str] = None
    mime_type: Optional[str] = None
    source_type: Optional[str] = None
    source_kind: Optional[str] = None
    doc_type: Optional[str] = None
    is_syllabus: bool = False

    original_filename: Optional[str] = None
    size_bytes: Optional[int] = None

   

    class Config:
        from_attributes = True


class DocumentSearchIn(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=50)
    course_id: Optional[int] = None


class DocumentSearchHit(BaseModel):
    id: int
    title: str
    content: str
    created_at: datetime
    score: float

    course_id: Optional[int] = None
    doc_type: Optional[str] = None
    is_syllabus: bool = False
    original_filename: Optional[str] = None
    size_bytes: Optional[int] = None

    class Config:
        from_attributes = True


class DocumentAskIn(BaseModel):
    question: str = Field(..., min_length=1)


class AITextOut(BaseModel):
    text: str