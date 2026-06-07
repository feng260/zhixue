from datetime import datetime, timedelta, timezone
from typing import Optional
import logging
import os
import secrets
import time
from collections import defaultdict
from threading import Lock

from fastapi import APIRouter, HTTPException, Depends, status, Request
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    validate_username,
    validate_password,
    validate_email,
    get_current_user,
    get_current_user_optional,
    _token_blacklist,
)
from app.models.user import User, UserRole


router = APIRouter(prefix="/api/auth", tags=["auth"])

logger = logging.getLogger(__name__)


class LoginRateLimiter:
    MAX_ATTEMPTS = 5
    WINDOW_SECONDS = 300
    LOCKOUT_SECONDS = 900

    def __init__(self):
        self._attempts: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _clean_old(self, key: str, now: float) -> None:
        cutoff = now - self.WINDOW_SECONDS
        self._attempts[key] = [t for t in self._attempts[key] if t > cutoff]

    def is_locked(self, key: str) -> bool:
        with self._lock:
            now = time.time()
            self._clean_old(key, now)
            return len(self._attempts[key]) >= self.MAX_ATTEMPTS

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = time.time()
            self._clean_old(key, now)
            self._attempts[key].append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def get_remaining_lockout(self, key: str) -> int:
        with self._lock:
            now = time.time()
            self._clean_old(key, now)
            if len(self._attempts[key]) >= self.MAX_ATTEMPTS:
                oldest_in_window = self._attempts[key][0]
                elapsed = now - oldest_in_window
                remaining = self.LOCKOUT_SECONDS - elapsed
                return max(int(remaining), 0)
            return 0


_login_limiter = LoginRateLimiter()


class UserRegisterRequest(BaseModel):
    username: str = Field(..., description="用户名")
    email: EmailStr = Field(..., description="邮箱地址")
    password: str = Field(..., description="密码")
    name: Optional[str] = Field(default="", description="姓名")
    major: Optional[str] = Field(default="", description="专业")
    grade_level: Optional[str] = Field(default="", description="年级")


class UserLoginRequest(BaseModel):
    username: str = Field(..., description="用户名或邮箱")
    password: str = Field(..., description="密码")
    remember_me: bool = Field(default=False, description="记住登录状态")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., description="旧密码")
    new_password: str = Field(..., description="新密码")


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(default=None, description="姓名")
    avatar: Optional[str] = Field(default=None, description="头像URL或Base64")
    major: Optional[str] = Field(default=None, description="专业")
    grade_level: Optional[str] = Field(default=None, description="年级")


class AvatarUploadRequest(BaseModel):
    avatar_data: str = Field(..., description="Base64编码的图片数据")
    content_type: str = Field(default="image/png", description="图片类型")


class PasswordResetRequest(BaseModel):
    email: EmailStr = Field(..., description="邮箱地址")


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., description="重置令牌")
    new_password: str = Field(..., description="新密码")


@router.post("/register", response_model=TokenResponse)
async def register(
    request: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    valid, msg = validate_username(request.username)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    
    valid, msg = validate_password(request.password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    
    valid, msg = validate_email(request.email)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    
    result = await db.execute(
        select(User).where(
            (User.username == request.username) | (User.email == request.email)
        )
    )
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        if existing_user.username == request.username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已被注册",
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册",
            )
    
    user = User(
        username=request.username,
        email=request.email,
        password_hash=hash_password(request.password),
        name=request.name or request.username,
        major=request.major or "",
        grade_level=request.grade_level or "",
        role=UserRole.STUDENT.value,
        is_active=True,
        is_verified=False,
    )
    
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # 为新用户自动创建 free 订阅
    try:
        from app.services.subscription_service import get_subscription_service
        sub_service = get_subscription_service()
        await sub_service.create_free_subscription(user.id)
    except Exception as e:
        logger.warning(f"为新用户创建订阅失败: {e}")

    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    refresh_token = create_refresh_token({"sub": str(user.id), "role": user.role})
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user.to_dict(),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: UserLoginRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    client_ip = http_request.client.host if http_request.client else "unknown"
    rate_limit_key = f"{client_ip}:{request.username}"

    if _login_limiter.is_locked(rate_limit_key):
        remaining = _login_limiter.get_remaining_lockout(rate_limit_key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"登录尝试次数过多，请{remaining}秒后再试",
        )

    result = await db.execute(
        select(User).where(
            (User.username == request.username) | (User.email == request.username)
        )
    )
    user = result.scalar_one_or_none()
    
    if not user:
        _login_limiter.record_failure(rate_limit_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    
    if not verify_password(request.password, user.password_hash):
        _login_limiter.record_failure(rate_limit_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被禁用",
        )

    _login_limiter.clear(rate_limit_key)
    
    user.last_login_at = datetime.now(timezone.utc)
    client_ip = http_request.client.host if http_request.client else ""
    user.last_login_ip = client_ip
    
    await db.commit()
    await db.refresh(user)
    
    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    
    if request.remember_me:
        refresh_token = create_refresh_token(
            {"sub": str(user.id), "role": user.role},
            expires_delta=timedelta(days=30),
        )
    else:
        refresh_token = create_refresh_token({"sub": str(user.id), "role": user.role})
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user.to_dict(),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    payload = decode_token(request.refresh_token)
    
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新令牌",
        )
    
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的令牌内容",
        )
    
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
        )
    
    access_token = create_access_token({"sub": str(user.id), "role": user.role})
    new_refresh_token = create_refresh_token({"sub": str(user.id), "role": user.role})
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user.to_dict(),
    )


