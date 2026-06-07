import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.subscription_guard import require_feature
from app.models.chat import GeneratedContent
from app.services.video_generation_service import video_generation_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resources", tags=["resources"])


class ResourceGenerateRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    resource_type: str = Field(..., description="资源类型")
    topic: str = Field(..., description="主题")
    course_name: str = Field(default="", description="课程名称")
    difficulty: int = Field(default=3, ge=1, le=5, description="难度等级1-5")


class BatchGenerateRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    resource_types: List[str] = Field(..., description="要生成的资源类型列表")
    topic: str = Field(..., description="主题")
    course_name: str = Field(default="", description="课程名称")
    difficulty: int = Field(default=3, ge=1, le=5, description="难度等级1-5")


class VideoGenerateRequest(BaseModel):
    concept: str = Field(..., description="概念名称")
    explanation: str = Field(default="", description="概念解释")


_llm: Optional[ChatOpenAI] = None


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            model=settings.OPENAI_MODEL,
            temperature=0.5,
        )
    return _llm


RESOURCE_PROMPTS = {
    "doc": """你是一位专业的课程内容编写老师，请为大学生生成一份学习文档。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成一份结构化的学习文档，以JSON格式返回：
{{
  "title": "文档标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "章节标题",
      "body": "章节正文内容，详细阐述知识点",
      "bullet_points": ["要点1", "要点2", "要点3"]
    }}
  ],
  "summary": "全文总结",
  "questions": ["思考题1", "思考题2", "思考题3"]
}}

要求：
- 内容要专业、准确，符合大学课程水平
- 至少包含3个章节，每个章节有详细的正文和要点
- 思考题要能引导学生深入思考
- 不要使用Markdown格式""",

    "mindmap": """你是一位专业的课程规划老师，请为大学生生成一份思维导图结构。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成思维导图结构，以JSON格式返回：
{{
  "title": "思维导图标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "一级分支",
      "body": "该分支的核心概念说明",
      "bullet_points": ["二级要点1", "二级要点2", "二级要点3"]
    }}
  ],
  "summary": "整体知识框架总结",
  "questions": ["基于思维导图的思考题1", "思考题2"]
}}

要求：
- 至少包含4个一级分支
- 每个分支下有3-5个二级要点
- 逻辑清晰，层次分明""",

    "exercise": """你是一位专业的课程出题老师，请为大学生生成练习题集。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成练习题集，以JSON格式返回：
{{
  "title": "练习题集标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "选择题",
      "body": "请选择正确的答案",
      "bullet_points": ["1. 题目内容 A.选项A B.选项B C.选项C D.选项D 答案:A", "2. 题目内容..."]
    }},
    {{
      "title": "判断题",
      "body": "请判断对错",
      "bullet_points": ["1. 题目内容 答案:正确", "2. 题目内容..."]
    }},
    {{
      "title": "简答题",
      "body": "请简要回答",
      "bullet_points": ["1. 题目内容", "2. 题目内容"]
    }}
  ],
  "summary": "练习要点总结",
  "questions": ["综合应用题1", "综合应用题2"]
}}

要求：
- 选择题4道，判断题3道，简答题2道
- 题目要专业、准确
- 附带答案""",

    "code": """你是一位专业的编程教学老师，请为大学生生成代码示例和学习资源。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成代码学习资源，以JSON格式返回：
{{
  "title": "代码学习资源标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "代码示例1：标题",
      "body": "代码的功能说明和原理解释",
      "bullet_points": ["代码行1及注释", "代码行2及注释", "关键逻辑说明"]
    }},
    {{
      "title": "代码示例2：标题",
      "body": "代码的功能说明",
      "bullet_points": ["代码要点1", "代码要点2", "运行结果说明"]
    }}
  ],
  "summary": "代码学习要点总结",
  "questions": ["编程练习题1", "编程练习题2"]
}}

要求：
- 至少2个代码示例
- 代码要有详细注释
- 包含运行结果说明""",

    "reading": """你是一位专业的课程阅读指导老师，请为大学生生成阅读材料。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成阅读材料，以JSON格式返回：
{{
  "title": "阅读材料标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "章节标题",
      "body": "详细的阅读内容，深入阐述知识点",
      "bullet_points": ["关键概念1", "关键概念2", "关键概念3"]
    }}
  ],
  "summary": "阅读要点总结",
  "questions": ["阅读理解题1", "阅读理解题2", "阅读理解题3"]
}}

要求：
- 内容要深入、专业
- 至少3个章节
- 阅读理解题要有启发性""",

    "video": """你是一位专业的视频课程脚本编写老师，请为大学生生成视频学习脚本。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成视频脚本，以JSON格式返回：
{{
  "title": "视频课程标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "第一部分：引入",
      "body": "视频脚本内容，包含画面描述和讲解词",
      "bullet_points": ["画面1描述", "画面2描述", "画面3描述"]
    }},
    {{
      "title": "第二部分：核心讲解",
      "body": "核心知识点的详细讲解脚本",
      "bullet_points": ["知识点1讲解", "知识点2讲解", "知识点3讲解"]
    }}
  ],
  "summary": "视频课程总结",
  "questions": ["课后思考题1", "课后思考题2"]
}}

要求：
- 脚本要生动、有趣
- 包含画面描述和讲解词
- 至少3个部分""",

    "ppt": """你是一位专业的PPT制作老师，请为大学生生成PPT大纲。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}

请生成PPT大纲，以JSON格式返回：
{{
  "title": "PPT标题",
  "subtitle": "副标题",
  "sections": [
    {{
      "title": "第1页：标题页",
      "body": "页面内容描述",
      "bullet_points": ["要点1", "要点2", "要点3"]
    }},
    {{
      "title": "第2页：内容页",
      "body": "页面内容描述",
      "bullet_points": ["要点1", "要点2"]
    }}
  ],
  "summary": "PPT总结页内容",
  "questions": ["互动问题1", "互动问题2"]
}}

要求：
- 至少8页PPT
- 每页有明确的标题和要点
- 逻辑清晰，层次分明""",
}


