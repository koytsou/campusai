from __future__ import annotations

from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.db_session import get_db

from app.models.course import Course
from app.models.course_skill import CourseSkill
from app.models.enrollment import Enrollment
from app.models.prerequisite import Prerequisite
from app.models.quiz import Quiz, QuizAttempt, QuizQuestion
from app.models.skill import Skill
from app.models.user import User

from app.services.career.profile import build_student_skill_profile
from app.services.career.align import rank_roles_for_student
from app.services.career.roles import get_roles_for_user_department

from app.schemas.recommendations import (
    NextCoursesOut,
    RecommendedCourseOut,
    MissingPrereqOut,
    WhyOut,
    CareerRecommendationsOut,
    CareerRoleOut,
    CareerCourseOut,
    SkillScoreOut,
)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])

PASSED = "passed"
BLOCKED_STATUSES = {"passed", "enrolled", "in_progress"}


# -------------------------
# Helpers
# -------------------------

def _pick_program_id(
    db: Session,
    user: User,
    given_program_id: Optional[int],
) -> int:
    if given_program_id is not None:
        return given_program_id

    if user.program_id is not None:
        return user.program_id

    rows = (
        db.query(Course.program_id)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .filter(Enrollment.user_id == user.id)
        .distinct()
        .all()
    )

    program_ids = [r[0] for r in rows if r[0] is not None]

    if not program_ids:
        raise HTTPException(
            status_code=400,
            detail="No program_id found for user.",
        )

    return program_ids[0]


def _get_user_course_status_ids(db: Session, user_id: int) -> dict[str, set[int]]:
    rows = (
        db.query(Enrollment.course_id, Enrollment.status)
        .filter(Enrollment.user_id == user_id)
        .all()
    )
    by_status: dict[str, set[int]] = {}
    for cid, st in rows:
        by_status.setdefault(st, set()).add(cid)
    return by_status


def _get_prereq_map(db: Session, course_ids: list[int]) -> dict[int, set[int]]:
    rows = (
        db.query(Prerequisite.course_id, Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id.in_(course_ids))
        .all()
    )
    m: dict[int, set[int]] = {}
    for course_id, prereq_id in rows:
        m.setdefault(course_id, set()).add(prereq_id)
    return m


def _get_courses_by_ids(db: Session, ids: set[int]) -> dict[int, Course]:
    if not ids:
        return {}
    rows = db.query(Course).filter(Course.id.in_(list(ids))).all()
    return {c.id: c for c in rows}


def _get_weak_topics(db: Session, user_id: int, limit: int = 5) -> list[str]:
    """
    Heuristic:
    - παίρνουμε τα πιο πρόσφατα attempts (μέχρι 50)
    - βρίσκουμε για κάθε attempt ποιες ερωτήσεις ήταν λάθος (με βάση saved correct_option)
    - μετράμε topics των λάθος ερωτήσεων
    """
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(50)
        .all()
    )
    if not attempts:
        return []

    quiz_ids = list({a.quiz_id for a in attempts})
    questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_(quiz_ids)).all()

    # question_id -> (correct_option, topic)
    qmap: dict[int, tuple[str, Optional[str]]] = {}
    for q in questions:
        qmap[q.id] = (q.correct_option, q.topic)

    topic_counter: Counter[str] = Counter()

    for a in attempts:
        answers_dict = a.answers or {}  # JSONB with string keys
        for k, selected in answers_dict.items():
            try:
                qid = int(k)
            except Exception:
                continue

            if qid not in qmap:
                continue

            correct, topic = qmap[qid]
            if not topic:
                continue
            if isinstance(topic, str) and topic.strip().lower() == "null":
                continue

            if isinstance(selected, str) and selected.upper() != correct:
                topic_counter[topic] += 1

    return [t for t, _ in topic_counter.most_common(limit)]


REVISION_CLEAR_SCORE = 60.0


def _is_revision_cleared(db: Session, user_id: int, course_id: int) -> bool:
    """
    True αν υπάρχει τουλάχιστον ένα attempt σε quiz.mode == 'revision'
    για το course με score >= 60.
    """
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


