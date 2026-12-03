# app/services/chat/difficulty.py
from __future__ import annotations

from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.quiz import QuizAttempt, Quiz
from app.models.course import Course


def _label(avg_score: float) -> str:
    if avg_score >= 70.0:
        return "easy"
    if avg_score >= 45.0:
        return "medium"
    return "hard"


def build_course_difficulty_block(
    db: Session,
    *,
    user_id: int,
    course_id: Optional[int],
    window: int = 12,
) -> str:
    """
    COURSE_DIFFICULTY:
    - Course CS101:
      - Your recent avg: 52% (n=8) label=medium confidence=high
    """

    if not course_id:
        return ""

    course = db.query(Course).filter(Course.id == course_id).first()
    course_label = course.code if course else f"COURSE#{course_id}"

    # attempts for this user+course (via Quiz -> QuizAttempt)
    rows: List[Tuple[float]] = (
        db.query(QuizAttempt.score)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id, Quiz.course_id == course_id)
        .order_by(QuizAttempt.id.desc())
        .limit(window)
        .all()
    )

    if not rows:
        return ""

    scores = [float(r[0] or 0.0) for r in rows]
    n = len(scores)
    avg = sum(scores) / n

    # simple stability: avg absolute deviation (cheap + robust)
    mad = sum(abs(s - avg) for s in scores) / n

    label = _label(avg)

    if n >= 8:
        confidence = "high"
    elif n >= 4:
        confidence = "medium"
    else:
        confidence = "low"

    lines = [
        "COURSE_DIFFICULTY:",
        f"- Course {course_label}:",
        f"  - Your recent avg: {avg:.0f}% (n={n}) label={label} confidence={confidence} stability_mad={mad:.0f}",
    ]
    return "\n".join(lines) + "\n"