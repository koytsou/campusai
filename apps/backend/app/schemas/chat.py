from pydantic import BaseModel, Field
from typing import List, Optional, Literal


class ChatAskIn(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=20)

    # (optional inputs)
    program_id: Optional[int] = None
    course_id: Optional[int] = None
    include_progress: bool = True

    # ✅ add auto (default)
    mode: Literal["auto", "campus", "general", "hybrid"] = "auto"


class ChatSourceOut(BaseModel):
    id: int
    title: str
    score: float  # cosine distance (όσο μικρότερο τόσο καλύτερο)
    snippet: Optional[str] = None


# ✅ Actions support (quiz + attempts + UI labels/payloads)
class ChatActionOut(BaseModel):
    type: Literal["start_revision_quiz", "open_attempts", "ask_followup"]
    course_id: Optional[int] = None
    topics: Optional[List[str]] = None
    url: Optional[str] = None  # for open_attempts

    # ✅ NEW fields
    label: Optional[str] = None
    payload: Optional[str] = None


class ChatAskOut(BaseModel):
    answer: str
    sources: List[ChatSourceOut]
    actions: Optional[List[ChatActionOut]] = None


# ✅ NEW: history endpoint output (load old messages after refresh)
class ChatHistoryItemOut(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    mode: Optional[str] = None


class ChatHistoryOut(BaseModel):
    items: List[ChatHistoryItemOut]