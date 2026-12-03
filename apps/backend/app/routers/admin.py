from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.roles import require_role
from app.core.db_session import get_db
from app.models.user import User
from app.models.refresh_token import RefreshToken

from app.models.program import Program
from app.schemas.program import ProgramCreate, ProgramOut, ProgramUpdate

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.schemas.admin import (
    SetRoleIn,
    AdminEnrollmentOut,
    AdminEnrollmentUpsertIn,
)
from app.schemas.admin import SetRoleIn, SetUserProgramIn

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
def admin_dashboard(admin: User = Depends(require_role("admin"))):
    return {
        "message": "Welcome admin",
        "admin_id": admin.id,
        "email": admin.email,
        "role": admin.role,
    }


@router.get("/common")
def common_area(user: User = Depends(require_role("student", "admin"))):
    return {
        "message": "Accessible by students & admins",
        "user_id": user.id,
        "email": user.email,
        "role": user.role,
    }


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "role": u.role,
            "program_id": u.program_id,
        }
        for u in users
    ]

@router.patch("/users/{user_id}/role")
def set_user_role(
    user_id: int,
    payload: SetRoleIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    if payload.role not in ("student", "admin"):
        raise HTTPException(status_code=400, detail="role must be 'student' or 'admin'")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = payload.role
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "program_id": user.program_id,
    }

@router.patch("/users/{user_id}/program")
def set_user_program(
    user_id: int,
    payload: SetUserProgramIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.program_id is None:
        user.program_id = None
        db.commit()
        db.refresh(user)
        return {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "program_id": user.program_id,
        }

    program = db.query(Program).filter(Program.id == payload.program_id).first()
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")

    user.program_id = program.id
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "program_id": user.program_id,
    }

@router.post("/users/{user_id}/revoke-sessions")
def revoke_sessions(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    # revoke ALL refresh tokens for that user => force logout everywhere
    q = db.query(RefreshToken).filter(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked == False,
    )
    count = q.count()
    q.update({"revoked": True})
    db.commit()

    return {"revoked_refresh_tokens": count}


# -----------------------------
# Programs (admin endpoints)
# -----------------------------

@router.get("/programs", response_model=list[ProgramOut])
def admin_list_programs(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    return db.query(Program).order_by(Program.id.asc()).all()


@router.post("/programs", response_model=ProgramOut, status_code=201)
def admin_create_program(
    payload: ProgramCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    p = Program(**payload.model_dump())
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Program code already exists")

    db.refresh(p)
    return p


@router.patch("/programs/{program_id}", response_model=ProgramOut)
def admin_update_program(
    program_id: int,
    payload: ProgramUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    p = db.query(Program).filter(Program.id == program_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Program code already exists")

    db.refresh(p)
    return p


@router.delete("/programs/{program_id}", status_code=204)
def admin_delete_program(
    program_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    p = db.query(Program).filter(Program.id == program_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Program not found")

    db.delete(p)
    db.commit()
    return

@router.get("/users/{user_id}/enrollments", response_model=list[AdminEnrollmentOut])
def admin_list_user_enrollments(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    rows = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(Enrollment.user_id == user_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    return [
        AdminEnrollmentOut(
            user_id=enr.user_id,
            course_id=enr.course_id,
            course_code=course.code,
            course_title=course.title,
            status=enr.status,
            grade=enr.grade,
        )
        for enr, course in rows
    ]

@router.put("/users/{user_id}/enrollments/{course_id}", response_model=AdminEnrollmentOut)
def admin_upsert_user_enrollment(
    user_id: int,
    course_id: int,
    payload: AdminEnrollmentUpsertIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    if payload.status not in ("enrolled", "in_progress", "passed", "failed"):
        raise HTTPException(
            status_code=400,
            detail="status must be one of: enrolled, in_progress, passed, failed",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    enr = (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.course_id == course_id,
        )
        .first()
    )

    if enr is None:
        enr = Enrollment(
            user_id=user_id,
            course_id=course_id,
            status=payload.status,
            grade=payload.grade,
        )
        db.add(enr)
    else:
        enr.status = payload.status
        enr.grade = payload.grade

    db.commit()
    db.refresh(enr)

    return AdminEnrollmentOut(
        user_id=enr.user_id,
        course_id=enr.course_id,
        course_code=course.code,
        course_title=course.title,
        status=enr.status,
        grade=enr.grade,
    )
@router.delete("/users/{user_id}/enrollments/{course_id}", status_code=204)
def admin_delete_user_enrollment(
    user_id: int,
    course_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin")),
):
    enr = (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.course_id == course_id,
        )
        .first()
    )
    if not enr:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    db.delete(enr)
    db.commit()
    return