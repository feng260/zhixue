from datetime import datetime, timezone
from typing import Dict, Any

from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text
from app.core.database import Base


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    plan = Column(String(32), default="free", nullable=False)  # "free" | "pro"
    status = Column(String(32), default="active", nullable=False)  # "active" | "trial" | "expired" | "cancelled"

    trial_started_at = Column(DateTime, nullable=True)
    trial_expires_at = Column(DateTime, nullable=True)

    current_period_start = Column(DateTime, nullable=True)
    current_period_end = Column(DateTime, nullable=True)

    cancelled_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "plan": self.plan,
            "status": self.status,
            "trial_started_at": self.trial_started_at.isoformat() if self.trial_started_at else None,
            "trial_expires_at": self.trial_expires_at.isoformat() if self.trial_expires_at else None,
            "current_period_start": self.current_period_start.isoformat() if self.current_period_start else None,
            "current_period_end": self.current_period_end.isoformat() if self.current_period_end else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PaymentOrder(Base):
    __tablename__ = "payment_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    order_no = Column(String(64), unique=True, nullable=False, index=True)
    plan = Column(String(64), nullable=False)  # "pro_monthly" | "pro_quarterly" | "pro_yearly"
    amount_cents = Column(Integer, nullable=False)
    original_amount_cents = Column(Integer, nullable=False)
    discount_code = Column(String(64), nullable=True)
    status = Column(String(32), default="pending", nullable=False)  # "pending" | "paid" | "refunded" | "expired"
    payment_method = Column(String(32), nullable=True)  # "alipay" | "wechat"
    payment_transaction_id = Column(String(256), nullable=True)
    paid_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "order_no": self.order_no,
            "plan": self.plan,
            "amount_cents": self.amount_cents,
            "original_amount_cents": self.original_amount_cents,
            "discount_code": self.discount_code,
            "status": self.status,
            "payment_method": self.payment_method,
            "payment_transaction_id": self.payment_transaction_id,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }


class UsageQuota(Base):
    __tablename__ = "usage_quotas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    daily_chat_count = Column(Integer, default=0, nullable=False)
    daily_chat_reset_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    total_knowledge_bases = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "daily_chat_count": self.daily_chat_count,
            "daily_chat_reset_at": self.daily_chat_reset_at.isoformat() if self.daily_chat_reset_at else None,
            "total_knowledge_bases": self.total_knowledge_bases,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    description = Column(Text, default="", nullable=False)
    discount_percent = Column(Integer, nullable=False)  # 0-100
    max_uses = Column(Integer, nullable=True)
    current_uses = Column(Integer, default=0, nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_until = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "code": self.code,
            "description": self.description,
            "discount_percent": self.discount_percent,
            "max_uses": self.max_uses,
            "current_uses": self.current_uses,
            "valid_from": self.valid_from.isoformat() if self.valid_from else None,
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
