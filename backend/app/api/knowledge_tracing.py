import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.knowledge_tracing_service import kt_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/kt", tags=["knowledge_tracing"])


class KTUpdateRequest(BaseModel):
    knowledge_id: str = Field(..., description="知识点ID")
    correct: bool = Field(..., description="是否答对")
    course_name: str = Field(default="", description="课程名称")
    knowledge_title: str = Field(default="", description="知识点标题")


class KTPredictRequest(BaseModel):
    knowledge_ids: List[str] = Field(..., description="知识点ID列表")


@router.post("/{student_id}/update")
async def update_knowledge_state(
    student_id: str,
    request: KTUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await kt_service.update_state(
        db=db,
        student_id=student_id,
        knowledge_id=request.knowledge_id,
        correct=request.correct,
        course_name=request.course_name,
        knowledge_title=request.knowledge_title,
    )
    return {"success": True, "state": result}


@router.get("/{student_id}/state/{knowledge_id}")
async def get_knowledge_state(
    student_id: str,
    knowledge_id: str,
    db: AsyncSession = Depends(get_db),
):
    state = await kt_service.get_state(
        db=db,
        student_id=student_id,
        knowledge_id=knowledge_id,
    )
    if state is None:
        raise HTTPException(status_code=404, detail="该知识点状态未找到")
    return {"state": state}


@router.get("/{student_id}/weak")
async def get_weak_knowledge(
    student_id: str,
    threshold: float = Query(default=0.5, ge=0.0, le=1.0, description="掌握概率阈值"),
    db: AsyncSession = Depends(get_db),
):
    weak_points = await kt_service.get_weak_knowledge(
        db=db,
        student_id=student_id,
        threshold=threshold,
    )
    return {
        "student_id": student_id,
        "threshold": threshold,
        "weak_count": len(weak_points),
        "weak_points": weak_points,
    }


@router.get("/{student_id}/heatmap")
async def get_knowledge_heatmap(
    student_id: str,
    db: AsyncSession = Depends(get_db),
):
    heatmap = await kt_service.get_knowledge_heatmap(
        db=db,
        student_id=student_id,
    )
    return heatmap


@router.post("/{student_id}/predict")
async def predict_performance(
    student_id: str,
    request: KTPredictRequest,
    db: AsyncSession = Depends(get_db),
):
    prediction = await kt_service.predict_performance(
        db=db,
        student_id=student_id,
        knowledge_ids=request.knowledge_ids,
    )
    return prediction
