from sqlalchemy import Column, Integer, String, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.core.base import Base

class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("program_id", "code", name="uq_course_program_code"),
    )

    id = Column(Integer, primary_key=True, index=True)

    program_id = Column(Integer, ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String, nullable=False, index=True)      # π.χ. CS101
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    semester = Column(Integer, nullable=False, index=True) # 1..8
    ects = Column(Integer, nullable=False)

    program = relationship("Program", backref="courses")
