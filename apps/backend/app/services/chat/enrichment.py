from __future__ import annotations

from typing import Optional
from collections import Counter, defaultdict

from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.prerequisite import Prerequisite
from app.models.quiz import QuizAttempt, QuizQuestion

# ✅ NEW: map raw topics -> canonical skills
from app.services.chat.skill_mapping import build_skill_lookup, map_topic_to_skill

PASSED = "passed"


def build_user_progress_block(db: Session, user_id: int, program_id: Optional[int]) -> str:
    passed = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == PASSED)
        .all()
    )

    ects_completed = sum((c.ects or 0) for _, c in passed)

    total_weight = 0.0
    total_ects_for_gpa = 0.0
    for e, c in passed:
        if e.grade is None:
            continue
        ects = float(c.ects or 0)
        if ects <= 0:
            continue
        total_weight += float(e.grade) * ects
        total_ects_for_gpa += ects

    gpa = (total_weight / total_ects_for_gpa) if total_ects_for_gpa > 0 else None

    ects_total_program = None
    if program_id is not None:
        ects_total_program = sum(
            (x.ects or 0) for x in db.query(Course).filter(Course.program_id == program_id).all()
        )

    if ects_total_program:
        pct = (ects_completed / ects_total_program * 100.0) if ects_total_program > 0 else 0.0
        ects_line = f"{ects_completed}/{ects_total_program} ({pct:.0f}%)"
    else:
        ects_line = f"{ects_completed}/-"

    gpa_str = "-" if gpa is None else f"{gpa:.2f}"

    return (
        "USER_PROGRESS:\n"
        f"- ECTS: {ects_line}\n"
        f"- GPA: {gpa_str}\n"
    )


def build_eligibility_block(db: Session, user_id: int, course_id: int) -> str:
    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]

    passed_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == PASSED)
        .all()
    }

    missing_ids = [pid for pid in prereq_ids if pid not in passed_ids]
    course = db.query(Course).filter(Course.id == course_id).first()
    code = course.code if course else f"COURSE#{course_id}"

    missing_codes = []
    if missing_ids:
        rows = db.query(Course.code).filter(Course.id.in_(missing_ids)).all()
        missing_codes = [r[0] for r in rows if r[0]]

    ok = "true" if len(missing_ids) == 0 else "false"
    missing_str = ", ".join(missing_codes) if missing_codes else "-"

    return (
        "ELIGIBILITY_CHECK:\n"
        f"- Course: {code}\n"
        f"- Eligible: {ok}\n"
        f"- Missing_prereqs: {missing_str}\n"
    )


def build_quiz_weakness_block(db: Session, user_id: int, limit: int = 5) -> str:
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(50)
        .all()
    )
    if not attempts:
        return ""

    quiz_ids = list({a.quiz_id for a in attempts})
    questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_(quiz_ids)).all()

    qmap: dict[int, tuple[str, Optional[str]]] = {}
    for q in questions:
        qmap[q.id] = (q.correct_option, q.topic)

    topic_counter: Counter[str] = Counter()

    for a in attempts:
        answers = a.answers or {}
        for k, selected in answers.items():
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
            if isinstance(selected, str) and selected.strip().upper() != str(correct).strip().upper():
                topic_counter[str(topic).strip()] += 1

    weak = [t for t, _ in topic_counter.most_common(limit)]
    if not weak:
        return ""

    return "QUIZ_WEAKNESS:\n" + "\n".join([f"- {t}" for t in weak]) + "\n"


def build_skill_profile_block(db: Session, user_id: int, limit: int = 5) -> str:
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(80)
        .all()
    )
    if not attempts:
        return ""

    quiz_ids = list({a.quiz_id for a in attempts})
    questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_(quiz_ids)).all()

    # qid -> (correct_option, topic)
    qmap = {q.id: (q.correct_option, q.topic) for q in questions}

    lookup = build_skill_lookup(db)

    # skill_slug -> (correct_count, total_count)
    correct = defaultdict(int)
    total = defaultdict(int)
    # skill_slug -> display name
    display_name: dict[str, str] = {}

    for a in attempts:
        answers = a.answers or {}
        for k, selected in answers.items():
            try:
                qid = int(k)
            except Exception:
                continue
            if qid not in qmap:
                continue

            corr, topic = qmap[qid]
            hit = map_topic_to_skill(db, topic, lookup=lookup)
            if not hit:
                continue

            slug = hit.slug
            display_name[slug] = hit.name

            total[slug] += 1
            if isinstance(selected, str) and selected.strip().upper() == str(corr).strip().upper():
                correct[slug] += 1

    if not total:
        return ""

    # compute accuracy
    acc: list[tuple[str, float, int]] = []
    for slug, n in total.items():
        if n <= 0:
            continue
        a = correct[slug] / n
        acc.append((slug, a, n))

    strengths = sorted([x for x in acc if x[2] >= 3], key=lambda x: (-x[1], -x[2]))[:limit]
    weaknesses = sorted([x for x in acc if x[2] >= 3], key=lambda x: (x[1], -x[2]))[:limit]

    if not strengths and not weaknesses:
        return ""

    lines = ["SKILL_PROFILE:"]
    if strengths:
        lines.append("STRENGTHS:")
        for slug, a, n in strengths:
            nm = display_name.get(slug, slug)
            lines.append(f"- {slug} ({nm}): {a*100:.0f}% ({n} ερωτήσεις)")
    if weaknesses:
        lines.append("WEAKNESSES:")
        for slug, a, n in weaknesses:
            nm = display_name.get(slug, slug)
            lines.append(f"- {slug} ({nm}): {a*100:.0f}% ({n} ερωτήσεις)")

    return "\n".join(lines) + "\n"


def build_user_profile_signals(db: Session, user_id: int, program_id: Optional[int]) -> str:
    # reuse progress + weakness + skill profile blocks you already have, but add a short header
    parts = []
    p = build_user_progress_block(db, user_id, program_id) if program_id else ""
    w = build_quiz_weakness_block(db, user_id, limit=5)
    sp = build_skill_profile_block(db, user_id, limit=5)

    if p:
        parts.append(p)
    if w:
        parts.append(w)
    if sp:
        parts.append(sp)

    if not parts:
        return ""

    return "USER_PROFILE_SIGNALS:\n" + "\n\n".join(parts)