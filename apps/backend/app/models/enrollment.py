from sqlalchemy import Column, Integer, ForeignKey, Float, String, DateTime, func, UniqueConstraint
from app.core.base import Base

class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)

    # status: enrolled | passed | failed
    status = Column(String, nullable=False, default="enrolled", index=True)

    # grade 0-10 (ή 0-100, όπως θες)
    grade = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course"),
    )
