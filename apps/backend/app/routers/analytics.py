from __future__ import annotations

from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.db_session import get_db

from app.models.quiz import Quiz, QuizAttempt, QuizQuestion
from app.models.user import User

from app.schemas.analytics import (
    AttemptHistoryItemOut,
    CourseAnalyticsOut,
    LearningProfileOut,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _recommended_difficulty_from_score(score: float) -> str:
    if score >= 80:
        return "hard"
    if score >= 50:
        return "medium"
    return "easy"


@router.get("/my-learning-profile", response_model=LearningProfileOut)
def my_learning_profile(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    attempts_limit: int = 50,
    weak_limit: int = 5,
    strong_limit: int = 3,
):
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.id.desc())
        .limit(attempts_limit)
        .all()
    )

    if not attempts:
        return LearningProfileOut(
            user_id=user.id,
            total_attempts=0,
            avg_score=0.0,
            last_score=None,
            weak_topics=[],
            strong_topics=[],
            trend=None,
            recommended_next_difficulty="medium",
        )

    total_attempts = len(attempts)
    scores = [float(a.score or 0.0) for a in attempts]
    avg_score = round(sum(scores) / len(scores), 2)
    last_score = scores[0]

    # trend: compare last 3 vs previous 3 (simple + explainable)
    trend = None
    if len(scores) >= 6:
        last3 = sum(scores[:3]) / 3
        prev3 = sum(scores[3:6]) / 3
        if last3 > prev3 + 3:
            trend = "up"
        elif last3 < prev3 - 3:
            trend = "down"
        else:
            trend = "flat"

    # Topics analysis:
    # - weak topics: topics from wrong answers
    # - strong topics: topics consistently correct (approximation)
    quiz_ids = list({a.quiz_id for a in attempts})
    questions = (
        db.query(QuizQuestion.id, QuizQuestion.correct_option, QuizQuestion.topic)
        .filter(QuizQuestion.quiz_id.in_(quiz_ids))
        .all()
    )

    qmap = {q.id: (q.correct_option, q.topic) for q in questions}

    wrong_counter: Counter[str] = Counter()
    correct_counter: Counter[str] = Counter()

    for a in attempts:
        answers = a.answers or {}
        for k, selected in answers.items():
            try:
                qid = int(k)
            except Exception:
                continue

            if qid not in qmap:
                continue

            correct_opt, topic = qmap[qid]
            if not topic:
                continue

            sel = str(selected).strip().upper()
            if sel not in {"A", "B", "C", "D"}:
                continue

            if sel == correct_opt:
                correct_counter[topic] += 1
            else:
                wrong_counter[topic] += 1

    weak_topics = [t for t, _ in wrong_counter.most_common(weak_limit)]

    # strong topics heuristic: topics with many correct and few wrong
    strong_candidates = []
    for topic, c_count in correct_counter.items():
        w_count = wrong_counter.get(topic, 0)
        score_topic = c_count - 2 * w_count
        strong_candidates.append((topic, score_topic))
    strong_candidates.sort(key=lambda x: x[1], reverse=True)
    strong_topics = [t for t, sc in strong_candidates if sc > 0][:strong_limit]

    recommended_next_difficulty = _recommended_difficulty_from_score(last_score)

    return LearningProfileOut(
        user_id=user.id,
        total_attempts=total_attempts,
        avg_score=avg_score,
        last_score=last_score,
        weak_topics=weak_topics,
        strong_topics=strong_topics,
        trend=trend,
        recommended_next_difficulty=recommended_next_difficulty,
    )


@router.get("/course/{course_id}", response_model=CourseAnalyticsOut)
def course_analytics(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    history_limit: int = 5,
):
    # 1) Βρες attempts του user για quizzes αυτού του course
    attempts = (
        db.query(QuizAttempt.id, QuizAttempt.quiz_id, QuizAttempt.score, QuizAttempt.answers)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user.id, Quiz.course_id == course_id)
        .order_by(QuizAttempt.id.desc())
        .limit(max(1, min(history_limit, 50)))
        .all()
    )

    if not attempts:
        return CourseAnalyticsOut(
            course_id=course_id,
            last_score=None,
            needs_revision=False,
            wrong_topics_last_attempt=[],
            attempt_history=[],
        )

    # 2) last attempt
    last_attempt = attempts[0]
    last_quiz_id = last_attempt.quiz_id
    last_score = float(last_attempt.score or 0.0)
    needs_revision = last_score < 60

    # 3) history
    history = [
        AttemptHistoryItemOut(
            attempt_id=a.id,
            quiz_id=a.quiz_id,
            score=float(a.score or 0.0),
        )
        for a in attempts
    ]

    # 4) wrong topics for last attempt (χρειαζόμαστε τα quiz questions)
    questions = (
        db.query(QuizQuestion.id, QuizQuestion.correct_option, QuizQuestion.topic)
        .filter(QuizQuestion.quiz_id == last_quiz_id)
        .all()
    )

    qmap = {q.id: (q.correct_option, q.topic) for q in questions}
    answers = last_attempt.answers or {}

    wrong_topics = set()
    for k, selected in answers.items():
        try:
            qid = int(k)
        except Exception:
            continue

        if qid not in qmap:
            continue

        correct_opt, topic = qmap[qid]
        if not topic:
            continue

        sel = str(selected).strip().upper()
        if sel not in {"A", "B", "C", "D"}:
            continue

        if sel != correct_opt:
            wrong_topics.add(topic)

    return CourseAnalyticsOut(
        course_id=course_id,
        last_score=last_score,
        needs_revision=needs_revision,
        wrong_topics_last_attempt=sorted(list(wrong_topics)),
        attempt_history=history,
    )
