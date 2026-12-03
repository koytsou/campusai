from sqlalchemy import Column, Integer, String, Text, DateTime, func, ForeignKey, Boolean
from sqlalchemy.orm import relationship

from app.core.base import Base
from pgvector.sqlalchemy import Vector


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)

    # vector embeddings
    embedding = Column(Vector(384), nullable=True)
    embedding_oa = Column(Vector(1536), nullable=True)

    # σύνδεση με course
    course_id = Column(
        Integer,
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    course = relationship("Course", foreign_keys=[course_id])

    # ingestion / metadata
    extracted_text = Column(Text, nullable=True)
    mime_type = Column(String, nullable=True)
    source_type = Column(String, nullable=True)
    doc_type = Column(String, nullable=True)
    is_syllabus = Column(Boolean, nullable=False, default=False)

    # file metadata
    source_kind = Column(String(16), nullable=False, default="text")
    original_filename = Column(String, nullable=True)
    file_path = Column(Text, nullable=True)
    size_bytes = Column(Integer, nullable=True)



    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)