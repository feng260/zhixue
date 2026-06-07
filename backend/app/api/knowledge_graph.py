import asyncio
import logging
from typing import Dict, Any

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.services.knowledge_graph_service import get_kg_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/kg", tags=["knowledge-graph"])


@router.get("/{course_name}/graph")
async def get_knowledge_graph(
    course_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    kg_service = get_kg_service()
    graph = await kg_service.get_graph(course_name)
    return graph


@router.get("/{course_name}/gaps/{student_id}")
async def get_knowledge_gaps(
    course_name: str,
    student_id: str,
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    kg_service = get_kg_service()
    gaps = await kg_service.find_knowledge_gaps(student_id, course_name)
    return gaps


@router.post("/{course_name}/build")
async def build_knowledge_graph(
    course_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    kg_service = get_kg_service()
    result = await kg_service.build_graph_from_kb(course_name, student_id=current_user["student_id"])

    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "构建失败"))

    return result
