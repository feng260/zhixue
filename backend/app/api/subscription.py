import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.services.subscription_service import get_subscription_service, PRICING

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/subscription", tags=["subscription"])


class TrialRequest(BaseModel):
    pass


class CreateOrderRequest(BaseModel):
    plan: str = Field(..., description="套餐: pro_monthly | pro_quarterly | pro_yearly")
    discount_code: Optional[str] = Field(default=None, description="优惠码")


class VerifyPaymentRequest(BaseModel):
    order_no: str = Field(..., description="订单号")
    payment_method: str = Field(default="alipay", description="支付方式: alipay | wechat")
    transaction_id: str = Field(default="", description="支付交易ID")


class CancelRequest(BaseModel):
    pass


class PromoRequest(BaseModel):
    code: str = Field(..., description="优惠码")


@router.get("/status")
async def get_subscription_status(
    current_user: dict = Depends(get_current_user),
):
    """获取当前订阅状态和配额"""
    user_id = int(current_user["student_id"])
    sub_service = get_subscription_service()
    status_data = await sub_service.get_full_status(user_id)
    return status_data


@router.post("/trial")
async def activate_trial(
    request: TrialRequest,
    current_user: dict = Depends(get_current_user),
):
    """激活试用"""
    user_id = int(current_user["student_id"])
    sub_service = get_subscription_service()
    result = await sub_service.create_trial(user_id)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {"success": True, "subscription": result}


@router.post("/create-order")
async def create_order(
    request: CreateOrderRequest,
    current_user: dict = Depends(get_current_user),
):
    """创建支付订单"""
    if request.plan not in PRICING:
        raise HTTPException(status_code=400, detail="无效的套餐类型")

    user_id = int(current_user["student_id"])
    sub_service = get_subscription_service()
    result = await sub_service.create_order(user_id, request.plan, request.discount_code)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {"success": True, "order": result}


@router.post("/verify-payment")
async def verify_payment(
    request: VerifyPaymentRequest,
    current_user: dict = Depends(get_current_user),
):
    """验证支付（模拟，实际对接支付宝/微信）"""
    user_id = int(current_user["student_id"])
    sub_service = get_subscription_service()

    transaction_id = request.transaction_id or f"SIM_{request.order_no}"

    result = await sub_service.verify_payment(
        request.order_no,
        request.payment_method,
        transaction_id,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {"success": True, "order": result}


@router.post("/cancel")
async def cancel_subscription(
    request: CancelRequest,
    current_user: dict = Depends(get_current_user),
):
    """取消订阅"""
    user_id = int(current_user["student_id"])
    sub_service = get_subscription_service()
    result = await sub_service.cancel_subscription(user_id)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {"success": True, "subscription": result}


@router.post("/promo")
async def verify_promo_code(
    request: PromoRequest,
    current_user: dict = Depends(get_current_user),
):
    """验证优惠码"""
    sub_service = get_subscription_service()
    result = await sub_service.apply_promo_code(request.code)

    if not result.get("valid"):
        raise HTTPException(status_code=400, detail=result.get("error", "优惠码无效"))

    return result


@router.get("/pricing")
async def get_pricing():
    """获取定价信息"""
    return {
        "plans": PRICING,
        "features": {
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
                "max_knowledge_bases": -1,
                "daily_chat_limit": -1,
                "learning_path": True,
                "evaluation": True,
                "resource_generation": True,
                "knowledge_graph_edit": True,
                "mind_map": True,
                "profile_visualization": "full",
            },
        },
    }
