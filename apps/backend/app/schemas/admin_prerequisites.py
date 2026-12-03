from pydantic import BaseModel
from app.schemas.course import CourseMini

class AdminPrereqPairOut(BaseModel):
    id: int
    course: CourseMini
    prerequisite: CourseMini

    class Config:
        from_attributes = True