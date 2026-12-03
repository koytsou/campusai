from pydantic import BaseModel


class MissingPrereqOut(BaseModel):
    id: int
    code: str
    title: str


class EligibilityOut(BaseModel):
    course_id: int
    course_code: str
    course_title: str
    eligible: bool
    missing_prereqs: list[MissingPrereqOut]

    # nice-to-have για πτυχιακή
    already_passed: bool = False
    already_enrolled: bool = False

    # ✅ NEW
    prereq_revision_blocked: bool = False
    revision_blocked_prereqs: list[MissingPrereqOut] = []
