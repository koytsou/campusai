from pydantic import BaseModel

class EnrollmentCreate(BaseModel):
    course_id: int
    status: str = "enrolled"   # enrolled|passed|failed
    grade: float | None = None


class EnrollmentOut(BaseModel):
    id: int
    user_id: int
    course_id: int
    status: str
    grade: float | None

    class Config:
        from_attributes = True


class ProgressOut(BaseModel):
    user_id: int
    ects_completed: int
    ects_total_program: int
    gpa: float | None
