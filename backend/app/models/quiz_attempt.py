from datetime import datetime
from typing import Any, Dict

from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Index, func
from app.core.database import Base


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), nullable=False, index=True)
    course_name = Column(String(128), default="", index=True)
    topic = Column(String(256), default="")
    question_id = Column(String(128), nullable=False)
    question_type = Column(String(32), default="single_choice")
    question_content = Column(Text, default="")
    student_answer = Column(Text, default="")
    correct_answer = Column(Text, default="")
    is_correct = Column(Integer, default=0)
    score = Column(Float, default=0.0)
    time_spent_seconds = Column(Integer, default=0)
    feedback = Column(Text, default="")
    created_at = Column(DateTime, default=func.now(), index=True)

    __table_args__ = (
        Index("ix_quiz_attempts_student_course", "student_id", "course_name"),
        Index("ix_quiz_attempts_student_topic", "student_id", "topic"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "course_name": self.course_name,
            "topic": self.topic,
            "question_id": self.question_id,
            "question_type": self.question_type,
            "question_content": self.question_content,
            "student_answer": self.student_answer,
            "correct_answer": self.correct_answer,
            "is_correct": self.is_correct,
            "score": self.score,
            "time_spent_seconds": self.time_spent_seconds,
            "feedback": self.feedback,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
