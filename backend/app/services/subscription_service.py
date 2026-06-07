import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.models.subscription import Subscription, PaymentOrder, UsageQuota, PromoCode

logger = logging.getLogger(__name__)

FEATURE_LIMITS = {
    "free": {
        "max_knowledge_bases": 3,
        "daily_chat_limit": 20,
        "learning_path": False,
        "evaluation": False,
        "resource_generation": False,
        "knowledge_graph_edit": False,
        "mind_map": False,
        "profile_visualization": "basic",
    },
    "pro": {
        "max_knowledge_bases": -1,  # 无限
        "daily_chat_limit": -1,  # 无限
        "learning_path": True,
        "evaluation": True,
        "resource_generation": True,
        "knowledge_graph_edit": True,
        "mind_map": True,
        "profile_visualization": "full",
    },
}

PRICING = {
    "pro_monthly": {"amount_cents": 1990, "duration_days": 30, "label": "月度会员"},
    "pro_quarterly": {"amount_cents": 4990, "duration_days": 90, "label": "季度会员"},
    "pro_yearly": {"amount_cents": 15900, "duration_days": 365, "label": "年度会员"},
}


class SubscriptionService:
    """订阅服务：管理用户订阅、配额和功能门控"""

    async def get_subscription(self, user_id: int) -> Optional[Dict[str, Any]]:
        """获取用户订阅状态"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            sub = result.scalar_one_or_none()
            if not sub:
                return None
            return sub.to_dict()

    async def get_or_create_subscription(self, user_id: int) -> Dict[str, Any]:
        """获取或创建用户订阅（默认 free）"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            sub = result.scalar_one_or_none()
            if sub:
                return sub.to_dict()

            sub = Subscription(
                user_id=user_id,
                plan="free",
                status="active",
            )
            session.add(sub)
            await session.commit()
            await session.refresh(sub)
            return sub.to_dict()

    async def create_free_subscription(self, user_id: int) -> Dict[str, Any]:
        """为新用户创建 free 订阅"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            existing = result.scalar_one_or_none()
            if existing:
                return existing.to_dict()

            sub = Subscription(
                user_id=user_id,
                plan="free",
                status="active",
            )
            session.add(sub)

            # 同时创建配额记录
            quota = UsageQuota(user_id=user_id)
            session.add(quota)

            await session.commit()
            await session.refresh(sub)
            return sub.to_dict()

    async def create_trial(self, user_id: int) -> Dict[str, Any]:
        """为新用户激活7天试用"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            sub = result.scalar_one_or_none()

            now = datetime.now(timezone.utc)

            if not sub:
                sub = Subscription(
                    user_id=user_id,
                    plan="pro",
                    status="trial",
                    trial_started_at=now,
                    trial_expires_at=now + timedelta(days=7),
                    current_period_start=now,
                    current_period_end=now + timedelta(days=7),
                )
                session.add(sub)
            else:
                if sub.status == "trial":
                    return {"error": "已经处于试用状态"}
                if sub.plan == "pro" and sub.status == "active":
                    return {"error": "已经是专业版用户，无需试用"}
                sub.plan = "pro"
                sub.status = "trial"
                sub.trial_started_at = now
                sub.trial_expires_at = now + timedelta(days=7)
                sub.current_period_start = now
                sub.current_period_end = now + timedelta(days=7)

            await session.commit()
            await session.refresh(sub)
            return sub.to_dict()

    async def check_feature_access(self, user_id: int, feature: str) -> bool:
        """检查用户是否有权限访问某功能"""
        sub_data = await self.get_or_create_subscription(user_id)
        plan = self._effective_plan(sub_data)
        limits = FEATURE_LIMITS.get(plan, FEATURE_LIMITS["free"])

        if feature not in limits:
            return True

        value = limits[feature]
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value == -1:
            return True
        if isinstance(value, str):
            return True
        return bool(value)

    async def check_and_increment_quota(self, user_id: int, action: str) -> Dict[str, Any]:
        """检查并增加配额使用，返回是否允许和剩余配额"""
        sub_data = await self.get_or_create_subscription(user_id)
        plan = self._effective_plan(sub_data)
        limits = FEATURE_LIMITS.get(plan, FEATURE_LIMITS["free"])

        async with async_session_maker() as session:
            result = await session.execute(
                select(UsageQuota).where(UsageQuota.user_id == user_id)
            )
            quota = result.scalar_one_or_none()

            if not quota:
                quota = UsageQuota(user_id=user_id)
                session.add(quota)
                await session.commit()
                await session.refresh(quota)

            now = datetime.now(timezone.utc)

            # 每日重置检查
            if quota.daily_chat_reset_at and quota.daily_chat_reset_at.date() < now.date():
                quota.daily_chat_count = 0
                quota.daily_chat_reset_at = now

            if action == "daily_chat":
                limit = limits.get("daily_chat_limit", 20)
                if limit == -1:
                    # Pro 用户无限
                    quota.daily_chat_count += 1
                    await session.commit()
                    return {"allowed": True, "remaining": -1, "limit": -1}

                if quota.daily_chat_count >= limit:
                    return {"allowed": False, "remaining": 0, "limit": limit}

                quota.daily_chat_count += 1
                await session.commit()
                remaining = limit - quota.daily_chat_count
                return {"allowed": True, "remaining": remaining, "limit": limit}

            if action == "knowledge_base_upload":
                limit = limits.get("max_knowledge_bases", 3)
                if limit == -1:
                    return {"allowed": True, "remaining": -1, "limit": -1}

                if quota.total_knowledge_bases >= limit:
                    return {"allowed": False, "remaining": 0, "limit": limit}

                quota.total_knowledge_bases += 1
                await session.commit()
                remaining = limit - quota.total_knowledge_bases
                return {"allowed": True, "remaining": remaining, "limit": limit}

            return {"allowed": True, "remaining": -1, "limit": -1}

    async def activate_subscription(
        self, user_id: int, plan: str, duration_days: int
    ) -> Dict[str, Any]:
        """激活订阅"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            sub = result.scalar_one_or_none()

            now = datetime.now(timezone.utc)

            if not sub:
                sub = Subscription(
                    user_id=user_id,
                    plan="pro",
                    status="active",
                    current_period_start=now,
                    current_period_end=now + timedelta(days=duration_days),
                )
                session.add(sub)
            else:
                # 如果当前有未过期的订阅，从当前结束时间续期
                period_start = now
                if sub.current_period_end and sub.current_period_end > now:
                    period_start = sub.current_period_end

                sub.plan = "pro"
                sub.status = "active"
                sub.current_period_start = period_start
                sub.current_period_end = period_start + timedelta(days=duration_days)
                sub.cancelled_at = None

            await session.commit()
            await session.refresh(sub)
            return sub.to_dict()

    async def cancel_subscription(self, user_id: int) -> Dict[str, Any]:
        """取消订阅，保留到当前周期结束"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(Subscription).where(Subscription.user_id == user_id)
            )
            sub = result.scalar_one_or_none()

            if not sub:
                return {"error": "未找到订阅记录"}

            if sub.plan != "pro":
                return {"error": "当前不是专业版订阅"}

            sub.cancelled_at = datetime.now(timezone.utc)
            # 订阅在当前周期结束后降级为 free
            await session.commit()
            await session.refresh(sub)
            return sub.to_dict()

    async def apply_promo_code(self, code: str) -> Dict[str, Any]:
        """验证优惠码"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(PromoCode).where(PromoCode.code == code)
            )
            promo = result.scalar_one_or_none()

            if not promo:
                return {"valid": False, "error": "优惠码不存在"}

            now = datetime.now(timezone.utc)

            if now < promo.valid_from:
                return {"valid": False, "error": "优惠码尚未生效"}

            if now > promo.valid_until:
                return {"valid": False, "error": "优惠码已过期"}

            if promo.max_uses is not None and promo.current_uses >= promo.max_uses:
                return {"valid": False, "error": "优惠码已达到使用上限"}

            return {
                "valid": True,
                "discount_percent": promo.discount_percent,
                "description": promo.description,
            }

    async def increment_promo_usage(self, code: str) -> None:
        """增加优惠码使用次数"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(PromoCode).where(PromoCode.code == code)
            )
            promo = result.scalar_one_or_none()
            if promo:
                promo.current_uses += 1
                await session.commit()

    async def create_order(
        self,
        user_id: int,
        plan_key: str,
        discount_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """创建支付订单"""
        if plan_key not in PRICING:
            return {"error": "无效的套餐"}

        pricing = PRICING[plan_key]
        original_amount = pricing["amount_cents"]
        discount_percent = 0

        if discount_code:
            promo_result = await self.apply_promo_code(discount_code)
            if promo_result.get("valid"):
                discount_percent = promo_result["discount_percent"]

        amount = original_amount - (original_amount * discount_percent // 100)

        now = datetime.now(timezone.utc)
        order_no = f"ORD{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"

        async with async_session_maker() as session:
            order = PaymentOrder(
                user_id=user_id,
                order_no=order_no,
                plan=plan_key,
                amount_cents=amount,
                original_amount_cents=original_amount,
                discount_code=discount_code,
                status="pending",
                expires_at=now + timedelta(minutes=30),
            )
            session.add(order)
            await session.commit()
            await session.refresh(order)
            return order.to_dict()

    async def verify_payment(
        self,
        order_no: str,
        payment_method: str,
        transaction_id: str,
    ) -> Dict[str, Any]:
        """验证支付（模拟实现，TODO: 对接真实支付）"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(PaymentOrder).where(PaymentOrder.order_no == order_no)
            )
            order = result.scalar_one_or_none()

            if not order:
                return {"error": "订单不存在"}

            if order.status != "pending":
                return {"error": f"订单状态异常: {order.status}"}

            now = datetime.now(timezone.utc)

            if order.expires_at and now > order.expires_at.replace(tzinfo=timezone.utc):
                order.status = "expired"
                await session.commit()
                return {"error": "订单已过期"}

            # TODO: 对接支付宝/微信支付验证
            # 模拟支付成功
            order.status = "paid"
            order.payment_method = payment_method
            order.payment_transaction_id = transaction_id
            order.paid_at = now

            # 激活订阅
            pricing = PRICING.get(order.plan)
            if pricing:
                sub_result = await session.execute(
                    select(Subscription).where(Subscription.user_id == order.user_id)
                )
                sub = sub_result.scalar_one_or_none()

                period_start = now
                if sub and sub.current_period_end and sub.current_period_end > now:
                    period_start = sub.current_period_end

                if not sub:
                    sub = Subscription(
                        user_id=order.user_id,
                        plan="pro",
                        status="active",
                        current_period_start=period_start,
                        current_period_end=period_start + timedelta(days=pricing["duration_days"]),
                    )
                    session.add(sub)
                else:
                    sub.plan = "pro"
                    sub.status = "active"
                    sub.current_period_start = period_start
                    sub.current_period_end = period_start + timedelta(days=pricing["duration_days"])
                    sub.cancelled_at = None

            # 增加优惠码使用次数
            if order.discount_code:
                promo_result = await session.execute(
                    select(PromoCode).where(PromoCode.code == order.discount_code)
                )
                promo = promo_result.scalar_one_or_none()
                if promo:
                    promo.current_uses += 1

            await session.commit()
            await session.refresh(order)
            return order.to_dict()

    async def get_usage_quota(self, user_id: int) -> Dict[str, Any]:
        """获取用户配额信息"""
        async with async_session_maker() as session:
            result = await session.execute(
                select(UsageQuota).where(UsageQuota.user_id == user_id)
            )
            quota = result.scalar_one_or_none()

            if not quota:
                quota = UsageQuota(user_id=user_id)
                session.add(quota)
                await session.commit()
                await session.refresh(quota)

            return quota.to_dict()

    async def get_full_status(self, user_id: int) -> Dict[str, Any]:
        """获取完整订阅状态（订阅 + 配额 + 功能限制）"""
        sub_data = await self.get_or_create_subscription(user_id)
        quota_data = await self.get_usage_quota(user_id)
        plan = self._effective_plan(sub_data)
        limits = FEATURE_LIMITS.get(plan, FEATURE_LIMITS["free"])

        return {
            "subscription": sub_data,
            "quota": quota_data,
            "plan": plan,
            "limits": limits,
        }

    def _effective_plan(self, sub_data: Dict[str, Any]) -> str:
        """计算用户当前有效的套餐等级"""
        if not sub_data:
            return "free"

        plan = sub_data.get("plan", "free")
        status = sub_data.get("status", "active")

        if plan != "pro":
            return "free"

        # Pro 订阅需要检查是否过期
        if status == "cancelled":
            # 取消的订阅在当前周期结束前仍然有效
            period_end = sub_data.get("current_period_end")
            if period_end:
                end_dt = datetime.fromisoformat(period_end) if isinstance(period_end, str) else period_end
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) > end_dt:
                    return "free"
            return "pro"

        if status == "trial":
            trial_expires = sub_data.get("trial_expires_at")
            if trial_expires:
                exp_dt = datetime.fromisoformat(trial_expires) if isinstance(trial_expires, str) else trial_expires
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) > exp_dt:
                    return "free"
            return "pro"

        if status == "expired":
            return "free"

        if status == "active":
            period_end = sub_data.get("current_period_end")
            if period_end:
                end_dt = datetime.fromisoformat(period_end) if isinstance(period_end, str) else period_end
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) > end_dt:
                    return "free"
            return "pro"

        return "free"


_subscription_service: Optional[SubscriptionService] = None


def get_subscription_service() -> SubscriptionService:
    global _subscription_service
    if _subscription_service is None:
        _subscription_service = SubscriptionService()
    return _subscription_service
