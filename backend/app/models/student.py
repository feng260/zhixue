import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Index, func, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.core.database import Base


class ReviewCard(Base):
    __tablename__ = "review_cards"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    knowledge_id = Column(Integer, nullable=False)
    course_name = Column(String(128), default="")
    knowledge_title = Column(String(512), default="")
    difficulty = Column(Float, default=0.0)
    stability = Column(Float, default=0.0)
    retrievability = Column(Float, default=1.0)
    reps = Column(Integer, default=0)
    lapses = Column(Integer, default=0)
    last_review = Column(DateTime, nullable=True)
    next_review = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_review_cards_student_knowledge", "student_id", "knowledge_id", unique=True),
        Index("ix_review_cards_student_next_review", "student_id", "next_review"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "knowledge_id": self.knowledge_id,
            "course_name": self.course_name,
            "knowledge_title": self.knowledge_title,
            "difficulty": self.difficulty,
            "stability": self.stability,
            "retrievability": self.retrievability,
            "reps": self.reps,
            "lapses": self.lapses,
            "last_review": self.last_review.isoformat() if self.last_review else None,
            "next_review": self.next_review.isoformat() if self.next_review else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class KnowledgeState(Base):
    __tablename__ = "knowledge_states"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    knowledge_id = Column(String(256), nullable=False)
    course_name = Column(String(128), default="", index=True)
    knowledge_title = Column(String(512), default="")
    p_known = Column(Float, default=0.2, nullable=False)
    p_learn = Column(Float, default=0.1, nullable=False)
    p_guess = Column(Float, default=0.25, nullable=False)
    p_slip = Column(Float, default=0.2, nullable=False)
    total_attempts = Column(Integer, default=0, nullable=False)
    correct_attempts = Column(Integer, default=0, nullable=False)
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())
    created_at = Column(DateTime, default=func.now())

    __table_args__ = (
        UniqueConstraint("student_id", "knowledge_id", name="uq_student_knowledge"),
        Index("ix_knowledge_states_student_course", "student_id", "course_name"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "knowledge_id": self.knowledge_id,
            "course_name": self.course_name,
            "knowledge_title": self.knowledge_title,
            "p_known": self.p_known,
            "p_learn": self.p_learn,
            "p_guess": self.p_guess,
            "p_slip": self.p_slip,
            "total_attempts": self.total_attempts,
            "correct_attempts": self.correct_attempts,
            "last_updated": self.last_updated.isoformat() if self.last_updated else "",
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(128), default="")
    major = Column(String(256), default="", index=True)
    grade_level = Column(String(64), default="", index=True)
    target_courses = Column(JSON, default=list)
    learning_goals = Column(JSON, default=list)
    knowledge_base_level = Column(JSON, default=dict)
    cognitive_style = Column(String(32), default="visual")
    error_prone_areas = Column(JSON, default=list)
    learning_pace = Column(String(16), default="moderate")
    preferred_resource_types = Column(JSON, default=list)
    strengths = Column(JSON, default=list)
    weaknesses = Column(JSON, default=list)
    interests = Column(JSON, default=list)
    learning_history = Column(JSON, default=list)
    weekly_study_hours = Column(Float, default=0.0)
    interaction_count = Column(Integer, default=0)
    total_resources_generated = Column(Integer, default=0)
    notes = Column(Text, default="")
    asked_dimensions = Column(JSON, default=list)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_student_profiles_student_id_created_at", "student_id", "created_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "name": self.name,
            "major": self.major,
            "grade_level": self.grade_level,
            "target_courses": self.target_courses or [],
            "learning_goals": self.learning_goals or [],
            "knowledge_base_level": self.knowledge_base_level or {},
            "cognitive_style": self.cognitive_style,
            "error_prone_areas": self.error_prone_areas or [],
            "learning_pace": self.learning_pace,
            "preferred_resource_types": self.preferred_resource_types or [],
            "strengths": self.strengths or [],
            "weaknesses": self.weaknesses or [],
            "interests": self.interests or [],
            "learning_history": self.learning_history or [],
            "weekly_study_hours": self.weekly_study_hours,
            "interaction_count": self.interaction_count,
            "total_resources_generated": self.total_resources_generated,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "updated_at": self.updated_at.isoformat() if self.updated_at else "",
        }

    @classmethod
    def from_dict(cls, student_id: str, data: Dict[str, Any]) -> "StudentProfile":
        return cls(
            student_id=student_id,
            name=data.get("name", ""),
            major=data.get("major", ""),
            grade_level=data.get("grade_level", ""),
            target_courses=data.get("target_courses", []),
            learning_goals=data.get("learning_goals", []),
            knowledge_base_level=data.get("knowledge_base_level", {}),
            cognitive_style=data.get("cognitive_style", "visual"),
            error_prone_areas=data.get("error_prone_areas", []),
            learning_pace=data.get("learning_pace", "moderate"),
            preferred_resource_types=data.get("preferred_resource_types", []),
            strengths=data.get("strengths", []),
            weaknesses=data.get("weaknesses", []),
            interests=data.get("interests", []),
            learning_history=data.get("learning_history", []),
            weekly_study_hours=data.get("weekly_study_hours", 0.0),
            interaction_count=data.get("interaction_count", 0),
            total_resources_generated=data.get("total_resources_generated", 0),
            notes=data.get("notes", ""),
        )


