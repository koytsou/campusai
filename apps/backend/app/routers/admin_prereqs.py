from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.roles import require_role

from app.models.course import Course
from app.models.prerequisite import Prerequisite
from app.schemas.prerequisite import PrerequisiteCreate, PrerequisiteOut

router = APIRouter(prefix="/admin", tags=["admin-prerequisites"])


@router.get("/programs/{program_id}/prerequisites")
def list_program_prereqs(
    program_id: int,
    db: Session = Depends(get_db),
    admin=Depends(require_role("admin")),
):
    # Courses του program
    course_ids = [
        r[0]
        for r in db.query(Course.id).filter(Course.program_id == program_id).all()
    ]
    if not course_ids:
        return {"program_id": program_id, "pairs": []}

    pairs = (
        db.query(Prerequisite)
        .filter(Prerequisite.course_id.in_(course_ids))
        .order_by(Prerequisite.course_id.asc(), Prerequisite.prereq_course_id.asc())
        .all()
    )

    return {
        "program_id": program_id,
        "pairs": [
            {"course_id": p.course_id, "prereq_course_id": p.prereq_course_id}
            for p in pairs
        ],
    }


@router.post(
    "/prerequisites",
    response_model=PrerequisiteOut,
    status_code=status.HTTP_201_CREATED,
)
def add_prereq(
    payload: PrerequisiteCreate,
    db: Session = Depends(get_db),
    admin=Depends(require_role("admin")),
):
    if payload.course_id == payload.prereq_course_id:
        raise HTTPException(
            status_code=400,
            detail="course_id cannot equal prereq_course_id",
        )

    course = db.query(Course).filter(Course.id == payload.course_id).first()
    prereq = db.query(Course).filter(Course.id == payload.prereq_course_id).first()
    if not course or not prereq:
        raise HTTPException(status_code=404, detail="Course not found")

    # Πολύ χρήσιμο: same program
    if course.program_id != prereq.program_id:
        raise HTTPException(
            status_code=400,
            detail="Prerequisite must be in the same program",
        )

    exists = (
        db.query(Prerequisite)
        .filter(
            Prerequisite.course_id == payload.course_id,
            Prerequisite.prereq_course_id == payload.prereq_course_id,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=409, detail="Prerequisite already exists")

    row = Prerequisite(
        course_id=payload.course_id,
        prereq_course_id=payload.prereq_course_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return row


@router.delete("/prerequisites", status_code=status.HTTP_204_NO_CONTENT)
def delete_prereq(
    course_id: int = Query(...),
    prereq_course_id: int = Query(...),
    db: Session = Depends(get_db),
    admin=Depends(require_role("admin")),
):
    row = (
        db.query(Prerequisite)
        .filter(
            Prerequisite.course_id == course_id,
            Prerequisite.prereq_course_id == prereq_course_id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Prerequisite not found")

    db.delete(row)
    db.commit()
    return