import json
from datetime import datetime
from typing import Any, Dict

from sqlalchemy import Column, String, Integer, DateTime, Text, JSON, Index, func
from app.core.database import Base


class BehaviorEventModel(Base):
    __tablename__ = "behavior_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    data = Column(JSON, default=dict)
    created_at = Column(DateTime, default=func.now(), index=True)

    __table_args__ = (
        Index("ix_behavior_events_student_type", "student_id", "event_type"),
        Index("ix_behavior_events_student_created", "student_id", "created_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "event_type": self.event_type,
            "data": self.data or {},
            "timestamp": self.created_at.isoformat() if self.created_at else "",
        }
