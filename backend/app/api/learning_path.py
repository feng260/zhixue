import asyncio
import json
import uuid
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db, async_session_maker
from app.core.subscription_guard import require_feature
from app.models.chat import GeneratedContent
from app.models.student import StudentProfile
from app.agents.path_agent import PathPlanningAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/learning-path", tags=["learning-path"])

_path_executor = ThreadPoolExecutor(max_workers=2)
_path_agent: Optional[PathPlanningAgent] = None


def get_path_agent() -> PathPlanningAgent:
    global _path_agent
    if _path_agent is None:
        _path_agent = PathPlanningAgent()
    return _path_agent


class LearningPathGenerateRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    course_name: str = Field(..., description="课程名称")
    goal: str = Field(default="", description="学习目标")


class ProgressUpdateRequest(BaseModel):
    node_id: str = Field(..., description="节点ID")
    status: str = Field(..., description="状态: completed, in_progress, not_started")
    score: Optional[float] = Field(default=None, description="得分")
    time_spent: Optional[int] = Field(default=None, description="学习时间（秒）")


async def _get_student_profile(db: AsyncSession, student_id: str) -> Dict[str, Any]:
    """从数据库加载学生画像数据"""
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return {}
    
    return {
        "student_id": profile.student_id,
        "name": profile.name or "",
        "cognitive_style": profile.cognitive_style or "",
        "learning_pace": profile.learning_pace or "",
        "major": profile.major or "",
        "grade_level": profile.grade_level or "",
        "strengths": profile.strengths or [],
        "weaknesses": profile.weaknesses or [],
        "preferred_resource_types": profile.preferred_resource_types or [],
        "knowledge_base_level": profile.knowledge_base_level or "",
        "target_courses": profile.target_courses or [],
        "learning_goals": profile.learning_goals or [],
        "weak_concepts": profile.weaknesses or [],
        "knowledge_base": {
            "level": profile.knowledge_base_level or "medium",
            "weak_concepts": profile.weaknesses or [],
        },
        "learning_time_per_week": profile.interaction_count or 0,
    }


async def _get_path_from_db(
    session: AsyncSession, student_id: str, course_name: str
) -> Optional[Dict[str, Any]]:
    stmt = select(GeneratedContent).where(
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type == "path",
        GeneratedContent.topic == course_name,
    )
    result = await session.execute(stmt)
    record = result.scalar_one_or_none()
    if record:
        return json.loads(record.content_data)
    return None


async def _get_all_paths_for_student(
    session: AsyncSession, student_id: str
) -> List[Dict[str, Any]]:
    stmt = select(GeneratedContent).where(
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type == "path",
    )
    result = await session.execute(stmt)
    records = result.scalars().all()
    return [json.loads(r.content_data) for r in records]


async def _save_path_to_db(
    session: AsyncSession,
    student_id: str,
    course_name: str,
    path: Dict[str, Any],
):
    stmt = select(GeneratedContent).where(
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type == "path",
        GeneratedContent.topic == course_name,
    )
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        existing.content_data = json.dumps(path, ensure_ascii=False)
    else:
        record = GeneratedContent(
            student_id=student_id,
            content_type="path",
            topic=course_name,
            content_data=json.dumps(path, ensure_ascii=False),
        )
        session.add(record)

    await session.flush()


