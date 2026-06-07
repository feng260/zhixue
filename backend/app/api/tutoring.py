import asyncio
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.tutoring_agent import TutoringAgent
from app.services.knowledge_service import search_knowledge_db, format_knowledge_context
from app.services.cache_service import cache_service
from app.services.safety_service import get_safety_service
from app.services.xfyun_tts_service import xfyun_tts_service
from app.core.config import settings
from app.core.database import get_db
from app.core.subscription_guard import check_quota
from app.models.student import StudentProfile
from app.models.chat import ChatMessage

logger = logging.getLogger(__name__)

_tutoring_executor = ThreadPoolExecutor(max_workers=4)

router = APIRouter(prefix="/api/tutoring", tags=["tutoring"])

_tutoring_agent: Optional[TutoringAgent] = None

def get_tutoring_agent() -> TutoringAgent:
    global _tutoring_agent
    if _tutoring_agent is None:
        _tutoring_agent = TutoringAgent()
    return _tutoring_agent


class TutoringAskRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    question: str = Field(..., description="问题")
    course_name: str = Field(default="", description="课程名称")
    context: str = Field(default="", description="上下文信息")


class TutoringHintRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    question: str = Field(..., description="问题")
    hint_level: int = Field(default=1, ge=1, le=5, description="提示等级1-5")
    course_name: str = Field(default="", description="课程名称")


class TutoringExplainRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    concept: str = Field(..., description="要解释的概念")
    depth: str = Field(default="medium", description="解释深度: basic, medium, advanced")


class SynthesizeRequest(BaseModel):
    text: str = Field(..., description="要合成语音的文本")
    voice: str = Field(default="", description="语音角色，默认使用配置中的角色")


async def _stream_tutoring_response(
    question: str,
    course_name: str,
    profile: Dict[str, Any],
    student_id: str = "",
    db: Optional[AsyncSession] = None,
):
    yield f"data: {json.dumps({'type': 'status', 'content': '正在思考...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.05)

    knowledge_context = ""
    try:
        kb_results = await search_knowledge_db(question, course_name=course_name, n_results=3)
        knowledge_context = format_knowledge_context(kb_results)
    except Exception as e:
        logger.error(f"知识库搜索失败: {e}")

    if knowledge_context:
        yield f"data: {json.dumps({'type': 'status', 'content': '已检索到知识库相关内容...'}, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.05)

    cache_key = cache_service.compute_cache_key(
        question=question,
        profile=profile,
        kb_context=knowledge_context,
    )
    cached = cache_service.get_cached_response(cache_key)
    if cached is not None:
        yield f"data: {json.dumps({'type': 'status', 'content': '命中缓存'}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'text', 'content': cached.get('response', ''), 'cache_hit': True}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'cache_hit': True}, ensure_ascii=False)}\n\n"
        return
    
    try:
        agent = get_tutoring_agent()
        context_data = {"course_name": course_name}
        if knowledge_context:
            context_data["knowledge_base"] = knowledge_context

        full_answer = ""
        try:
            import queue
            import threading
            chunk_queue: queue.Queue = queue.Queue()
            sentinel = object()

            def _run_stream():
                try:
                    for chunk in agent.answer_question_stream(profile, question, context_data):
                        if chunk:
                            chunk_queue.put(chunk)
                except Exception as e:
                    chunk_queue.put(f"[错误] {str(e)[:100]}")
                finally:
                    chunk_queue.put(sentinel)

            stream_thread = threading.Thread(target=_run_stream, daemon=True)
            stream_thread.start()

            while True:
                while not chunk_queue.empty():
                    chunk = chunk_queue.get_nowait()
                    if chunk is sentinel:
                        break
                    full_answer += chunk
                    yield f"data: {json.dumps({'type': 'text', 'content': chunk}, ensure_ascii=False)}\n\n"
                else:
                    if not stream_thread.is_alive():
                        break
                    await asyncio.sleep(0.02)
                    continue
                break
        except Exception as stream_err:
            logger.warning(f"流式输出失败，回退到非流式: {stream_err}")
            result = await asyncio.wait_for(
                asyncio.get_running_loop().run_in_executor(
                    _tutoring_executor,
                    agent.answer_question,
                    profile,
                    question,
                    context_data,
                ),
                timeout=60.0,
            )
            answer = result.get("answer", "") if isinstance(result, dict) else str(result)
            safety = get_safety_service()
            output_check = safety.check_output(answer)
            if not output_check["safe"]:
                answer = output_check["filtered_text"]
            full_answer = answer
            yield f"data: {json.dumps({'type': 'text', 'content': answer}, ensure_ascii=False)}\n\n"

        if full_answer:
            safety = get_safety_service()
            output_check = safety.check_output(full_answer)
            if not output_check["safe"]:
                logger.warning(f"辅导输出包含敏感词，已过滤: {output_check['flagged_words']}")
            cache_service.set_cached_response(cache_key, {"response": full_answer})

    except asyncio.TimeoutError:
        logger.error("智能辅导响应超时")
        yield f"data: {json.dumps({'type': 'error', 'content': 'AI响应超时，请尝试缩短问题或稍后重试'}, ensure_ascii=False)}\n\n"
    except Exception as e:
        logger.error(f"智能辅导异常: {e}")
        yield f"data: {json.dumps({'type': 'text', 'content': '抱歉，处理问题时遇到了一些困难。请稍后再试或换个方式提问。'}, ensure_ascii=False)}\n\n"
    
    if student_id and db and full_answer:
        try:
            user_msg = ChatMessage(student_id=student_id, session_id="tutoring", role="user", content=question)
            db.add(user_msg)
            assistant_msg = ChatMessage(student_id=student_id, session_id="tutoring", role="assistant", content=full_answer)
            db.add(assistant_msg)
            await db.commit()
        except Exception as e:
            logger.warning(f"保存辅导对话失败: {e}")

    yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"


