# app/services/chat/memory_repo.py
from typing import Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.chat.state import ChatState, ChatIntent


def load_state(user: User) -> ChatState:
    raw = getattr(user, "last_intent", None)
    last_intent: Optional[ChatIntent] = None
    if isinstance(raw, str):
        try:
            last_intent = ChatIntent(raw)
        except Exception:
            last_intent = None

    return ChatState(
        last_intent=last_intent,
        last_entity_type=getattr(user, "last_entity_type", None),
        last_entity_id=getattr(user, "last_entity_id", None),
        last_course_id=getattr(user, "last_course_id", None),
    )


def save_state(db: Session, user: User, state: ChatState) -> None:
    # γράφουμε μόνο τα columns που όντως υπάρχουν
    if hasattr(user, "last_intent"):
        setattr(user, "last_intent", state.last_intent.value if state.last_intent else None)
    if hasattr(user, "last_entity_type"):
        setattr(user, "last_entity_type", state.last_entity_type)
    if hasattr(user, "last_entity_id"):
        setattr(user, "last_entity_id", state.last_entity_id)
    if hasattr(user, "last_course_id"):
        setattr(user, "last_course_id", state.last_course_id)

    db.add(user)
    db.commit()