class CATSession(Base):
    __tablename__ = "cat_sessions"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), nullable=False, index=True)
    course_name = Column(String(128), default="", index=True)
    topic = Column(String(256), default="")
    current_theta = Column(Float, default=0.0)
    se = Column(Float, default=1.0)
    status = Column(String(32), default="active", index=True)
    created_at = Column(DateTime, default=func.now())

    __table_args__ = (
        Index("ix_cat_sessions_student_course", "student_id", "course_name"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "course_name": self.course_name,
            "topic": self.topic,
            "current_theta": self.current_theta,
            "se": self.se,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }


class CATResponse(Base):
    __tablename__ = "cat_responses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), nullable=False, index=True)
    question_id = Column(String(128), nullable=False)
    correct = Column(Integer, default=0)
    theta_before = Column(Float, default=0.0)
    theta_after = Column(Float, default=0.0)
    info = Column(Float, default=0.0)

    __table_args__ = (
        Index("ix_cat_responses_session", "session_id"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "question_id": self.question_id,
            "correct": self.correct,
            "theta_before": self.theta_before,
            "theta_after": self.theta_after,
            "info": self.info,
        }


class KnowledgeNodeModel(Base):
    __tablename__ = "knowledge_nodes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_name = Column(String(128), nullable=False, index=True)
    node_id = Column(String(256), nullable=False)
    title = Column(String(512), nullable=False)
    description = Column(Text, default="")
    node_type = Column(String(64), default="concept")
    created_at = Column(DateTime, default=func.now())

    __table_args__ = (
        UniqueConstraint("course_name", "node_id", name="uq_kg_node_course_node"),
        Index("ix_kg_nodes_course", "course_name"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "course_name": self.course_name,
            "node_id": self.node_id,
            "title": self.title,
            "description": self.description,
            "node_type": self.node_type,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }


class KnowledgeEdgeModel(Base):
    __tablename__ = "knowledge_edges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(Integer, ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    target_id = Column(Integer, ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    relation_type = Column(String(64), nullable=False)
    weight = Column(Float, default=1.0)
    created_at = Column(DateTime, default=func.now())

    source_node = relationship("KnowledgeNodeModel", foreign_keys=[source_id])
    target_node = relationship("KnowledgeNodeModel", foreign_keys=[target_id])

    __table_args__ = (
        Index("ix_kg_edges_source_target", "source_id", "target_id"),
        Index("ix_kg_edges_relation", "relation_type"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation_type": self.relation_type,
            "weight": self.weight,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
