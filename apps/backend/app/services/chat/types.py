# app/services/chat/types.py
from dataclasses import dataclass
from typing import Optional, List, Any
from app.services.chat.state import ChatIntent


@dataclass
class ChatResult:
    answer: str
    sources: list[Any]            # θα βάλεις ChatSourceOut objects στο router
    actions: list[Any]            # θα βάλεις ChatActionOut objects στο router
    intent: ChatIntent
    used_rag: bool = False
    rag_rows: Optional[list[Any]] = None   # (Document, score) rows για sources