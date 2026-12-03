# app/services/career/profile.py
from __future__ import annotations

from collections import defaultdict
from typing import Dict

from sqlalchemy.orm import Session

from app.models.enrollment import Enrollment
from app.models.course_skill import CourseSkill
from app.models.skill import Skill

from app.services.career.align import compute_user_topic_accuracy, topic_to_skill_slug


PASSED_STATUSES = {"passed"}


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def normalize_grade_to_signal(grade: float | None) -> float:
    """
    Μετατρέπει βαθμό 0..10 σε skill signal 0..1.
    5 = βάση => 0.0
    10 => 1.0
    """
    if grade is None:
        return 0.0
    return _clamp((float(grade) - 5.0) / 5.0)


def build_student_skill_profile(
    db: Session,
    user_id: int,
    *,
    include_quiz_bonus: bool = True,
    quiz_bonus_weight: float = 0.25,
) -> Dict[str, float]:
    """
    Returns:
        {
          "skill_slug": score_0_to_1,
          ...
        }
    """

    profile = defaultdict(float)

    # --------------------------------
    # 1) Από περασμένα μαθήματα + grades
    # --------------------------------
    rows = (
        db.query(Enrollment, CourseSkill, Skill)
        .join(CourseSkill, CourseSkill.course_id == Enrollment.course_id)
        .join(Skill, Skill.id == CourseSkill.skill_id)
        .filter(Enrollment.user_id == user_id)
        .all()
    )

    for enr, cs, sk in rows:
        status = (enr.status or "").strip().lower()
        if status not in PASSED_STATUSES:
            continue

        grade_signal = normalize_grade_to_signal(enr.grade)
        if grade_signal <= 0:
            continue

        weight = float(cs.weight or 0.0)
        if weight <= 0:
            continue

        profile[sk.slug] += grade_signal * weight

    # normalize course-derived values roughly into 0..1
    if profile:
        max_val = max(profile.values()) or 1.0
        for k in list(profile.keys()):
            profile[k] = _clamp(profile[k] / max_val)

    # --------------------------------
    # 2) Bonus από quiz topic accuracy
    # --------------------------------
    if include_quiz_bonus:
        topic_acc = compute_user_topic_accuracy(db, user_id=user_id, limit_attempts=80)

        quiz_skill_scores = defaultdict(float)
        quiz_skill_counts = defaultdict(int)

        for topic, (acc, n) in topic_acc.items():
            skill_slug = topic_to_skill_slug(db, topic)
            if not skill_slug:
                continue
            if n <= 0:
                continue

            quiz_skill_scores[skill_slug] += float(acc) * n
            quiz_skill_counts[skill_slug] += n

        for slug, total_weighted_acc in quiz_skill_scores.items():
            n = quiz_skill_counts[slug]
            if n <= 0:
                continue

            avg_acc = total_weighted_acc / n  # 0..1
            current = profile.get(slug, 0.0)

            # blended update
            profile[slug] = _clamp((1.0 - quiz_bonus_weight) * current + quiz_bonus_weight * avg_acc)

    return dict(sorted(profile.items(), key=lambda x: x[1], reverse=True))