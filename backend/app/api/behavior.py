"""学习行为跟踪 API"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.services.behavior_service import get_behavior_tracker, shutdown_behavior_tracker

router = APIRouter(prefix="/api/behavior", tags=["behavior"])


class TrackEventRequest(BaseModel):
    event_type: str = Field(..., max_length=64, description="事件类型")
    student_id: str = Field(..., max_length=64, description="学生ID")
    data: dict = Field(default={}, description="事件附加数据")


class HeartbeatRequest(BaseModel):
    student_id: str = Field(..., max_length=64, description="学生ID")
    page: str = Field(default="", max_length=256, description="当前页面")
    data: dict = Field(default={}, description="附加数据")


@router.post("/track")
async def track_event(
    request: TrackEventRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")

    tracker = get_behavior_tracker()
    event = tracker.track_event(request.student_id, request.event_type, request.data)
    return {
        "success": True,
        "event": {
            "event_type": event.event_type,
            "student_id": event.student_id,
            "timestamp": event.timestamp.isoformat(),
        },
    }


@router.get("/{student_id}/stats")
async def get_student_stats(
    student_id: str,
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")

    tracker = get_behavior_tracker()
    stats = tracker.get_student_stats(student_id)
    # 将 datetime 序列化为字符串
    if stats.get("last_active"):
        stats["last_active"] = stats["last_active"].isoformat()
    return {"student_id": student_id, "stats": stats}


@router.get("/{student_id}/events")
async def get_student_events(
    student_id: str,
    event_type: Optional[str] = None,
    limit: int = 100,
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")

    tracker = get_behavior_tracker()
    events = tracker.get_student_events(student_id, event_type=event_type, limit=limit)
    return {
        "student_id": student_id,
        "events": [
            {
                "event_type": e.event_type,
                "data": e.data,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in events
        ],
        "total": len(events),
    }


@router.post("/heartbeat")
async def track_heartbeat(
    request: HeartbeatRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")

    tracker = get_behavior_tracker()
    heartbeat_data = request.data
    if request.page:
        heartbeat_data["page"] = request.page
    event = tracker.track_heartbeat(request.student_id, heartbeat_data)
    return {
        "success": True,
        "event": {
            "event_type": event.event_type,
            "student_id": event.student_id,
            "timestamp": event.timestamp.isoformat(),
        },
    }
