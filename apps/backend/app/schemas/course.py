from pydantic import BaseModel

class CourseCreate(BaseModel):
    program_id: int
    code: str
    title: str
    description: str | None = None
    semester: int
    ects: int


class CourseOut(BaseModel):
    id: int
    program_id: int
    code: str
    title: str
    description: str | None
    semester: int
    ects: int

    class Config:
        from_attributes = True


class CourseMini(BaseModel):
    id: int
    code: str
    title: str
    ects: int | None = None

    class Config:
        from_attributes = True


class CoursePrereqsDetailsOut(BaseModel):
    course: CourseMini
    prerequisites: list[CourseMini]

class CourseDeleteInfoOut(BaseModel):
    course_id: int
    blocking_prereq_for_courses: list[dict]  
    enrollments_count: int
    quizzes_count: int