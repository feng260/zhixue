from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, String, Integer, DateTime, Boolean, JSON, Text, Index, func, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base


class LearningPath(Base):
    __tablename__ = "learning_paths"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    course_name = Column(String(128), nullable=False)
    nodes = Column(JSON, default=list)
    status = Column(String(32), default="in_progress")
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    path_nodes = relationship("LearningPathNode", back_populates="learning_path", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_learning_paths_student_course", "student_id", "course_name"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "course_name": self.course_name,
            "nodes": self.nodes or [],
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }


class LearningPathNode(Base):
    __tablename__ = "learning_path_nodes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index = Column(Integer, nullable=False)
    title = Column(String(256), nullable=False)
    description = Column(Text, default="")
    resource_ids = Column(JSON, default=list)
    estimated_time_minutes = Column(Integer, default=30)
    completed = Column(Boolean, default=False)

    learning_path = relationship("LearningPath", back_populates="path_nodes")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "path_id": self.path_id,
            "order_index": self.order_index,
            "title": self.title,
            "description": self.description,
            "resource_ids": self.resource_ids or [],
            "estimated_time_minutes": self.estimated_time_minutes,
            "completed": self.completed,
        }