def _last_attempt_score_for_courses(db: Session, user_id: int, course_ids: list[int]) -> dict[int, float]:
    """
    course_id -> last_attempt_score (τελευταίο attempt οποιουδήποτε mode)
    """
    if not course_ids:
        return {}

    last_attempts = (
        db.query(
            Quiz.course_id.label("course_id"),
            func.max(QuizAttempt.id).label("last_attempt_id"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id, Quiz.course_id.in_(course_ids))
        .group_by(Quiz.course_id)
        .all()
    )
    course_to_last_attempt_id = {r.course_id: r.last_attempt_id for r in last_attempts}
    if not course_to_last_attempt_id:
        return {}

    rows = (
        db.query(QuizAttempt.id, QuizAttempt.score)
        .filter(QuizAttempt.id.in_(list(course_to_last_attempt_id.values())))
        .all()
    )
    attempt_score_by_attempt_id = {aid: float(sc or 0.0) for aid, sc in rows}

    out: dict[int, float] = {}
    for cid, aid in course_to_last_attempt_id.items():
        out[cid] = attempt_score_by_attempt_id.get(aid, 0.0)

    return out


def _build_course_out(
    course: Course,
    program_id: int,
    eligible: bool,
    missing_courses: list[Course],
    reasons: list[str],
    # quiz signals
    last_quiz_score: Optional[float] = None,
    needs_revision: bool = False,
    revision_cleared: bool = False,
    revision_topics: list[str] | None = None,
) -> RecommendedCourseOut:
    missing_out = [MissingPrereqOut(id=c.id, code=c.code, title=c.title) for c in missing_courses]
    return RecommendedCourseOut(
        id=course.id,
        program_id=program_id,
        code=course.code,
        title=course.title,
        semester=course.semester,
        ects=course.ects,
        eligible=eligible,
        missing_prereqs=missing_out,
        reasons=reasons,
        last_quiz_score=last_quiz_score,
        needs_revision=needs_revision,
        revision_cleared=revision_cleared,
        revision_topics=revision_topics or [],
    )


def _get_user_program_id(db: Session, user: User) -> int | None:
    if user.program_id:
        return user.program_id

    row = (
        db.query(Course.program_id)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .filter(Enrollment.user_id == user.id)
        .first()
    )
    if row:
        return row[0]
    return None


def _eligible_missing_prereqs(db: Session, user_id: int, course_id: int) -> list[Course]:
    passed_ids = set(
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == PASSED)
        .all()
    )

    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]

    if not prereq_ids:
        return []

    prereq_courses = db.query(Course).filter(Course.id.in_(prereq_ids)).all()
    return [c for c in prereq_courses if c.id not in passed_ids]


