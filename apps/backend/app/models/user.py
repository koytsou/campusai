from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.core.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)

    # role-based access control
    role = Column(String, nullable=False, default="student", index=True)

    # last accessed course
    last_course_id = Column(Integer, ForeignKey("courses.id"), nullable=True)
    last_course = relationship("Course", foreign_keys=[last_course_id])

    # last intent memory
    last_intent = Column(String(32), nullable=True)

    # last entity memory
    last_entity_type = Column(String(32), nullable=True)
    last_entity_id = Column(Integer, nullable=True)

    # NEW: pending clarification memory
    pending_intent = Column(String(32), nullable=True)
    pending_entity_type = Column(String(32), nullable=True)

    # user program
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=True)
    program = relationship("Program", foreign_keys=[program_id])