async def _stream_path_generation(
    student_id: str,
    course_name: str,
    goal: str,
):
    yield f"data: {json.dumps({'type': 'status', 'content': '正在分析学习需求...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.2)

    yield f"data: {json.dumps({'type': 'status', 'content': f'正在为「{course_name}」构建个性化学习路径...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.2)

    try:
        # Load student profile from DB
        async with async_session_maker() as profile_session:
            profile = await _get_student_profile(profile_session, student_id)

        # Use knowledge-base-aware agent
        agent = get_path_agent()
        yield f"data: {json.dumps({'type': 'status', 'content': '正在结合知识库和课程章节规划路径...'}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.2)

        raw_path = await asyncio.wait_for(
            agent.generate_learning_path(profile, course_name),
            timeout=60.0,
        )

        # Normalize node format for frontend compatibility
        nodes = raw_path.get("nodes", [])
        normalized_nodes = []
        for i, node in enumerate(nodes):
            normalized = {
                "id": node.get("node_id", f"node_{i+1:02d}"),
                "title": node.get("title", ""),
                "description": "\n".join(node.get("learning_objectives", [node.get("title", "")])) if node.get("learning_objectives") else node.get("title", ""),
                "type": "learning",
                "status": "not_started",
                "difficulty": node.get("difficulty", 3),
                "estimated_time": int(node.get("estimated_hours", 2) * 30),
                "estimated_hours": node.get("estimated_hours", 2),
                "resources": node.get("resource_suggestions", []),
                "resource_suggestions": node.get("resource_suggestions", []),
                "learning_objectives": node.get("learning_objectives", []),
                "prerequisites": node.get("prerequisites", []),
                "children": [],
                "order": node.get("order", i + 1),
                "assessment_checkpoint": node.get("assessment_checkpoint", False),
                "score": None,
                "time_spent": None,
            }
            normalized_nodes.append(normalized)

        path = {
            "id": str(uuid.uuid4()),
            "student_id": student_id,
            "course_name": course_name,
            "goal": goal or f"系统学习{course_name}",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "overall_progress": 0.0,
            "total_nodes": len(normalized_nodes),
            "completed_nodes": 0,
            "total_estimated_hours": raw_path.get("total_estimated_hours", len(nodes) * 2),
            "weekly_plan": raw_path.get("weekly_plan", {"sessions_per_week": 3, "hours_per_session": 1}),
            "recommendations": raw_path.get("recommendations", {
                "study_strategy": f"按照{course_name}课程章节顺序学习。",
                "key_focus_areas": [],
                "risk_areas": [],
            }),
            "nodes": normalized_nodes,
        }

    except Exception as e:
        logger.error(f"学习路径生成失败: {e}")
        yield f"data: {json.dumps({'type': 'status', 'content': '正在使用默认路径...'}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.2)
        path = _create_default_learning_path(student_id, course_name)

    async with async_session_maker() as session:
        try:
            await _save_path_to_db(session, student_id, course_name, path)
            await session.commit()
        except Exception:
            await session.rollback()
            raise

    yield f"data: {json.dumps({'type': 'path', 'content': json.dumps(path, ensure_ascii=False)}, ensure_ascii=False)}\n\n"
    yield f"data: {json.dumps({'type': 'done', 'content': '学习路径生成完成'}, ensure_ascii=False)}\n\n"


def _create_default_learning_path(
    student_id: str, course_name: str
) -> Dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "student_id": student_id,
        "course_name": course_name,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "overall_progress": 0.0,
        "total_nodes": 6,
        "completed_nodes": 0,
        "nodes": [
            {
                "id": "node_1",
                "title": f"{course_name}概述",
                "description": f"了解{course_name}的基本概念和体系结构",
                "type": "learning",
                "status": "not_started",
                "difficulty": 1,
                "estimated_time": 30,
                "resources": [],
                "prerequisites": [],
                "children": ["node_2", "node_3"],
            },
            {
                "id": "node_2",
                "title": "核心概念与原理",
                "description": f"深入学习{course_name}的核心理论基础",
                "type": "learning",
                "status": "not_started",
                "difficulty": 2,
                "estimated_time": 60,
                "resources": [],
                "prerequisites": ["node_1"],
                "children": ["node_4", "node_5"],
            },
            {
                "id": "node_3",
                "title": "基础知识补充",
                "description": "补充必要的数学和理论基础",
                "type": "reading",
                "status": "not_started",
                "difficulty": 2,
                "estimated_time": 45,
                "resources": [],
                "prerequisites": ["node_1"],
                "children": ["node_4"],
            },
            {
                "id": "node_4",
                "title": "进阶应用",
                "description": f"将{course_name}理论应用于实际问题",
                "type": "practice",
                "status": "not_started",
                "difficulty": 3,
                "estimated_time": 90,
                "resources": [],
                "prerequisites": ["node_2", "node_3"],
                "children": ["node_6"],
            },
            {
                "id": "node_5",
                "title": "案例分析与讨论",
                "description": f"通过案例深入理解{course_name}的实际应用",
                "type": "discussion",
                "status": "not_started",
                "difficulty": 3,
                "estimated_time": 60,
                "resources": [],
                "prerequisites": ["node_2"],
                "children": ["node_6"],
            },
            {
                "id": "node_6",
                "title": "综合评估与总结",
                "description": "全面评估学习成果，总结知识体系",
                "type": "evaluation",
                "status": "not_started",
                "difficulty": 4,
                "estimated_time": 45,
                "resources": [],
                "prerequisites": ["node_4", "node_5"],
                "children": [],
            },
        ],
    }


