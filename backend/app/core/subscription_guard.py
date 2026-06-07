from fastapi import Depends, HTTPException
from app.core.auth import get_current_user
from app.services.subscription_service import get_subscription_service


def require_feature(feature: str):
    """功能门控依赖注入：检查用户是否有权限访问某功能"""
    async def check(current_user: dict = Depends(get_current_user)):
        sub_service = get_subscription_service()
        has_access = await sub_service.check_feature_access(
            int(current_user["student_id"]), feature
        )
        if not has_access:
            raise HTTPException(
                status_code=403,
                detail="此功能需要升级到专业版",
            )
        return True
    return check


async def check_quota(user_id: int, action: str):
    """配额检查辅助函数，返回检查结果"""
    sub_service = get_subscription_service()
    return await sub_service.check_and_increment_quota(user_id, action)
