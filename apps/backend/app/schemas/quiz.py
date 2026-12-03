# app/schemas/quiz.py

from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Literal

Difficulty = Literal["easy", "medium", "hard", "auto"]
Option = Literal["A", "B", "C", "D"]

QuizMode = Literal["normal", "revision"]


class QuizGenerateIn(BaseModel):
    course_id: int
    num_questions: int = Field(5, ge=1, le=20)
    difficulty: Difficulty = "auto"
    include_explanations: bool = True
    mode: QuizMode = "normal"
    revision_topics: List[str] = []  # μόνο αν mode=revision


class QuizQuestionOut(BaseModel):
    id: int
    question_text: str
    options: Dict[str, str]  # "A"/"B"/"C"/"D" -> text
    explanation: Optional[str] = None
    topic: Optional[str] = None


class QuizOut(BaseModel):
    id: int
    course_id: int
    difficulty: str
    num_questions: int
    questions: List[QuizQuestionOut]
    difficulty_reason: Optional[str] = None
    mode: Optional[str] = None
    revision_topics: List[str] = []


# ✅ ΝΕΟ response schema (Quiz detail)
class QuizDetailOut(BaseModel):
    id: int
    course_id: int
    difficulty: str
    mode: str
    num_questions: int
    revision_topics: List[str] = []
    questions: List[QuizQuestionOut]


class QuizSubmitIn(BaseModel):
    # question_id -> selected option
    # keys come from JSON as numbers (Swagger), parsed to int by Pydantic
    answers: Dict[int, Option]


class QuizQuestionResultOut(BaseModel):
    question_id: int
    selected_option: Optional[Option] = None
    correct_option: Option
    is_correct: bool
    explanation: Optional[str] = None
    topic: Optional[str] = None


class QuizSubmitOut(BaseModel):
    quiz_id: int
    score: float
    total_questions: int
    correct_count: int
    results: List[QuizQuestionResultOut] = []


class QuizSubmitOutWithDetails(BaseModel):
    quiz_id: int
    score: float
    total_questions: int
    correct_count: int
    results: List[QuizQuestionResultOut]


class QuizAttemptOut(BaseModel):
    id: int
    quiz_id: int
    score: float
