from sqlalchemy import Column, Integer, String, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.core.base import Base


class Program(Base):
    __tablename__ = "programs"

    id = Column(Integer, primary_key=True, index=True)

    code = Column(String, unique=True, index=True, nullable=False)   # π.χ. CS-BSC
    title = Column(String, nullable=False)                           # π.χ. BSc Computer Science
    description = Column(Text, nullable=True)
    ects_required = Column(Integer, nullable=False, default=240)

    # ✅ ΣΥΝΔΕΣΗ ΜΕ DEPARTMENT
    department_id = Column(
        Integer,
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    department = relationship("Department")