def _recommend_courses_for_role(
    db: Session,
    user: User,
    student_profile: dict[str, float],
    role_skills: dict[str, float],
    limit: int = 5,
) -> list[CareerCourseOut]:
    program_id = _get_user_program_id(db, user)
    if not program_id:
        return []

    passed_or_active_ids = set(
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(
            Enrollment.user_id == user.id,
            Enrollment.status.in_(["passed", "enrolled", "in_progress"]),
        )
        .all()
    )

    candidate_courses = (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    out: list[CareerCourseOut] = []

    for course in candidate_courses:
        if course.id in passed_or_active_ids:
            continue

        missing = _eligible_missing_prereqs(db, user.id, course.id)
        if missing:
            continue

        rows = (
            db.query(CourseSkill, Skill)
            .join(Skill, Skill.id == CourseSkill.skill_id)
            .filter(CourseSkill.course_id == course.id)
            .all()
        )

        if not rows:
            continue

        total_weight = 0.0
        total_score = 0.0
        matched_skills = []

        for cs, sk in rows:
            w = float(cs.weight or 0.0)
            if w <= 0:
                continue

            student_val = float(student_profile.get(sk.slug, 0.0))
            role_val = float(role_skills.get(sk.slug, 0.0))

            # blend student strength + role relevance
            combined = 0.55 * student_val + 0.45 * role_val

            total_weight += w
            total_score += combined * w

            if combined >= 0.45:
                matched_skills.append(sk.slug)

        if total_weight <= 0:
            continue

        score = total_score / total_weight

        out.append(
            CareerCourseOut(
                id=course.id,
                code=course.code,
                title=course.title,
                semester=course.semester,
                ects=course.ects,
                score=round(score, 4),
                matched_skills=sorted(set(matched_skills))[:6],
                missing_prereqs=[],
            )
        )

    out.sort(key=lambda x: (-x.score, x.semester, x.code))
    return out[:limit]


# -------------------------
# Endpoints
# -------------------------

@router.get("/why/{course_id}", response_model=WhyOut)
def why_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    passed_ids = set(
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user.id, Enrollment.status == PASSED)
        .all()
    )

    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]
    prereq_courses = db.query(Course).filter(Course.id.in_(prereq_ids)).all() if prereq_ids else []
    missing = [c for c in prereq_courses if c.id not in passed_ids]

    eligible = len(missing) == 0
    reasons: list[str] = []
    if prereq_ids:
        if eligible:
            reasons.append("Έχεις καλύψει όλα τα προαπαιτούμενα.")
        else:
            reasons.append("Δεν έχεις ακόμα όλα τα προαπαιτούμενα.")
            for m in missing:
                reasons.append(f"Σου λείπει το {m.code} ({m.title}).")
    else:
        reasons.append("Δεν έχει προαπαιτούμενα.")

    reasons.append(f"Είναι μάθημα εξαμήνου {course.semester}.")
    reasons.append(f"Δίνει {course.ects} ECTS.")

    # --- Quiz-based prerequisite revision hints ---
    if prereq_ids:
        last_attempts = (
            db.query(
                Quiz.course_id.label("course_id"),
                func.max(QuizAttempt.id).label("last_attempt_id"),
            )
            .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
            .filter(
                QuizAttempt.user_id == user.id,
                Quiz.course_id.in_(prereq_ids),
            )
            .group_by(Quiz.course_id)
            .all()
        )
        course_to_last_attempt_id = {r.course_id: r.last_attempt_id for r in last_attempts}

        last_scores_by_course = _last_attempt_score_for_courses(db, user.id, prereq_ids)

        if course_to_last_attempt_id:
            last_attempt_ids = list(course_to_last_attempt_id.values())

            attempts = (
                db.query(QuizAttempt.id, QuizAttempt.quiz_id, QuizAttempt.answers)
                .filter(QuizAttempt.id.in_(last_attempt_ids))
                .all()
            )

            quiz_ids = list({a.quiz_id for a in attempts})
            quiz_to_course = {}
            if quiz_ids:
                quiz_to_course = dict(db.query(Quiz.id, Quiz.course_id).filter(Quiz.id.in_(quiz_ids)).all())

            qmap: dict[int, list] = {}
            if quiz_ids:
                questions = (
                    db.query(
                        QuizQuestion.id,
                        QuizQuestion.quiz_id,
                        QuizQuestion.correct_option,
                        QuizQuestion.topic,
                    )
                    .filter(QuizQuestion.quiz_id.in_(quiz_ids))
                    .all()
                )
                for qq in questions:
                    qmap.setdefault(qq.quiz_id, []).append(qq)

            wrong_topics_by_course: dict[int, list[str]] = {}

            for a in attempts:
                course_for_quiz = quiz_to_course.get(a.quiz_id)
                if course_for_quiz is None:
                    continue

                answers = a.answers or {}
                wrong_topics: set[str] = set()

                for qq in qmap.get(a.quiz_id, []):
                    selected = answers.get(str(qq.id))
                    if selected is None:
                        continue
                    sel = str(selected).strip().upper()
                    if sel not in {"A", "B", "C", "D"}:
                        continue
                    if sel != qq.correct_option and qq.topic:
                        topic = qq.topic
                        if not topic:
                            continue
                        if isinstance(topic, str) and topic.strip().lower() == "null":
                            continue
                        wrong_topics.add(topic)

                wrong_topics_by_course[course_for_quiz] = sorted(wrong_topics)

            for pc in prereq_courses:
                if pc.id not in passed_ids:
                    continue

                s = float(last_scores_by_course.get(pc.id, 0.0))
                if s < 60:
                    topics = wrong_topics_by_course.get(pc.id, [])
                    if topics:
                        reasons.append(
                            f"Προτείνεται επανάληψη στο προαπαιτούμενο {pc.code} ({pc.title}) "
                            f"λόγω πρόσφατου quiz score={s:.0f}. Αδύναμα topics: {', '.join(topics)}."
                        )
                    else:
                        reasons.append(
                            f"Προτείνεται επανάληψη στο προαπαιτούμενο {pc.code} ({pc.title}) "
                            f"λόγω πρόσφατου quiz score={s:.0f}."
                        )

    # --- QUIZ SIGNALS FOR THIS COURSE ---
    last_quiz_score: Optional[float] = None
    needs_revision: bool = False
    revision_cleared: bool = _is_revision_cleared(db, user.id, course_id)
    revision_topics: list[str] = []

    last_attempt = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(
            QuizAttempt.user_id == user.id,
            Quiz.course_id == course_id,
        )
        .order_by(QuizAttempt.id.desc())
        .first()
    )

    if last_attempt:
        last_quiz_score = float(last_attempt.score or 0.0)
        needs_revision = last_quiz_score < 60

        answers = last_attempt.answers or {}
        quiz_questions = (
            db.query(QuizQuestion)
            .filter(QuizQuestion.quiz_id == last_attempt.quiz_id)
            .all()
        )

        wrong_topics: set[str] = set()
        for qq in quiz_questions:
            selected = answers.get(str(qq.id))
            if selected is None:
                continue
            sel = str(selected).strip().upper()
            if sel not in {"A", "B", "C", "D"}:
                continue
            if sel != qq.correct_option and qq.topic:
                topic = qq.topic
                if not topic:
                    continue
                if isinstance(topic, str) and topic.strip().lower() == "null":
                    continue
                wrong_topics.add(topic)

        revision_topics = sorted(wrong_topics)

        reasons.append(f"Τελευταίο quiz score στο μάθημα: {last_quiz_score:.0f}.")
        if needs_revision:
            if revision_topics:
                reasons.append(f"Προτείνεται επανάληψη στα topics: {', '.join(revision_topics[:5])}.")
            else:
                reasons.append("Προτείνεται επανάληψη (score < 60).")
        if revision_cleared:
            reasons.append("Έχεις ολοκληρώσει επιτυχώς revision quiz (score ≥ 60).")

    return WhyOut(
        course_id=course.id,
        course_code=course.code,
        course_title=course.title,
        eligible=eligible,
        reasons=reasons,
        missing_prereqs=[MissingPrereqOut(id=m.id, code=m.code, title=m.title) for m in missing],
        last_quiz_score=last_quiz_score,
        needs_revision=needs_revision,
        revision_cleared=revision_cleared,
        revision_topics=revision_topics,
    )


