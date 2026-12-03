# app/routers/courses.py
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User

from app.models.program import Program
from app.models.course import Course
from app.models.prerequisite import Prerequisite
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz, QuizAttempt

from app.schemas.course import (
    CourseCreate,
    CourseOut,
    CoursePrereqsDetailsOut,
    CourseDeleteInfoOut,
)

from app.schemas.eligibility import EligibilityOut, MissingPrereqOut

router = APIRouter(prefix="/courses", tags=["courses"])


REVISION_CLEAR_SCORE = 60.0


def _require_admin(user: User):
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin only",
        )


def _is_revision_cleared(db: Session, user_id: int, course_id: int) -> bool:
    last_rev = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id)
        .filter(Quiz.course_id == course_id)
        .filter(Quiz.mode == "revision")
        .order_by(QuizAttempt.id.desc())
        .first()
    )
    if not last_rev:
        return False
    return float(last_rev.score or 0.0) >= REVISION_CLEAR_SCORE


def _last_attempt_scores_for_courses(
    db: Session, user_id: int, course_ids: list[int]
) -> dict[int, float]:
    if not course_ids:
        return {}

    last_attempts = (
        db.query(
            Quiz.course_id.label("course_id"),
            func.max(QuizAttempt.id).label("last_attempt_id"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(
            QuizAttempt.user_id == user_id,
            Quiz.course_id.in_(course_ids),
        )
        .group_by(Quiz.course_id)
        .all()
    )

    course_to_last_attempt_id = {
        row.course_id: row.last_attempt_id for row in last_attempts
    }
    if not course_to_last_attempt_id:
        return {}

    rows = (
        db.query(QuizAttempt.id, QuizAttempt.score)
        .filter(QuizAttempt.id.in_(list(course_to_last_attempt_id.values())))
        .all()
    )
    score_by_attempt_id = {aid: float(score or 0.0) for aid, score in rows}

    out: dict[int, float] = {}
    for cid, aid in course_to_last_attempt_id.items():
        out[cid] = score_by_attempt_id.get(aid, 0.0)

    return out


class CourseUpdate(BaseModel):
    code: str | None = None
    title: str | None = None
    description: str | None = None
    semester: int | None = None
    ects: int | None = None


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    program = db.query(Program).filter(Program.id == payload.program_id).first()
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Program not found",
        )

    existing = (
        db.query(Course)
        .filter(
            Course.program_id == payload.program_id,
            Course.code == payload.code,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Course code already exists in this program",
        )

    course = Course(**payload.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.get("", response_model=list[CourseOut])
def list_courses(
    program_id: int | None = None,
    semester: int | None = None,
    q: str | None = Query(default=None, description="Search in code/title"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Course)

    if program_id is not None:
        query = query.filter(Course.program_id == program_id)

    if semester is not None:
        query = query.filter(Course.semester == semester)

    if q:
        like = f"%{q}%"
        query = query.filter(
            (Course.title.ilike(like)) | (Course.code.ilike(like))
        )

    return query.order_by(Course.semester.asc(), Course.code.asc()).all()


@router.get("/{course_id}", response_model=CourseOut)
def get_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    return course


@router.patch("/{course_id}", response_model=CourseOut)
def update_course(
    course_id: int,
    payload: CourseUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    data = payload.model_dump(exclude_unset=True)

    if "code" in data and data["code"] is not None:
        exists = (
            db.query(Course)
            .filter(
                Course.program_id == course.program_id,
                Course.code == data["code"],
                Course.id != course_id,
            )
            .first()
        )
        if exists:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Course code already exists in this program",
            )

    for key, value in data.items():
        setattr(course, key, value)

    db.commit()
    db.refresh(course)
    return course


@router.get("/{course_id}/prereqs-details", response_model=CoursePrereqsDetailsOut)
def course_prereqs_details(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    prereq_ids_rows = (
        db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    )
    prereq_ids = [row[0] for row in prereq_ids_rows]

    prereq_courses = []
    if prereq_ids:
        prereq_courses = (
            db.query(Course)
            .filter(Course.id.in_(prereq_ids))
            .order_by(Course.code.asc())
            .all()
        )

    return {
        "course": course,
        "prerequisites": prereq_courses,
    }


@router.get("/{course_id}/eligibility", response_model=EligibilityOut)
def course_eligibility(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    prereq_rows = (
        db.query(Prerequisite)
        .filter(Prerequisite.course_id == course_id)
        .all()
    )
    prereq_ids = [p.prereq_course_id for p in prereq_rows]

    passed_ids = set(
        row[0]
        for row in db.query(Enrollment.course_id)
        .filter(
            Enrollment.user_id == user.id,
            Enrollment.status == "passed",
        )
        .all()
    )

    already_passed = course_id in passed_ids

    already_enrolled = (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user.id,
            Enrollment.course_id == course_id,
        )
        .first()
        is not None
    )

    missing_ids = [pid for pid in prereq_ids if pid not in passed_ids]

    missing_prereqs: list[MissingPrereqOut] = []
    if missing_ids:
        missing_courses = db.query(Course).filter(Course.id.in_(missing_ids)).all()
        missing_prereqs = [
            MissingPrereqOut(id=c.id, code=c.code, title=c.title)
            for c in missing_courses
        ]

    revision_blocked_prereqs: list[MissingPrereqOut] = []
    prereq_revision_blocked = False

    if len(missing_ids) == 0 and prereq_ids:
        prereq_last_scores = _last_attempt_scores_for_courses(db, user.id, prereq_ids)
        prereq_courses = db.query(Course).filter(Course.id.in_(prereq_ids)).all()

        for prereq_course in prereq_courses:
            if prereq_course.id in prereq_last_scores:
                last_score = prereq_last_scores[prereq_course.id]
                needs_revision = last_score < REVISION_CLEAR_SCORE

                if needs_revision and (not _is_revision_cleared(db, user.id, prereq_course.id)):
                    revision_blocked_prereqs.append(
                        MissingPrereqOut(
                            id=prereq_course.id,
                            code=prereq_course.code,
                            title=prereq_course.title,
                        )
                    )

        prereq_revision_blocked = len(revision_blocked_prereqs) > 0

    eligible = (
        len(missing_ids) == 0
        and not already_passed
        and not prereq_revision_blocked
    )

    return EligibilityOut(
        course_id=course.id,
        course_code=course.code,
        course_title=course.title,
        eligible=eligible,
        missing_prereqs=missing_prereqs,
        already_passed=already_passed,
        already_enrolled=already_enrolled,
        prereq_revision_blocked=prereq_revision_blocked,
        revision_blocked_prereqs=revision_blocked_prereqs,
    )


@router.get("/{course_id}/delete-info", response_model=CourseDeleteInfoOut)
def course_delete_info(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    dependent_courses = (
        db.query(Course)
        .join(Prerequisite, Prerequisite.course_id == Course.id)
        .filter(Prerequisite.prereq_course_id == course_id)
        .order_by(Course.code.asc())
        .all()
    )

    enrollments_count = (
        db.query(Enrollment)
        .filter(Enrollment.course_id == course_id)
        .count()
    )

    quizzes_count = (
        db.query(Quiz)
        .filter(Quiz.course_id == course_id)
        .count()
    )

    return CourseDeleteInfoOut(
        course_id=course_id,
        blocking_prereq_for_courses=[
            {"id": c.id, "code": c.code, "title": c.title}
            for c in dependent_courses
        ],
        enrollments_count=enrollments_count,
        quizzes_count=quizzes_count,
    )


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: int,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    dependent_courses = (
        db.query(Course)
        .join(Prerequisite, Prerequisite.course_id == Course.id)
        .filter(Prerequisite.prereq_course_id == course_id)
        .all()
    )

    enrollments_count = (
        db.query(Enrollment)
        .filter(Enrollment.course_id == course_id)
        .count()
    )

    quizzes_count = (
        db.query(Quiz)
        .filter(Quiz.course_id == course_id)
        .count()
    )

    has_blockers = (
        len(dependent_courses) > 0
        or enrollments_count > 0
        or quizzes_count > 0
    )

    if has_blockers and not force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Course has dependencies. Use force=true to delete anyway.",
                "blocking_prereq_for_courses": [
                    {"id": c.id, "code": c.code, "title": c.title}
                    for c in dependent_courses
                ],
                "enrollments_count": enrollments_count,
                "quizzes_count": quizzes_count,
            },
        )

    db.delete(course)
    db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)