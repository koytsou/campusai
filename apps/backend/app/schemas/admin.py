from pydantic import BaseModel
from typing import Optional


class SetRoleIn(BaseModel):
    role: str  # "student" or "admin"


class AdminEnrollmentOut(BaseModel):
    user_id: int
    course_id: int
    course_code: str
    course_title: str
    status: str
    grade: Optional[float] = None

    class Config:
        from_attributes = True


class AdminEnrollmentUpsertIn(BaseModel):
    status: str  # enrolled | in_progress | passed | failed
    grade: Optional[float] = None
    
class SetUserProgramIn(BaseModel):
    program_id: Optional[int] = None    