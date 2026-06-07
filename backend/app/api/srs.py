import logging
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.srs_service import srs_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/srs", tags=["srs"])


class ReviewRequest(BaseModel):
    knowledge_id: int = Field(..., description="知识点ID")
    rating: int = Field(..., ge=1, le=4, description="评分: 1(Again), 2(Hard), 3(Good), 4(Easy)")
    course_name: str = Field(default="", description="课程名称")
    knowledge_title: str = Field(default="", description="知识点标题")


@router.get("/{student_id}/due")
async def get_due_reviews(
    student_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    due_list = await srs_service.get_due_reviews(db, student_id, limit)
    return {"student_id": student_id, "due_count": len(due_list), "due_reviews": due_list}


@router.post("/{student_id}/review")
async def submit_review(
    student_id: str,
    request: ReviewRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await srs_service.review(
            db,
            student_id,
            request.knowledge_id,
            request.rating,
            request.course_name,
            request.knowledge_title,
        )
        return {"student_id": student_id, "review": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{student_id}/stats")
async def get_memory_stats(
    student_id: str,
    db: AsyncSession = Depends(get_db),
):
    stats = await srs_service.get_memory_stats(db, student_id)
    return {"student_id": student_id, "stats": stats}
