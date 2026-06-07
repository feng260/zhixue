import asyncio
import json
import logging
from typing import Dict, Any, List, Optional, Literal

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import MultiAgentOrchestrator
from app.agents.profile_agent import ProfileAgent
from app.agents.tutoring_agent import TutoringAgent
from app.agents.evaluation_agent import EvaluationAgent
from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.chat import ChatMessage, GeneratedContent
from app.models.student import StudentProfile
from app.services.knowledge_service import search_knowledge_db, format_knowledge_context, detect_course
from app.services.safety_service import get_safety_service
from app.services.cache_service import cache_service
from app.services.behavior_service import persist_pending_events

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatMessageRequest(BaseModel):
    message: str = Field(..., max_length=2000, description="用户发送的消息")
    student_id: str = Field(..., max_length=64, description="学生ID")
    session_id: str = Field(default="default", max_length=64, description="会话ID")


class ChatHistoryItem(BaseModel):
    role: str
    content: str
    timestamp: str = ""


async def _get_student_profile(db: AsyncSession, student_id: str) -> Dict[str, Any]:
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if profile:
        return profile.to_dict()
    return {}


_JSON_LIST_FIELDS = frozenset({
    "target_courses", "learning_goals", "error_prone_areas",
    "preferred_resource_types", "strengths", "weaknesses",
    "interests", "learning_history", "asked_dimensions",
})
_JSON_DICT_FIELDS = frozenset({"knowledge_base_level"})
_STRING_FIELDS = frozenset({
    "name", "major", "grade_level", "cognitive_style",
    "learning_pace", "notes",
})
_NUMERIC_FIELDS = frozenset({
    "weekly_study_hours", "interaction_count", "total_resources_generated",
})
_PROTECTED_FIELDS = frozenset({"id", "student_id", "created_at", "updated_at"})


async def _save_student_profile(db: AsyncSession, student_id: str, data: Dict[str, Any]) -> None:
    result = await db.execute(
        select(StudentProfile).where(StudentProfile.student_id == student_id)
    )
    profile = result.scalar_one_or_none()
    if profile:
        for key, value in data.items():
            if not hasattr(profile, key) or key in _PROTECTED_FIELDS:
                continue
            if key in _JSON_LIST_FIELDS:
                if isinstance(value, list) and len(value) > 0:
                    setattr(profile, key, value)
            elif key in _JSON_DICT_FIELDS:
                if isinstance(value, dict) and len(value) > 0:
                    setattr(profile, key, value)
            elif key in _STRING_FIELDS:
                if isinstance(value, str) and value.strip():
                    setattr(profile, key, value)
            elif key in _NUMERIC_FIELDS:
                if value is not None and value != 0:
                    setattr(profile, key, value)
    else:
        profile = StudentProfile.from_dict(student_id, data)
        db.add(profile)
    await db.commit()

_orchestrator: Optional[MultiAgentOrchestrator] = None
_profile_agent: Optional[ProfileAgent] = None
_tutoring_agent: Optional[TutoringAgent] = None

def get_orchestrator() -> MultiAgentOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = MultiAgentOrchestrator()
    return _orchestrator


def get_profile_agent() -> ProfileAgent:
    global _profile_agent
    if _profile_agent is None:
        _profile_agent = ProfileAgent()
    return _profile_agent


def get_tutoring_agent() -> TutoringAgent:
    global _tutoring_agent
    if _tutoring_agent is None:
        _tutoring_agent = TutoringAgent()
    return _tutoring_agent


async def _save_message(
    db: AsyncSession,
    student_id: str,
    session_id: str,
    role: str,
    content: str,
) -> ChatMessage:
    msg = ChatMessage(
        student_id=student_id,
        session_id=session_id,
        role=role,
        content=content,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


async def _get_history(
    db: AsyncSession,
    student_id: str,
    session_id: str = "default",
    limit: int = 50,
) -> List[Dict[str, Any]]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.student_id == student_id)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
    )
    messages = result.scalars().all()
    return [msg.to_dict() for msg in messages]