def _resource_to_dict(row: GeneratedContent) -> Dict[str, Any]:
    content_data = row.content_data
    if isinstance(content_data, str):
        try:
            content_data = json.loads(content_data)
        except (json.JSONDecodeError, TypeError):
            pass
    result = {
        "id": row.id,
        "type": row.content_type.replace("resource:", ""),
        "topic": row.topic,
        "content": content_data,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }
    if isinstance(content_data, dict):
        result["course_name"] = content_data.get("course_name", "")
        result["difficulty"] = content_data.get("difficulty", 3)
    return result


def _make_content_data(
    resource_type: str,
    topic: str,
    course_name: str,
    difficulty: int,
    content: Dict[str, Any],
) -> str:
    payload = {
        "type": resource_type,
        "topic": topic,
        "course_name": course_name,
        "difficulty": difficulty,
        **content,
    }
    return json.dumps(payload, ensure_ascii=False)


def _content_type_key(resource_type: str) -> str:
    return f"resource:{resource_type}"


async def _stream_resource_generation(
    student_id: str,
    resource_type: str,
    topic: str,
    course_name: str,
    difficulty: int,
    db: AsyncSession,
):
    yield f"data: {json.dumps({'type': 'status', 'content': f'开始生成 {resource_type} 类型资源...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.2)

    yield f"data: {json.dumps({'type': 'status', 'content': f'正在为「{topic}」生成学习资源...'}, ensure_ascii=False)}\n\n"
    await asyncio.sleep(0.2)

    try:
        llm = get_llm()
        prompt_template = RESOURCE_PROMPTS.get(
            resource_type, RESOURCE_PROMPTS["doc"]
        )
        prompt = prompt_template.format(
            course_name=course_name or "通用课程",
            topic=topic,
            difficulty=difficulty,
        )
        response = await llm.ainvoke([
            SystemMessage(content="你是一位专业的课程内容生成老师。只返回JSON格式，不要其他内容。"),
            HumanMessage(content=prompt),
        ])

        content_str = response.content.strip()
        if content_str.startswith("```"):
            lines = content_str.split("\n")
            content_str = "\n".join(lines[1:-1])

        content = json.loads(content_str)
        content["generated_at"] = datetime.now().isoformat()

    except Exception as e:
        logger.error(f"LLM生成资源失败: {e}")
        content = _create_default_resource_content(topic, course_name, difficulty)

    content_data = _make_content_data(resource_type, topic, course_name, difficulty, content)
    record = GeneratedContent(
        student_id=student_id,
        content_type=_content_type_key(resource_type),
        topic=topic,
        content_data=content_data,
    )
    db.add(record)
    await db.flush()
    await db.commit()

    resource_data = _resource_to_dict(record)

    yield f"data: {json.dumps({'type': 'resource', 'data': resource_data}, ensure_ascii=False)}\n\n"
    yield f"data: {json.dumps({'type': 'done', 'content': '资源生成完成'}, ensure_ascii=False)}\n\n"


def _create_default_resource_content(
    topic: str, course_name: str, difficulty: int
) -> Dict[str, Any]:
    return {
        "title": f"「{topic}」学习资源",
        "subtitle": f"课程：{course_name} | 难度：{difficulty}/5",
        "sections": [
            {
                "title": "核心概念",
                "body": f"本资源围绕「{topic}」展开，难度等级{difficulty}。",
                "bullet_points": [
                    "基础概念定义与理解",
                    "核心原理与工作机制",
                    "典型应用场景分析",
                ],
            },
            {
                "title": "深入理解",
                "body": "通过实例加深理解，掌握实际应用能力。",
                "bullet_points": [
                    "案例分析：从实际问题出发",
                    "对比不同方案的优缺点",
                    "常见误区与注意事项",
                ],
            },
            {
                "title": "实践应用",
                "body": "通过实践巩固所学知识。",
                "bullet_points": [
                    "动手实验：搭建环境并实践",
                    "测试验证：检验学习成果",
                    "拓展阅读：进一步深入学习",
                ],
            },
        ],
        "summary": f"「{topic}」是{course_name}中的重要内容。掌握其核心概念和实际应用，对于深入理解整个课程体系至关重要。",
        "questions": [
            f"请简述「{topic}」的核心工作原理。",
            f"在实际应用中，「{topic}」如何处理边界情况？",
            f"比较「{topic}」与相关概念的异同。",
        ],
        "generated_at": datetime.now().isoformat(),
    }


