from pydantic import BaseModel, Field
from typing import List, Optional


class NextCoursesQuery(BaseModel):
    program_id: Optional[int] = None
    top_k: int = Field(20, ge=1, le=200)
    include_enrolled: bool = False  # αν True, δείχνει και ήδη enrolled


class MissingPrereqOut(BaseModel):
    id: int
    code: str
    title: str


class RecommendedCourseOut(BaseModel):
    id: int
    program_id: int
    code: str
    title: str
    semester: int
    ects: int

    eligible: bool
    missing_prereqs: List[MissingPrereqOut] = []
    reasons: List[str] = []  # human-friendly

    # NEW (quiz signals)
    last_quiz_score: Optional[float] = None
    needs_revision: bool = False
    revision_topics: List[str] = []

    # ✅ NEW (prereq revision unlock system)
    revision_blocked_prereqs: List[MissingPrereqOut] = []


class NextCoursesOut(BaseModel):
    program_id: int
    recommended_now: List[RecommendedCourseOut]
    to_unlock: List[RecommendedCourseOut]
    weak_topics: List[str] = []  # από quiz attempts (χαμηλές επιδόσεις)


class WhyOut(BaseModel):
    course_id: int
    course_code: str
    course_title: str
    eligible: bool
    reasons: List[str]
    missing_prereqs: List[MissingPrereqOut]

    # NEW (quiz signals)
    last_quiz_score: Optional[float] = None
    needs_revision: bool = False
    revision_topics: List[str] = []
class SkillScoreOut(BaseModel):
    skill: str
    score: float


class RoleSkillExplainOut(BaseModel):
    skill: str
    student_score: float
    role_weight: float


class CareerRoleOut(BaseModel):
    role_slug: str
    label: str
    description: Optional[str] = None
    score: float
    strengths: List[RoleSkillExplainOut] = []
    moderate: List[RoleSkillExplainOut] = []
    gaps: List[RoleSkillExplainOut] = []


class CareerCourseOut(BaseModel):
    id: int
    code: str
    title: str
    semester: int
    ects: int
    score: float
    matched_skills: List[str] = []
    missing_prereqs: List[MissingPrereqOut] = []


class CareerRecommendationsOut(BaseModel):
    user_id: int
    top_skills: List[SkillScoreOut]
    top_roles: List[CareerRoleOut]
    recommended_courses: List[CareerCourseOut]