async def _stream_llm_response(
    message: str,
    student_id: str,
    session_id: str,
    db: AsyncSession,
):
    profile = await _get_student_profile(db, student_id)

    yield f"data: {json.dumps({'type': 'status', 'content': '正在思考...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.1)

    history_dicts = await _get_history(db, student_id, session_id, limit=10)
    history = [{"role": h["role"], "content": h["content"]} for h in history_dicts]

    knowledge_context = ""
    kb_search_failed = False
    try:
        detected_course = detect_course(message)
        kb_results = await search_knowledge_db(message, course_name=detected_course, n_results=3)
        knowledge_context = format_knowledge_context(kb_results)
    except Exception as e:
        logger.error(f"知识库搜索失败: {e}")
        kb_search_failed = True

    if kb_search_failed:
        yield f"data: {json.dumps({'type': 'status', 'content': '知识库搜索暂不可用，回答可能未参考课程知识库'}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.1)

    if knowledge_context:
        yield f"data: {json.dumps({'type': 'status', 'content': '已检索到相关知识库内容'}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.1)

    # 缓存检查
    full_content = ""

    cache_key = cache_service.compute_cache_key(
        question=message,
        profile=profile,
        kb_context=knowledge_context,
    )
    cached = cache_service.get_cached_response(cache_key)
    if cached is not None:
        yield f"data: {json.dumps({'type': 'status', 'content': '命中缓存'}, ensure_ascii=False)}\n\n"
        full_content = cached.get("response", "")
        yield f"data: {json.dumps({'type': 'text', 'content': full_content, 'cache_hit': True}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'cache_hit': True}, ensure_ascii=False)}\n\n"
        if full_content:
            await _save_message(db, student_id, session_id, "assistant", full_content)
        return

    try:
        orchestrator = get_orchestrator()

        async for chunk in orchestrator.process_stream(
            message=message,
            student_profile=profile,
            history=history,
            knowledge_context=knowledge_context,
        ):
            chunk_type = chunk.get("type", "")
            chunk_content = chunk.get("content", "")

            if chunk_type == "text" and chunk_content:
                full_content += chunk_content
                yield f"data: {json.dumps({'type': 'text', 'content': chunk_content}, ensure_ascii=False)}\n\n"
            elif chunk_type == "status":
                yield f"data: {json.dumps({'type': 'status', 'content': chunk_content}, ensure_ascii=False)}\n\n"
            elif chunk_type == "thinking":
                yield f"data: {json.dumps({'type': 'thinking', 'content': chunk_content}, ensure_ascii=False)}\n\n"
            elif chunk_type == "profile_update":
                await _save_student_profile(db, student_id, chunk.get("data", {}))
            elif chunk_type in ("quiz", "resource", "path"):
                try:
                    content_data = json.dumps(chunk.get("data", {}), ensure_ascii=False)
                    gc = GeneratedContent(
                        student_id=student_id,
                        content_type=chunk_type,
                        topic=chunk.get("data", {}).get("topic", chunk.get("data", {}).get("course", "")),
                        content_data=content_data,
                    )
                    db.add(gc)
                    await db.commit()
                except Exception as e:
                    logger.error(f"保存生成内容失败: {e}")
                    pass
                yield f"data: {json.dumps({'type': chunk_type, 'content': chunk_content, 'data': chunk.get('data', {})}, ensure_ascii=False)}\n\n"
            elif chunk_type == "error":
                yield f"data: {json.dumps({'type': 'error', 'content': chunk_content or '处理出错'}, ensure_ascii=False)}\n\n"
            elif chunk_type == "done":
                break

    except Exception as e:
        error_msg = str(e)
        if "api_key" in error_msg.lower() or "unauthorized" in error_msg.lower():
            full_content = _generate_fallback_response(message, student_id)
            yield f"data: {json.dumps({'type': 'text', 'content': full_content}, ensure_ascii=False)}\n\n"
        else:
            yield f"data: {json.dumps({'type': 'error', 'content': '处理请求时出错，请稍后重试'}, ensure_ascii=False)}\n\n"

    if full_content:
        safety = get_safety_service()
        output_check = safety.check_output(full_content)
        if not output_check["safe"]:
            logger.warning(f"流式输出包含敏感词，已过滤: {output_check['flagged_words']}")
            full_content = output_check["filtered_text"]
        await _save_message(db, student_id, session_id, "assistant", full_content)
        cache_service.set_cached_response(cache_key, {"response": full_content})

    try:
        await persist_pending_events(db)
    except Exception as e:
        logger.error(f"行为事件持久化失败: {e}")

    yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"


def _generate_fallback_response(message: str, student_id: str) -> str:
    return f"""收到你的问题：「{message}」

同学你好！我是智学助手，专门帮助你学习计算机科学相关课程。

目前系统正在配置大模型服务，暂时无法提供智能回答。请联系管理员配置有效的 API Key。

**你可以尝试的功能：**
- 📚 学习画像构建
- 📖 学习资源生成
- 🗺️ 学习路径规划
- 🎯 智能辅导
- 📊 学习效果评估

如有其他问题，欢迎继续提问！"""


