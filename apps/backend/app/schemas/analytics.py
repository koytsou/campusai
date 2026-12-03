from pydantic import BaseModel
from typing import List, Optional, Literal

Difficulty = Literal["easy", "medium", "hard"]

class CourseAttemptHistoryOut(BaseModel):
    quiz_id: int
    attempt_id: int
    score: float

class LearningProfileOut(BaseModel):
    user_id: int
    total_attempts: int
    avg_score: float
    last_score: Optional[float] = None

    weak_topics: List[str] = []
    strong_topics: List[str] = []

    trend: Optional[str] = None  # "up" | "down" | "flat" | None
    recommended_next_difficulty: Difficulty
    
class AttemptHistoryItemOut(BaseModel):
    attempt_id: int
    quiz_id: int
    score: float

class CourseAnalyticsOut(BaseModel):
    course_id: int
    last_score: Optional[float] = None
    needs_revision: bool = False
    wrong_topics_last_attempt: List[str] = []
    attempt_history: List[AttemptHistoryItemOut] = []