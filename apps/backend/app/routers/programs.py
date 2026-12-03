from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.program import Program
from app.models.course import Course
from app.schemas.program import (
    ProgramCreate,
    ProgramUpdate,
    ProgramOut,
    ProgramDashboardOut,
)

router = APIRouter(prefix="/programs", tags=["programs"])


def _require_admin(user: User):
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin only",
        )


def _require_program_access(user: User, program_id: int):
    """
    Admin -> access to all
    Student -> only access to own program
    """
    if user.role == "admin":
        return

    if user.program_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No program assigned to this user",
        )

    if user.program_id != program_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this program",
        )


@router.post("", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    existing = db.query(Program).filter(Program.code == payload.code).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Program code already exists",
        )

    program = Program(**payload.model_dump())
    db.add(program)
    db.commit()
    db.refresh(program)
    return program


@router.get("", response_model=list[ProgramOut])
def list_programs(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Admin -> όλα
    if user.role == "admin":
        return db.query(Program).order_by(Program.id.asc()).all()

    # Student -> μόνο το δικό του
    if user.program_id is None:
        return []

    program = db.query(Program).filter(Program.id == user.program_id).first()
    if not program:
        return []

    return [program]


@router.get("/{program_id}", response_model=ProgramOut)
def get_program(
    program_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_program_access(user, program_id)

    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Program not found",
        )
    return program


@router.patch("/{program_id}", response_model=ProgramOut)
def update_program(
    program_id: int,
    payload: ProgramUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Program not found",
        )

    data = payload.model_dump(exclude_unset=True)

    if "code" in data:
        existing = (
            db.query(Program)
            .filter(Program.code == data["code"], Program.id != program_id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Program code already exists",
            )

    for key, value in data.items():
        setattr(program, key, value)

    db.commit()
    db.refresh(program)
    return program


@router.delete("/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_program(
    program_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)

    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Program not found",
        )

    has_courses = db.query(Course).filter(Course.program_id == program_id).first()
    if has_courses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete program with existing courses",
        )

    db.delete(program)
    db.commit()
    return None


@router.get("/{program_id}/dashboard", response_model=ProgramDashboardOut)
def program_dashboard(
    program_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_program_access(user, program_id)

    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Program not found",
        )

    courses = (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    semesters: dict[str, list[dict]] = {}
    for course in courses:
        sem_key = str(course.semester)
        semesters.setdefault(sem_key, []).append(
            {
                "id": course.id,
                "code": course.code,
                "title": course.title,
                "ects": course.ects,
            }
        )

    return {
        "program": {
            "id": program.id,
            "code": program.code,
            "title": program.title,
            "ects_required": program.ects_required,
        },
        "semesters": semesters,
    }