@router.get("/me")
async def get_current_user_info(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == int(current_user["student_id"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user.to_dict()


@router.put("/profile")
async def update_profile(
    request: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == int(current_user["student_id"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if request.name is not None:
        user.name = request.name
    if request.avatar is not None:
        user.avatar = request.avatar
    if request.major is not None:
        user.major = request.major
    if request.grade_level is not None:
        user.grade_level = request.grade_level
    
    await db.commit()
    await db.refresh(user)
    
    return {
        "success": True,
        "message": "个人资料已更新",
        "user": user.to_dict(),
    }


@router.post("/avatar")
async def upload_avatar(
    request: AvatarUploadRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    import base64
    allowed_types = ["image/png", "image/jpeg", "image/gif", "image/webp"]
    if request.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的图片类型，支持: {', '.join(allowed_types)}",
        )
    
    try:
        if request.avatar_data.startswith("data:"):
            avatar_str = request.avatar_data.split(",", 1)[1]
        else:
            avatar_str = request.avatar_data
        
        decoded = base64.b64decode(avatar_str)
        max_size = 2 * 1024 * 1024
        if len(decoded) > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="图片大小不能超过2MB",
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的图片数据: {str(e)}",
        )
    
    result = await db.execute(select(User).where(User.id == int(current_user["student_id"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    ext_map = {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/gif": "gif",
        "image/webp": "webp",
    }
    ext = ext_map.get(request.content_type, "png")
    timestamp = int(time.time())
    filename = f"avatar_{user.id}_{timestamp}.{ext}"

    avatar_dir = os.path.join(settings.UPLOAD_DIR, "avatars")
    os.makedirs(avatar_dir, exist_ok=True)

    filepath = os.path.join(avatar_dir, filename)
    with open(filepath, "wb") as f:
        f.write(decoded)

    avatar_url = f"/uploads/avatars/{filename}"
    user.avatar = avatar_url
    
    await db.commit()
    await db.refresh(user)
    
    return {
        "success": True,
        "message": "头像上传成功",
        "avatar": avatar_url,
        "user": user.to_dict(),
    }


@router.post("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == int(current_user["student_id"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if not verify_password(request.old_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="旧密码错误",
        )
    
    valid, msg = validate_password(request.new_password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    
    if request.old_password == request.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与旧密码相同",
        )
    
    user.password_hash = hash_password(request.new_password)
    await db.commit()
    
    return {
        "success": True,
        "message": "密码修改成功",
    }


@router.post("/logout")
async def logout(
    current_user: dict = Depends(get_current_user),
):
    return {
        "success": True,
        "message": "已成功登出，请在客户端清除本地存储的令牌",
    }


class LogoutTokenRequest(BaseModel):
    access_token: str = Field(..., description="需要失效的访问令牌")


@router.post("/logout-token")
async def logout_with_token(
    request: LogoutTokenRequest,
    current_user: dict = Depends(get_current_user),
):
    payload = decode_token(request.access_token)
    if payload:
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and exp:
            _token_blacklist.add(jti, exp)
    return {
        "success": True,
        "message": "已成功登出",
    }


@router.post("/password-reset")
async def request_password_reset(
    request: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()
    
    if not user:
        return {
            "success": True,
            "message": "如果该邮箱已注册，您将收到密码重置邮件",
        }
    
    reset_token = secrets.token_urlsafe(32)
    user.password_reset_token = reset_token
    user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
    
    await db.commit()
    
    logger.info(f"密码重置令牌已生成: user_id={user.id}, token={reset_token[:8]}...")
    
    return {
        "success": True,
        "message": "密码重置功能暂未完全开放（邮件服务未配置），请联系管理员重置密码",
        "hint": "PASSWORD_RESET_EMAIL_NOT_CONFIGURED",
    }


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    request: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.password_reset_token == request.token)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无效的重置令牌",
        )
    
    if user.password_reset_expires and user.password_reset_expires < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="重置令牌已过期",
        )
    
    valid, msg = validate_password(request.new_password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    
    user.password_hash = hash_password(request.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    
    await db.commit()
    
    return {
        "success": True,
        "message": "密码重置成功，请使用新密码登录",
    }


@router.get("/check-username/{username}")
async def check_username(
    username: str,
    db: AsyncSession = Depends(get_db),
):
    valid, msg = validate_username(username)
    if not valid:
        return {"available": False, "message": msg}
    
    result = await db.execute(select(User).where(User.username == username))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        return {"available": False, "message": "用户名已被注册"}
    
    return {"available": True, "message": "用户名可用"}


@router.get("/check-email/{email}")
async def check_email(
    email: str,
    db: AsyncSession = Depends(get_db),
):
    valid, msg = validate_email(email)
    if not valid:
        return {"available": False, "message": msg}
    
    result = await db.execute(select(User).where(User.email == email))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        return {"available": False, "message": "邮箱已被注册"}
    
    return {"available": True, "message": "邮箱可用"}