@router.post("/ask")
async def ask_question(
    request: TutoringAskRequest,
    db: AsyncSession = Depends(get_db),
):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")

    # 输入安全检查
    safety = get_safety_service()
    input_check = safety.check_input(request.question)
    if not input_check["safe"]:
        logger.warning(f"辅导输入包含敏感词: {input_check['flagged_words']}")
        raise HTTPException(
            status_code=400,
            detail="输入内容包含不当内容，请修改后重新发送",
        )

    # 配额检查
    quota_result = await check_quota(int(request.student_id), "daily_chat")
    if not quota_result["allowed"]:
        raise HTTPException(
            status_code=429,
            detail=f"今日对话次数已达上限（{quota_result['limit']}次），请升级到专业版获取无限对话",
        )

    profile = {}
    try:
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.student_id == request.student_id)
        )
        student_profile = result.scalar_one_or_none()
        if student_profile:
            profile = student_profile.to_dict()
    except Exception as e:
        logger.error(f"获取学生画像失败: {e}")
        pass
    
    return StreamingResponse(
        _stream_tutoring_response(
            request.question,
            request.course_name,
            profile,
            request.student_id,
            db,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/hint")
async def get_hint(request: TutoringHintRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")
    
    hint_level = max(1, min(5, request.hint_level))
    
    try:
        agent = get_tutoring_agent()
        result = agent.generate_hint(
            question=request.question,
            attempt_history=[],
            profile={},
        )
        
        return {
            "student_id": request.student_id,
            "question": request.question,
            "hint_level": hint_level,
            "hint": result.get("hint", "请先仔细阅读题目，确认你已经理解了题目的要求。"),
            "encouragement": result.get("encouragement", "继续努力！"),
        }
    except Exception as e:
        logger.error(f"生成提示异常: {e}")
        return {
            "student_id": request.student_id,
            "question": request.question,
            "hint_level": hint_level,
            "hint": f"思考一下「{request.question}」的核心是什么？尝试用自己的话描述它。",
            "encouragement": "别着急，一步一步来！",
        }


@router.post("/explain")
async def explain_concept(request: TutoringExplainRequest):
    if not request.concept.strip():
        raise HTTPException(status_code=400, detail="概念不能为空")
    
    try:
        agent = get_tutoring_agent()
        result = agent.explain_concept(
            concept_name=request.concept,
            profile={},
        )
        
        return {
            "student_id": request.student_id,
            "concept": request.concept,
            "depth": request.depth,
            "explanation": {
                "definition": result.get("definition", ""),
                "importance": result.get("importance", ""),
                "analogy": result.get("analogy", ""),
                "key_points": result.get("key_points", []),
                "diagram_description": result.get("diagram_description", ""),
                "simple_example": result.get("simple_example", ""),
                "advanced_example": result.get("advanced_example", ""),
                "common_misconceptions": result.get("common_misconceptions", []),
                "related_concepts": result.get("related_concepts", []),
                "check_questions": result.get("check_questions", []),
            },
        }
    except Exception as e:
        logger.error(f"解释概念异常: {e}")
        return {
            "student_id": request.student_id,
            "concept": request.concept,
            "depth": request.depth,
            "explanation": {
                "definition": f"「{request.concept}」是一个重要的概念。请稍后再试获取详细解释。",
                "importance": "",
                "analogy": "",
                "key_points": [],
                "diagram_description": "",
                "simple_example": "",
                "advanced_example": "",
                "common_misconceptions": [],
                "related_concepts": [],
                "check_questions": [],
            },
        }


@router.get("/history/{student_id}")
async def get_tutoring_history(
    student_id: str,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.student_id == student_id)
        .where(ChatMessage.session_id == "tutoring")
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
    )
    messages = result.scalars().all()
    return {"messages": [msg.to_dict() for msg in messages]}


@router.delete("/history/{student_id}")
async def clear_tutoring_history(
    student_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.student_id == student_id)
        .where(ChatMessage.session_id == "tutoring")
    )
    messages = result.scalars().all()
    for msg in messages:
        await db.delete(msg)
    await db.commit()
    return {"success": True, "message": "辅导对话历史已清除"}


@router.post("/synthesize")
async def synthesize_speech(request: SynthesizeRequest):
    """
    语音合成端点：接收文本，返回音频文件URL
    使用科大讯飞TTS API进行语音合成
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="文本不能为空")

    if not xfyun_tts_service.enabled:
        raise HTTPException(
            status_code=503,
            detail="语音合成服务未启用，请在配置中启用讯飞TTS",
        )

    # 输入安全检查
    safety = get_safety_service()
    input_check = safety.check_input(request.text)
    if not input_check["safe"]:
        raise HTTPException(
            status_code=400,
            detail="输入内容包含不当内容，请修改后重新发送",
        )

    try:
        voice = request.voice if request.voice else None
        audio_data = await xfyun_tts_service.synthesize(request.text, voice=voice)

        if not audio_data:
            raise HTTPException(
                status_code=503,
                detail="语音合成失败，请稍后重试",
            )

        # 确保TTS目录存在
        tts_dir = os.path.join(settings.UPLOAD_DIR, "tts")
        os.makedirs(tts_dir, exist_ok=True)

        filepath = xfyun_tts_service.save_audio(audio_data)
        if not filepath:
            raise HTTPException(
                status_code=500,
                detail="保存音频文件失败",
            )

        audio_url = f"/uploads/tts/{os.path.basename(filepath)}"

        return {
            "success": True,
            "audio_url": audio_url,
            "text_length": len(request.text),
            "audio_size": len(audio_data),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"语音合成异常: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"语音合成服务异常: {str(e)[:100]}",
        )
