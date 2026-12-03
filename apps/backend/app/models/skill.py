from sqlalchemy import Column, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from app.core.base import Base

class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("slug", name="uq_skills_slug"),)

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)          
    slug = Column(String, nullable=False, index=True)
    category = Column(String, nullable=True)
    aliases = Column(JSONB, nullable=False, default=list)
    description = Column(Text, nullable=True)