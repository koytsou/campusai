# app/models/chat_message.py
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from app.core.base import Base

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    # "user" | "assistant"
    role = Column(String(16), nullable=False)

    content = Column(Text, nullable=False)

    # προαιρετικά: "campus" | "general"
    mode = Column(String(16), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
