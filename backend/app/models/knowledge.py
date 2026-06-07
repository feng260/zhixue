from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, String, Integer, DateTime, Text, Index, Boolean
from app.core.database import Base


class KnowledgeEntry(Base):
    __tablename__ = "knowledge_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_name = Column(String(128), nullable=False, index=True)
    chapter = Column(String(128), nullable=False, index=True)
    section = Column(String(256), default="", index=True)
    page_number = Column(Integer, default=0)
    title = Column(String(512), default="")
    content = Column(Text, nullable=False)
    content_type = Column(String(32), default="theory")
    keywords = Column(String(512), default="")
    difficulty = Column(Integer, default=3, index=True)
    source = Column(String(256), default="")

    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_knowledge_course_chapter", "course_name", "chapter"),
        Index("ix_knowledge_course_section", "course_name", "section"),
        Index("ix_knowledge_content_type", "course_name", "content_type"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "course_name": self.course_name,
            "chapter": self.chapter,
            "section": self.section,
            "page_number": self.page_number,
            "title": self.title,
            "content": self.content,
            "content_type": self.content_type,
            "keywords": self.keywords.split(",") if self.keywords else [],
            "difficulty": self.difficulty,
            "source": self.source,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def to_search_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "course_name": self.course_name,
            "chapter": self.chapter,
            "section": self.section,
            "title": self.title,
            "content_preview": self.content[:200] + "..." if len(self.content) > 200 else self.content,
            "content_type": self.content_type,
            "difficulty": self.difficulty,
        }