@router.post("/send")
async def send_message(
    request: ChatMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")

    # 输入安全检查
    safety = get_safety_service()
    input_check = safety.check_input(request.message)
    if not input_check["safe"]:
        logger.warning(f"用户输入包含敏感词: {input_check['flagged_words']}")
        raise HTTPException(
            status_code=400,
            detail=f"输入内容包含不当内容，请修改后重新发送",
        )

    await _save_message(
        db, request.student_id, request.session_id, "user", request.message
    )

    async def stream_generator():
        async for chunk in _stream_llm_response(
            request.message, request.student_id, request.session_id, db
        ):
            yield chunk

    return StreamingResponse(
        stream_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/send_sync")
async def send_message_sync(
    request: ChatMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")

    # 输入安全检查
    safety = get_safety_service()
    input_check = safety.check_input(request.message)
    if not input_check["safe"]:
        logger.warning(f"用户输入包含敏感词: {input_check['flagged_words']}")
        raise HTTPException(
            status_code=400,
            detail=f"输入内容包含不当内容，请修改后重新发送",
        )

    await _save_message(
        db, request.student_id, request.session_id, "user", request.message
    )

    history_dicts = await _get_history(db, request.student_id, request.session_id, limit=10)
    history = [{"role": h["role"], "content": h["content"]} for h in history_dicts]
    profile = await _get_student_profile(db, request.student_id)

    # 缓存检查
    cache_key = cache_service.compute_cache_key(
        question=request.message,
        profile=profile,
        kb_context="",
    )
    cached = cache_service.get_cached_response(cache_key)
    if cached is not None:
        response_text = cached.get("response", "抱歉，我暂时无法回答这个问题。")
        await _save_message(db, request.student_id, request.session_id, "assistant", response_text)
        return {
            "student_id": request.student_id,
            "session_id": request.session_id,
            "message": response_text,
            "role": "assistant",
            "cache_hit": True,
        }

    try:
        orchestrator = get_orchestrator()
        result = await orchestrator.process(
            message=request.message,
            student_profile=profile,
            history=history,
        )
        response_text = result.get("response", "抱歉，我暂时无法回答这个问题。")
    except Exception as e:
        response_text = _generate_fallback_response(request.message, request.student_id)

    # 输出安全检查
    output_check = safety.check_output(response_text)
    if not output_check["safe"]:
        logger.warning(f"模型输出包含敏感词，已过滤: {output_check['flagged_words']}")
        response_text = output_check["filtered_text"]

    await _save_message(db, request.student_id, request.session_id, "assistant", response_text)

    # 写入缓存
    cache_service.set_cached_response(cache_key, {"response": response_text})

    return {
        "student_id": request.student_id,
        "session_id": request.session_id,
        "message": response_text,
        "role": "assistant",
    }


@router.get("/history/{student_id}")
async def get_chat_history(
    student_id: str,
    session_id: str = "default",
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    history = await _get_history(db, student_id, session_id)
    return {
        "student_id": student_id,
        "session_id": session_id,
        "history": history,
        "total_messages": len(history),
    }


@router.delete("/history/{student_id}")
async def clear_chat_history(
    student_id: str,
    session_id: str = "default",
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    await db.execute(
        delete(ChatMessage)
        .where(ChatMessage.student_id == student_id)
        .where(ChatMessage.session_id == session_id)
    )
    await db.commit()
    return {
        "student_id": student_id,
        "session_id": session_id,
        "message": "聊天记录已清除",
        "success": True,
    }


@router.get("/generated/{student_id}")
async def get_generated_content(
    student_id: str,
    content_type: Optional[str] = None,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    query = select(GeneratedContent).where(GeneratedContent.student_id == student_id)
    if content_type:
        query = query.where(GeneratedContent.content_type == content_type)
    query = query.order_by(GeneratedContent.created_at.desc()).limit(limit)
    result = await db.execute(query)
    contents = result.scalars().all()
    return {
        "student_id": student_id,
        "contents": [c.to_dict() for c in contents],
        "total": len(contents),
    }


class FeedbackRequest(BaseModel):
    message_id: int = Field(..., description="消息ID")
    feedback: Literal["positive", "negative"] = Field(..., description="反馈类型: positive / negative")


@router.post("/feedback")
async def submit_feedback(
    request: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatMessage).where(ChatMessage.id == request.message_id)
    )
    msg = result.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    if current_user["student_id"] != msg.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问")
    msg.feedback = request.feedback
    await db.commit()

    return {
        "message_id": request.message_id,
        "feedback": request.feedback,
        "success": True,
    }
