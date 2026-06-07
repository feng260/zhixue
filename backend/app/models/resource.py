from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Column, String, Integer, DateTime, Text, JSON, Index, func
from app.core.database import Base


class LearningResource(Base):
    __tablename__ = "learning_resources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(512), nullable=False)
    course_name = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(32), nullable=False, index=True)
    content = Column(Text, default="")
    metadata_json = Column(JSON, default=dict)
    difficulty_level = Column(Integer, default=3)
    target_student_id = Column(String(64), nullable=True, index=True)
    generation_prompt = Column(Text, default="")
    vector_id = Column(String(256), nullable=True)
    created_at = Column(DateTime, default=func.now(), index=True)

    __table_args__ = (
        Index("ix_learning_resources_student_course_type", "target_student_id", "course_name", "resource_type"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "course_name": self.course_name,
            "resource_type": self.resource_type,
            "content": self.content,
            "metadata": self.metadata_json or {},
            "difficulty_level": self.difficulty_level,
            "target_student_id": self.target_student_id,
            "generation_prompt": self.generation_prompt,
            "vector_id": self.vector_id,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }