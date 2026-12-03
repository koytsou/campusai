from sqlalchemy import Column, Integer, ForeignKey, Float, String, UniqueConstraint
from app.core.base import Base

class CourseSkill(Base):
    __tablename__ = "course_skills"
    __table_args__ = (
        UniqueConstraint("course_id", "skill_id", name="uq_course_skills_course_id_skill_id"),
    )

    id = Column(Integer, primary_key=True, index=True)

    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True)

    weight = Column(Float, nullable=False, default=0.2)
    level = Column(String, nullable=True)