@router.post("/generate")
async def generate_learning_path(
    request: LearningPathGenerateRequest,
    current_user: dict = Depends(get_current_user),
    _feature=Depends(require_feature("learning_path")),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    return StreamingResponse(
        _stream_path_generation(
            request.student_id,
            request.course_name,
            request.goal,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{student_id}/{course_name}")
async def get_learning_path(
    student_id: str,
    course_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    path = await _get_path_from_db(db, student_id, course_name)

    if not path:
        path = _create_default_learning_path(student_id, course_name)
        await _save_path_to_db(db, student_id, course_name, path)

    return {"student_id": student_id, "course_name": course_name, "path": path}


@router.put("/{student_id}/progress")
async def update_progress(
    student_id: str,
    request: ProgressUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    all_paths = await _get_all_paths_for_student(db, student_id)

    if not all_paths:
        raise HTTPException(status_code=404, detail="未找到该学生的学习路径")

    updated = False
    for path in all_paths:
        for node in path.get("nodes", []):
            if node["id"] == request.node_id:
                node["status"] = request.status
                if request.score is not None:
                    node["score"] = request.score
                if request.time_spent is not None:
                    node["time_spent"] = request.time_spent
                updated = True
                break
        if updated:
            completed = sum(
                1 for n in path["nodes"] if n["status"] == "completed"
            )
            total = len(path["nodes"])
            path["completed_nodes"] = completed
            path["overall_progress"] = round(completed / total * 100, 1) if total > 0 else 0
            path["updated_at"] = datetime.now().isoformat()
            await _save_path_to_db(db, student_id, path["course_name"], path)
            break

    if not updated:
        raise HTTPException(status_code=404, detail=f"节点 {request.node_id} 未找到")

    return {
        "student_id": student_id,
        "node_id": request.node_id,
        "status": request.status,
        "message": "进度更新成功",
    }


@router.get("/{student_id}/recommendations")
async def get_recommendations(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    all_paths = await _get_all_paths_for_student(db, student_id)

    if not all_paths:
        raise HTTPException(status_code=404, detail="未找到该学生的学习路径")

    # 获取行为统计数据
    behavior_stats = None
    try:
        from app.services.behavior_service import get_behavior_tracker
        _tracker = get_behavior_tracker()
        behavior_stats = {
            "low_accuracy_topics": await _tracker.get_low_accuracy_topics(student_id),
            "recent_topics": await _tracker.get_recent_topics(student_id),
        }
    except Exception as e:
        logger.warning(f"获取行为统计失败: {e}")

    recommendations = []
    for path in all_paths:
        for node in path.get("nodes", []):
            if node["status"] == "not_started":
                prerequisites_met = all(
                    any(
                        pn["id"] == prereq and pn["status"] == "completed"
                        for pn in path["nodes"]
                    )
                    for prereq in node["prerequisites"]
                )
                if not node["prerequisites"] or prerequisites_met:
                    # 如果有行为数据且该节点主题属于低正确率知识点，提高优先级
                    priority = "high" if not node["prerequisites"] else "medium"
                    reason = "推荐按照学习路径继续推进"
                    if behavior_stats:
                        node_title = node.get("title", "")
                        low_topics = behavior_stats.get("low_accuracy_topics", [])
                        for lt in low_topics:
                            if lt and lt in node_title:
                                priority = "high"
                                reason = f"近期「{lt}」正确率偏低，建议优先学习"
                                break
                    recommendations.append(
                        {
                            "course_name": path["course_name"],
                            "node": node,
                            "reason": reason,
                            "priority": priority,
                        }
                    )
                break

    return {
        "student_id": student_id,
        "recommendations": recommendations[:3],
    }


class AutoAdjustRequest(BaseModel):
    """自适应调整请求"""
    student_id: str = Field(..., description="学生ID")
    course_name: str = Field(default="", description="课程名称")
    evaluation_id: Optional[str] = Field(default=None, description="评估记录ID")
    evaluation_results: Optional[Dict[str, Any]] = Field(default=None, description="评估结果（与evaluation_id二选一）")


@router.post("/auto-adjust")
async def auto_adjust_path(
    request: AutoAdjustRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """根据评估结果自动调整学习路径并重新生成资源

    接收评估ID或评估结果，触发自适应闭环：
    评估结果 → 路径调整 → 资源再生成
    """
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    # 获取评估结果
    evaluation_results = request.evaluation_results
    if not evaluation_results and request.evaluation_id:
        try:
            stmt = select(GeneratedContent).where(
                GeneratedContent.content_type == "evaluation",
            )
            result = await db.execute(stmt)
            records = result.scalars().all()
            for record in records:
                data = record.content_data
                if isinstance(data, str):
                    data = json.loads(data)
                if data.get("id") == request.evaluation_id:
                    evaluation_results = data
                    break
        except Exception as e:
            logger.warning(f"获取评估结果失败: {e}")

    if not evaluation_results:
        raise HTTPException(
            status_code=400,
            detail="请提供 evaluation_id 或 evaluation_results",
        )

    # 获取学生画像
    profile = await _get_student_profile(db, request.student_id)

    # 获取当前学习路径
    current_path = None
    if request.course_name:
        current_path = await _get_path_from_db(db, request.student_id, request.course_name)

    # 执行自适应闭环
    try:
        from app.services.adaptive_loop_service import adaptive_loop_service

        loop_result = await adaptive_loop_service.run_post_evaluation_loop(
            student_profile=profile,
            evaluation_results=evaluation_results,
            learning_path=current_path,
        )
    except Exception as e:
        logger.error(f"自适应闭环执行失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"自适应调整失败: {str(e)}",
        )

    # 如果生成了调整后的路径，保存到数据库
    adjusted_path = loop_result.get("adjusted_path")
    if adjusted_path and request.course_name:
        try:
            await _save_path_to_db(db, request.student_id, request.course_name, adjusted_path)
            await db.commit()
        except Exception as e:
            logger.warning(f"保存调整后路径失败: {e}")
            await db.rollback()

    return {
        "student_id": request.student_id,
        "course_name": request.course_name,
        "adjusted_path": adjusted_path,
        "new_resources": loop_result.get("new_resources", []),
        "weak_areas": loop_result.get("weak_areas", []),
        "iterations": loop_result.get("iterations", 0),
        "message": "学习路径已根据评估结果自动调整",
    }


class ResourcePushRequest(BaseModel):
    """资源推送请求"""
    student_id: str = Field(..., description="学生ID")
    course_name: str = Field(default="", description="课程名称")


@router.post("/push")
async def get_resource_push(
    request: ResourcePushRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """根据学习路径和行为数据生成资源推送列表"""
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")

    # 获取学生画像
    profile = await _get_student_profile(db, request.student_id)

    # 获取当前学习路径
    current_path = None
    if request.course_name:
        current_path = await _get_path_from_db(db, request.student_id, request.course_name)
    if not current_path:
        all_paths = await _get_all_paths_for_student(db, request.student_id)
        current_path = all_paths[0] if all_paths else None

    if not current_path:
        raise HTTPException(status_code=404, detail="未找到该学生的学习路径")

    # 获取行为统计数据
    behavior_stats = None
    try:
        from app.services.behavior_service import get_behavior_tracker
        _tracker = get_behavior_tracker()
        behavior_stats = {
            "low_accuracy_topics": await _tracker.get_low_accuracy_topics(request.student_id),
            "recent_topics": await _tracker.get_recent_topics(request.student_id),
        }
    except Exception as e:
        logger.warning(f"获取行为统计失败: {e}")

    # 生成资源推送列表
    agent = get_path_agent()
    push_result = agent.get_resource_push_list(
        profile=profile,
        path=current_path,
        behavior_stats=behavior_stats,
    )

    return {
        "student_id": request.student_id,
        "course_name": request.course_name,
        "push_list": push_result.get("push_list", []),
        "push_strategy": push_result.get("push_strategy", ""),
    }