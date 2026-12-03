from pydantic import BaseModel


class ProgramCreate(BaseModel):
    code: str
    title: str
    description: str | None = None
    ects_required: int = 240
    department_id: int | None = None


class ProgramUpdate(BaseModel):
    code: str | None = None
    title: str | None = None
    description: str | None = None
    ects_required: int | None = None
    department_id: int | None = None


class ProgramOut(BaseModel):
    id: int
    code: str
    title: str
    description: str | None = None
    ects_required: int
    department_id: int | None = None

    class Config:
        from_attributes = True


class ProgramDashboardCourseOut(BaseModel):
    id: int
    code: str
    title: str
    ects: int

    class Config:
        from_attributes = True


class ProgramDashboardProgramOut(BaseModel):
    id: int
    code: str
    title: str
    ects_required: int

    class Config:
        from_attributes = True


class ProgramDashboardOut(BaseModel):
    program: ProgramDashboardProgramOut
    semesters: dict[str, list[ProgramDashboardCourseOut]]