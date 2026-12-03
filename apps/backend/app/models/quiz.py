# app/models/quiz.py

from sqlalchemy import (
    Column, Integer, ForeignKey, String, DateTime, func, Float
)
from sqlalchemy.dialects.postgresql import JSONB
from app.core.base import Base


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)

    # normal | revision
    mode = Column(String, nullable=False, default="normal")

    # π.χ. ["Loops", "Recursion", "SQL Joins"]
    revision_topics = Column(JSONB, nullable=False, default=list)

    # easy | medium | hard | auto (stored as resolved difficulty)
    difficulty = Column(String, nullable=False, default="medium")
    difficulty_reason = Column(String, nullable=True)
    num_questions = Column(Integer, nullable=False, default=5)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)

    question_text = Column(String, nullable=False)

    # {"A": "...", "B": "...", "C": "...", "D": "..."}
    options = Column(JSONB, nullable=False)
    correct_option = Column(String, nullable=False)  # "A"/"B"/"C"/"D"
    explanation = Column(String, nullable=True)

    # optional: για future adaptivity
    topic = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # {"<question_id>": "A", ...}
    answers = Column(JSONB, nullable=False, default=dict)

    # π.χ. [{"question_id": 1, "correct": true}, ...]
    results = Column(JSONB, nullable=False, default=list)

    # 0-100
    score = Column(Float, nullable=False, default=0.0)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