@router.get("/next-courses", response_model=NextCoursesOut)
def next_courses(
    program_id: int | None = None,
    top_k: int = 20,
    include_enrolled: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    program_id = _pick_program_id(db, user, program_id)
    top_k = max(1, min(top_k, 200))

    by_status = _get_user_course_status_ids(db, user.id)
    passed_ids = by_status.get("passed", set())
    enrolled_ids = by_status.get("enrolled", set()) | by_status.get("in_progress", set())

    blocked_ids = set(passed_ids)
    if not include_enrolled:
        blocked_ids |= set(enrolled_ids)

    q = db.query(Course).filter(Course.program_id == program_id)
    if blocked_ids:
        q = q.filter(~Course.id.in_(blocked_ids))

    candidates = q.order_by(Course.semester.asc(), Course.code.asc()).all()
    if not candidates:
        return NextCoursesOut(
            program_id=program_id,
            recommended_now=[],
            to_unlock=[],
            weak_topics=_get_weak_topics(db, user.id),
        )

    candidate_ids = [c.id for c in candidates]
    prereq_map = _get_prereq_map(db, candidate_ids)

    all_prereq_ids: set[int] = set()
    for s in prereq_map.values():
        all_prereq_ids |= s
    prereq_courses_map = _get_courses_by_ids(db, all_prereq_ids)

    weak_topics = _get_weak_topics(db, user.id)

    last_score_by_course = _last_attempt_score_for_courses(db, user.id, [c.id for c in candidates])

    last_attempts = (
        db.query(
            Quiz.course_id.label("course_id"),
            func.max(QuizAttempt.id).label("last_attempt_id"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(
            QuizAttempt.user_id == user.id,
            Quiz.course_id.in_([c.id for c in candidates]),
        )
        .group_by(Quiz.course_id)
        .all()
    )
    course_to_last_attempt_id = {row.course_id: row.last_attempt_id for row in last_attempts}

    revision_topics_by_course: dict[int, list[str]] = {}

    if course_to_last_attempt_id:
        last_attempt_ids = list(course_to_last_attempt_id.values())

        attempts = (
            db.query(QuizAttempt.id, QuizAttempt.quiz_id, QuizAttempt.answers)
            .filter(QuizAttempt.id.in_(last_attempt_ids))
            .all()
        )

        attempt_id_to_quiz = {a.id: a.quiz_id for a in attempts}
        attempt_id_to_answers = {a.id: (a.answers or {}) for a in attempts}

        quiz_ids = list(set(attempt_id_to_quiz.values()))
        quiz_to_course = dict(
            db.query(Quiz.id, Quiz.course_id).filter(Quiz.id.in_(quiz_ids)).all()
        ) if quiz_ids else {}

        questions = (
            db.query(
                QuizQuestion.id,
                QuizQuestion.quiz_id,
                QuizQuestion.correct_option,
                QuizQuestion.topic,
            )
            .filter(QuizQuestion.quiz_id.in_(quiz_ids))
            .all()
        ) if quiz_ids else []

        qmap: dict[int, list] = {}
        for qq in questions:
            qmap.setdefault(qq.quiz_id, []).append(qq)

        for attempt_id, quiz_id in attempt_id_to_quiz.items():
            answers = attempt_id_to_answers.get(attempt_id, {})
            wrong_topics: set[str] = set()

            for qq in qmap.get(quiz_id, []):
                selected = answers.get(str(qq.id))
                if selected is None:
                    continue
                sel = str(selected).strip().upper()
                if sel not in {"A", "B", "C", "D"}:
                    continue
                if sel != qq.correct_option and qq.topic:
                    topic = qq.topic
                    if not topic:
                        continue
                    if isinstance(topic, str) and topic.strip().lower() == "null":
                        continue
                    wrong_topics.add(topic)

            course_id = quiz_to_course.get(quiz_id)
            if course_id is not None:
                revision_topics_by_course[course_id] = sorted(wrong_topics)

    recommended_now: list[RecommendedCourseOut] = []
    to_unlock: list[RecommendedCourseOut] = []

    for c in candidates:
        required = prereq_map.get(c.id, set())
        missing_ids = [pid for pid in required if pid not in passed_ids]
        missing_courses = [prereq_courses_map[pid] for pid in missing_ids if pid in prereq_courses_map]

        eligible = len(missing_ids) == 0

        reasons: list[str] = []
        reasons.append(f"Εξάμηνο {c.semester} • {c.ects} ECTS")

        if required:
            if eligible:
                reasons.append("Έχεις όλα τα προαπαιτούμενα.")
            else:
                reasons.append("Χρειάζεσαι πρώτα τα προαπαιτούμενα που λείπουν.")
        else:
            reasons.append("Δεν έχει προαπαιτούμενα.")

        if weak_topics:
            reasons.append(f"Σημείωση από quiz: αδύναμα topics → {', '.join(weak_topics[:3])}.")

        last_score = last_score_by_course.get(c.id)
        needs_revision = (last_score is not None and last_score < 60)
        revision_cleared = _is_revision_cleared(db, user.id, c.id)
        revision_topics = revision_topics_by_course.get(c.id, [])

        out = _build_course_out(
            c,
            program_id,
            eligible,
            missing_courses,
            reasons,
            last_quiz_score=last_score,
            needs_revision=needs_revision,
            revision_cleared=revision_cleared,
            revision_topics=revision_topics,
        )

        if eligible:
            recommended_now.append(out)
        else:
            to_unlock.append(out)

    recommended_now.sort(key=lambda x: (x.needs_revision, x.semester, x.code))
    to_unlock.sort(key=lambda x: (len(x.missing_prereqs), x.semester, x.code))

    return NextCoursesOut(
        program_id=program_id,
        recommended_now=recommended_now[:top_k],
        to_unlock=to_unlock[:top_k],
        weak_topics=weak_topics,
    )


@router.get("/career", response_model=CareerRecommendationsOut)
def career_recommendations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    student_profile = build_student_skill_profile(db, user.id, include_quiz_bonus=True)

    department_roles = get_roles_for_user_department(db, user)

    if not department_roles:
        return CareerRecommendationsOut(
            user_id=user.id,
            top_skills=[
                SkillScoreOut(skill=slug, score=round(score, 4))
                for slug, score in list(student_profile.items())[:8]
            ],
            top_roles=[],
            recommended_courses=[],
        )

    ranked_roles = rank_roles_for_student(student_profile, department_roles)
    top_roles = ranked_roles[:3]

    recommended_courses: list[CareerCourseOut] = []
    if top_roles:
        best_role_slug = top_roles[0]["role_slug"]
        best_role = department_roles[best_role_slug]

        recommended_courses = _recommend_courses_for_role(
            db=db,
            user=user,
            student_profile=student_profile,
            role_skills=best_role.get("skills", {}),
            limit=5,
        )

    top_skill_rows = [
        SkillScoreOut(skill=slug, score=round(score, 4))
        for slug, score in list(student_profile.items())[:8]
    ]

    role_rows = [
        CareerRoleOut(
            role_slug=r["role_slug"],
            label=r["label"],
            description=r.get("description"),
            score=r["score"],
            strengths=r["strengths"],
            moderate=r["moderate"],
            gaps=r["gaps"],
        )
        for r in top_roles
    ]

    return CareerRecommendationsOut(
        user_id=user.id,
        top_skills=top_skill_rows,
        top_roles=role_rows,
        recommended_courses=recommended_courses,
    )