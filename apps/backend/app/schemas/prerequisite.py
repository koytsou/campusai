from pydantic import BaseModel

class PrerequisiteCreate(BaseModel):
    course_id: int
    prereq_course_id: int

class PrerequisiteOut(BaseModel):
    id: int
    course_id: int
    prereq_course_id: int

    class Config:
        from_attributes = True
