from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, aliased

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.models.user import User

from app.models.course import Course
from app.models.program import Program  # optional (κρατήθηκε όπως το έχεις)
from app.models.prerequisite import Prerequisite

from app.schemas.prerequisite import PrerequisiteCreate, PrerequisiteOut
from app.schemas.admin_prerequisites import AdminPrereqPairOut
from app.schemas.course import CourseMini

router = APIRouter(prefix="/prerequisites", tags=["prerequisites"])


def _build_adj_for_program(db: Session, program_id: int) -> dict[int, list[int]]:
    """
    adjacency: prereq_course_id -> [course_id, ...]
    Δηλ. αν course A έχει prereq B, τότε edge: B -> A
    """
    rows = (
        db.query(Prerequisite.course_id, Prerequisite.prereq_course_id)
        .join(Course, Course.id == Prerequisite.course_id)
        .filter(Course.program_id == program_id)
        .all()
    )

    adj: dict[int, list[int]] = defaultdict(list)
    for course_id, prereq_id in rows:
        adj[prereq_id].append(course_id)
    return adj


def _has_path(adj: dict[int, list[int]], start: int, target: int) -> bool:
    """BFS: υπάρχει path start -> ... -> target;"""
    if start == target:
        return True

    q = deque([start])
    seen = {start}

    while q:
        node = q.popleft()
        for nxt in adj.get(node, []):
            if nxt == target:
                return True
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)

    return False


@router.post("", response_model=PrerequisiteOut, status_code=status.HTTP_201_CREATED)
def add_prerequisite(
    payload: PrerequisiteCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    if payload.course_id == payload.prereq_course_id:
        raise HTTPException(
            status_code=400, detail="Course cannot be prerequisite of itself"
        )

    c1 = db.query(Course).filter(Course.id == payload.course_id).first()
    c2 = db.query(Course).filter(Course.id == payload.prereq_course_id).first()
    if not c1 or not c2:
        raise HTTPException(
            status_code=404, detail="Course or prerequisite course not found"
        )

    # same program rule (προαιρετικό αλλά σωστό)
    if c1.program_id != c2.program_id:
        raise HTTPException(
            status_code=400, detail="Prerequisite must belong to same program"
        )

    existing = (
        db.query(Prerequisite)
        .filter(
            Prerequisite.course_id == payload.course_id,
            Prerequisite.prereq_course_id == payload.prereq_course_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Prerequisite already exists")

    pr = Prerequisite(**payload.model_dump())
    db.add(pr)
    db.commit()
    db.refresh(pr)
    return pr


@router.get("/for-course/{course_id}", response_model=list[PrerequisiteOut])
def list_prereqs_for_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(Prerequisite)
        .filter(Prerequisite.course_id == course_id)
        .order_by(Prerequisite.id.asc())
        .all()
    )


@router.get("/for-program/{program_id}", response_model=list[AdminPrereqPairOut])
def list_prereqs_for_program(
    program_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    prog = db.query(Program).filter(Program.id == program_id).first()
    if not prog:
        raise HTTPException(status_code=404, detail="Program not found")

    C = aliased(Course)
    P = aliased(Course)

    rows = (
        db.query(Prerequisite, C, P)
        .join(C, C.id == Prerequisite.course_id)
        .join(P, P.id == Prerequisite.prereq_course_id)
        .filter(C.program_id == program_id)
        .order_by(C.code.asc(), P.code.asc())
        .all()
    )

    out: list[AdminPrereqPairOut] = []
    for pr, course, prereq in rows:
        out.append(
            AdminPrereqPairOut(
                id=pr.id,
                course=CourseMini.model_validate(course),
                prerequisite=CourseMini.model_validate(prereq),
            )
        )
    return out


@router.delete("/{prereq_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prerequisite(
    prereq_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    pr = db.query(Prerequisite).filter(Prerequisite.id == prereq_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="Prerequisite not found")

    db.delete(pr)
    db.commit()
    return


# -------------------------------------------------------------------
# NEW ENDPOINTS (added at the end, κάτω από τα υπάρχοντα)
# -------------------------------------------------------------------

# ΣΗΜΑΝΤΙΚΟ: άλλαξα path για να μη συγκρούεται με το ήδη υπάρχον
# GET /for-program/{program_id} που επιστρέφει AdminPrereqPairOut.
@router.get("/for-program/{program_id}/pairs", response_model=list[PrerequisiteOut])
def list_prereqs_for_program_pairs(
    program_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # student/admin ok (ή κάντο admin only αν προτιμάς)
    # if user.role != "admin":
    #     raise HTTPException(status_code=403, detail="Admin only")

    rows = (
        db.query(Prerequisite)
        .join(Course, Course.id == Prerequisite.course_id)
        .filter(Course.program_id == program_id)
        .order_by(Prerequisite.course_id.asc(), Prerequisite.prereq_course_id.asc())
        .all()
    )
    return rows


@router.delete("/{course_id}/{prereq_course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prerequisite_pair(
    course_id: int,
    prereq_course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    pr = (
        db.query(Prerequisite)
        .filter(
            Prerequisite.course_id == course_id,
            Prerequisite.prereq_course_id == prereq_course_id,
        )
        .first()
    )
    if not pr:
        raise HTTPException(status_code=404, detail="Prerequisite not found")

    db.delete(pr)
    db.commit()
    return