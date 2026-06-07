import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.services.cat_service import CATService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cat", tags=["cat"])


class StartTestRequest(BaseModel):
    course_name: str = Field(..., description="课程名称")
    topic: str = Field(default="", description="测试主题")


class SubmitCATAnswerRequest(BaseModel):
    question_id: str = Field(..., description="题目ID")
    answer: str = Field(..., description="学生答案")


@router.post("/{student_id}/start")
async def start_adaptive_test(
    student_id: str,
    request: StartTestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    service = CATService(db)
    result = await service.start_adaptive_test(
        student_id=student_id,
        course_name=request.course_name,
        topic=request.topic,
    )
    return result


@router.get("/session/{session_id}/next")
async def get_next_question(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    service = CATService(db)
    result = await service.get_next_question(session_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    return result


@router.post("/session/{session_id}/answer")
async def submit_answer(
    session_id: str,
    request: SubmitCATAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    service = CATService(db)
    result = await service.submit_answer(
        session_id=session_id,
        question_id=request.question_id,
        answer=request.answer,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return result


@router.get("/session/{session_id}/result")
async def get_test_result(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    service = CATService(db)
    result = await service.get_test_result(session_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    return result