@router.post("/generate")
async def generate_resource(
    request: ResourceGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    _feature=Depends(require_feature("resource_generation")),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    if request.resource_type not in settings.ALLOWED_RESOURCE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的资源类型: {request.resource_type}",
        )

    return StreamingResponse(
        _stream_resource_generation(
            request.student_id,
            request.resource_type,
            request.topic,
            request.course_name,
            request.difficulty,
            db,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/batch-generate")
async def batch_generate_resources(
    request: BatchGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    _feature=Depends(require_feature("resource_generation")),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    for rt in request.resource_types:
        if rt not in settings.ALLOWED_RESOURCE_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的资源类型: {rt}",
            )

    results = []
    for resource_type in request.resource_types:
        try:
            llm = get_llm()
            prompt_template = RESOURCE_PROMPTS.get(
                resource_type, RESOURCE_PROMPTS["doc"]
            )
            prompt = prompt_template.format(
                course_name=request.course_name or "通用课程",
                topic=request.topic,
                difficulty=request.difficulty,
            )
            response = await llm.ainvoke([
                SystemMessage(content="你是一位专业的课程内容生成老师。只返回JSON格式，不要其他内容。"),
                HumanMessage(content=prompt),
            ])

            content_str = response.content.strip()
            if content_str.startswith("```"):
                lines = content_str.split("\n")
                content_str = "\n".join(lines[1:-1])

            content = json.loads(content_str)
            content["generated_at"] = datetime.now().isoformat()

        except Exception as e:
            logger.error(f"LLM批量生成资源失败: {e}")
            content = _create_default_resource_content(
                request.topic, request.course_name, request.difficulty
            )

        content_data = _make_content_data(
            resource_type, request.topic, request.course_name, request.difficulty, content
        )
        record = GeneratedContent(
            student_id=request.student_id,
            content_type=_content_type_key(resource_type),
            topic=request.topic,
            content_data=content_data,
        )
        db.add(record)
        await db.flush()
        await db.commit()

        results.append(_resource_to_dict(record))

    return {
        "student_id": request.student_id,
        "total_generated": len(results),
        "resources": results,
    }


@router.get("/{student_id}")
async def get_student_resources(
    student_id: str,
    resource_type: Optional[str] = Query(default=None, description="按类型过滤"),
    course_name: Optional[str] = Query(default=None, description="按课程过滤"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    stmt = select(GeneratedContent).where(
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type.like("resource:%"),
    )
    if resource_type:
        stmt = stmt.where(GeneratedContent.content_type == _content_type_key(resource_type))

    result = await db.execute(stmt.order_by(GeneratedContent.created_at.desc()))
    records = result.scalars().all()

    resources = []
    for record in records:
        rd = _resource_to_dict(record)
        if course_name:
            data = rd.get("content", {})
            if isinstance(data, dict) and data.get("course_name") != course_name:
                continue
        resources.append(rd)

    return {
        "student_id": student_id,
        "total": len(resources),
        "resources": resources,
    }


@router.get("/{student_id}/{resource_id}")
async def get_specific_resource(
    student_id: str,
    resource_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    stmt = select(GeneratedContent).where(
        GeneratedContent.id == resource_id,
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type.like("resource:%"),
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="资源未找到")

    return {"student_id": student_id, "resource": _resource_to_dict(record)}


@router.delete("/{resource_id}")
async def delete_resource(
    resource_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    stmt = select(GeneratedContent).where(
        GeneratedContent.id == resource_id,
        GeneratedContent.content_type.like("resource:%"),
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="资源未找到")
    if current_user["student_id"] != record.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    await db.delete(record)
    await db.flush()
    await db.commit()

    return {"resource_id": resource_id, "message": "资源已删除", "success": True}


@router.post("/generate-video")
async def generate_video(
    request: VideoGenerateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    生成概念动画视频

    接收概念名称和解释，调用视频生成服务生成概念动画。
    如果视频服务不可用，返回降级结果（概念解释本身）。
    """
    try:
        result = await video_generation_service.generate_animation_for_concept(
            concept=request.concept,
            explanation=request.explanation,
        )
        return {
            "success": result.get("status") == "success",
            "data": result,
        }
    except Exception as e:
        logger.error(f"视频生成端点异常: {e}")
        return {
            "success": False,
            "data": {
                "status": "fallback",
                "video_url": "",
                "concept": request.concept,
                "explanation": request.explanation,
                "fallback_reason": str(e),
                "message": f"视频生成服务异常: {str(e)}",
            },
        }
