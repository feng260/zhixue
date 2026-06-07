from datetime import datetime, timezone
from typing import Any, Dict, Optional
from enum import Enum

from sqlalchemy import Column, String, Integer, DateTime, Boolean, Text
from app.core.database import Base


class UserRole(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(128), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(32), default=UserRole.STUDENT.value, nullable=False)
    
    name = Column(String(128), default="")
    avatar = Column(String(512), default="")
    major = Column(String(256), default="")
    grade_level = Column(String(64), default="")
    
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    
    last_login_at = Column(DateTime, nullable=True)
    last_login_ip = Column(String(64), default="")
    
    password_reset_token = Column(String(256), nullable=True)
    password_reset_expires = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role": self.role,
            "name": self.name or self.username,
            "avatar": self.avatar,
            "major": self.major,
            "grade_level": self.grade_level,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "name": self.name or self.username,
            "avatar": self.avatar,
            "role": self.role,
        }
