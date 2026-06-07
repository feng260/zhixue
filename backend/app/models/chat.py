import json
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Column, String, Integer, DateTime, Text, Index, func
from app.core.database import Base


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    session_id = Column(String(64), default="default", index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    feedback = Column(String(16), default=None, nullable=True, index=True)
    created_at = Column(DateTime, default=func.now(), index=True)

    __table_args__ = (
        Index("ix_chat_messages_student_session", "student_id", "session_id"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "session_id": self.session_id,
            "role": self.role,
            "content": self.content,
            "feedback": self.feedback,
            "timestamp": self.created_at.isoformat() if self.created_at else "",
        }


class GeneratedContent(Base):
    __tablename__ = "generated_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    content_type = Column(String(32), nullable=False, index=True)
    topic = Column(String(256), default="")
    content_data = Column(Text, nullable=False)
    created_at = Column(DateTime, default=func.now(), index=True)

    __table_args__ = (
        Index("ix_generated_contents_student_type", "student_id", "content_type"),
    )

    def to_dict(self) -> Dict[str, Any]:
        data = self.content_data
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                pass
        return {
            "id": self.id,
            "student_id": self.student_id,
            "content_type": self.content_type,
            "topic": self.topic,
            "content_data": data,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
