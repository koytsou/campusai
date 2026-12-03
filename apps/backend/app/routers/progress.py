from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.schemas.enrollment import EnrollmentCreate, EnrollmentOut, ProgressOut

router = APIRouter(prefix="/progress", tags=["progress"])

PASSING_GRADE = 5.0  # άλλαξε αν θες


@router.post(
    "/enrollments",
    response_model=EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_or_update_enrollment(
    payload: EnrollmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    enr = (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user.id,
            Enrollment.course_id == payload.course_id,
        )
        .first()
    )

    if enr:
        enr.status = payload.status
        enr.grade = payload.grade
    else:
        enr = Enrollment(
            user_id=user.id,
            course_id=payload.course_id,
            status=payload.status,
            grade=payload.grade,
        )
        db.add(enr)

    db.commit()
    db.refresh(enr)
    return enr


# ✅ ΒΗΜΑ 24 — GET /progress/enrollments
@router.get("/enrollments", response_model=List[EnrollmentOut])
def list_my_enrollments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Enrollment).filter(Enrollment.user_id == user.id).all()


@router.get("", response_model=ProgressOut)
def my_progress(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    program_id = user.program_id
    if not program_id:
        raise HTTPException(status_code=400, detail="User has no program")

    # Όλα τα courses του προγράμματος του χρήστη
    program_courses = (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .all()
    )

    ects_total_program = sum((c.ects or 0) for c in program_courses)

    # Passed enrollments μόνο για courses του ίδιου προγράμματος
    passed = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(
            Enrollment.user_id == user.id,
            Enrollment.status == "passed",
            Course.program_id == program_id,
        )
        .all()
    )

    ects_completed = sum((course.ects or 0) for _, course in passed)

    # GPA weighted με ECTS μόνο για passed courses του ίδιου προγράμματος
    total_weight = 0.0
    total_ects_for_gpa = 0.0

    for enr, course in passed:
        if enr.grade is None:
            continue
        ects = float(course.ects or 0)
        if ects <= 0:
            continue
        total_weight += float(enr.grade) * ects
        total_ects_for_gpa += ects

    gpa = round(total_weight / total_ects_for_gpa, 2) if total_ects_for_gpa > 0 else None

    return ProgressOut(
        user_id=user.id,
        ects_completed=ects_completed,
        ects_total_program=ects_total_program,
        gpa=gpa,
    )