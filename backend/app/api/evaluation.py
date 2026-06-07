import json
import uuid
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db, async_session_maker
from app.core.subscription_guard import require_feature
from app.models.chat import GeneratedContent
from app.models.quiz_attempt import QuizAttempt
from app.models.student import StudentProfile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


class SubmitAnswerRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    question_id: str = Field(..., description="问题ID")
    question_content: str = Field(..., description="问题内容")
    student_answer: str = Field(..., description="学生答案")
    correct_answer: str = Field(default="", description="正确答案")
    question_type: str = Field(default="single_choice", description="问题类型")
    course_name: str = Field(default="", description="课程名称")


DIFFICULTY_MAP = {"easy": 2, "medium": 3, "hard": 4, "beginner": 1, "advanced": 5}

class GenerateQuizRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    course_name: str = Field(..., description="课程名称")
    topic: str = Field(default="", description="测验主题")
    question_count: int = Field(default=5, ge=1, le=20, description="题目数量")
    difficulty: Any = Field(default=3, description="难度等级(1-5整数或easy/medium/hard)")
    question_types: List[str] = Field(
        default=["single_choice", "true_false", "short_answer"],
        description="题目类型",
    )


class AnalyzeRequest(BaseModel):
    student_id: str = Field(..., description="学生ID")
    course_name: str = Field(default="", description="课程名称")
    time_range: str = Field(default="all", description="时间范围: week, month, all")


_llm: Optional[ChatOpenAI] = None


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            model=settings.OPENAI_MODEL,
            temperature=0.4,
        )
    return _llm


QUIZ_GENERATION_PROMPT = """你是一位专业的课程出题老师，需要为大学生生成测验题目。

课程：{course_name}
主题：{topic}
难度等级（1-5）：{difficulty}
题目数量：{count}
题目类型：{types}

请生成符合要求的测验题目，以JSON格式返回，格式如下：
{{
  "questions": [
    {{
      "id": "q1",
      "type": "single_choice",
      "content": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "answer": "A. 选项1",
      "difficulty": {difficulty},
      "estimated_time": 60,
      "explanation": "详细解释为什么正确答案正确，包括推理过程和依据",
      "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2"],
      "hint": "帮助学生思考的提示，不直接给出答案",
      "related_topics": ["相关知识点1", "相关知识点2"]
    }},
    {{
      "id": "q2",
      "type": "true_false",
      "content": "判断题题目内容",
      "options": ["正确", "错误"],
      "answer": "正确",
      "difficulty": {difficulty},
      "estimated_time": 30,
      "explanation": "详细解释为什么正确答案正确，包括推理过程和依据",
      "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2"],
      "hint": "帮助学生思考的提示，不直接给出答案",
      "related_topics": ["相关知识点1", "相关知识点2"]
    }},
    {{
      "id": "q3",
      "type": "short_answer",
      "content": "简答题题目内容",
      "answer": "参考答案",
      "answer_hint": "答题提示",
      "difficulty": {difficulty},
      "estimated_time": 120,
      "explanation": "详细解释参考答案的要点和逻辑",
      "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2"],
      "hint": "帮助学生思考的提示，不直接给出答案",
      "related_topics": ["相关知识点1", "相关知识点2"]
    }}
  ]
}}

要求：
- 题目必须专业、准确，符合大学课程水平
- 单选题必须有4个选项，只有一个正确答案
- 判断题的答案只能是"正确"或"错误"
- 简答题提供参考答案和答题提示
- 每道题都要有详细的答案解析
- 每道题必须包含explanation（详细解析）、common_mistakes（2-3个常见错误）、hint（提示）、related_topics（相关知识点）
- explanation要解释为什么正确答案正确，而不仅仅重复答案
- common_mistakes要描述学生容易犯的具体错误及原因
- hint要引导学生思考方向，不直接暴露答案
- related_topics要列出与本题相关的知识领域
- 难度要匹配指定的难度等级
- 只返回JSON，不要其他内容
"""

ANSWER_EVALUATION_PROMPT = """你是一位专业的课程老师，需要评估学生的答案。

题目：{question}
题目类型：{question_type}
学生答案：{student_answer}
正确答案：{correct_answer}
课程：{course_name}

请评估学生的答案是否正确，并给出详细反馈。以JSON格式返回：
{{
  "is_correct": true或false,
  "feedback": "具体的反馈，明确指出哪里错了、为什么错、如何改进",
  "score": 0到100的分数,
  "knowledge_gaps": ["识别出的知识盲区1", "知识盲区2"],
  "recommended_review": ["建议复习的知识点1", "知识点2"],
  "similar_questions_hint": "针对同类题型的解题提示和思路指导"
}}

要求：
- 对于选择题和判断题，严格判断对错
- 对于简答题，根据答案的完整性和准确性给分
- feedback必须具体指出错误之处，解释错误原因，并给出改进方向
- knowledge_gaps要根据学生的错误推断其知识盲区
- recommended_review要给出具体的复习建议
- similar_questions_hint要提供同类题目的通用解题思路
- 不要使用Markdown格式
- 只返回JSON，不要其他内容
"""


async def _get_evaluations(
    db: AsyncSession,
    student_id: str,
    course_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    stmt = select(GeneratedContent).where(
        GeneratedContent.student_id == student_id,
        GeneratedContent.content_type == "evaluation",
    ).order_by(GeneratedContent.created_at)
    result = await db.execute(stmt)
    records = result.scalars().all()

    evaluations: List[Dict[str, Any]] = []
    for record in records:
        data = record.content_data
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                continue
        if course_name and data.get("course_name") != course_name:
            continue
        evaluations.append(data)
    return evaluations


@router.post("/submit-answer")
async def submit_answer(
    request: SubmitAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    evaluation_id = str(uuid.uuid4())[:8]

    if request.question_type == "short_answer" and request.correct_answer:
        try:
            llm = get_llm()
            prompt = ANSWER_EVALUATION_PROMPT.format(
                question=request.question_content,
                question_type=request.question_type,
                student_answer=request.student_answer,
                correct_answer=request.correct_answer,
                course_name=request.course_name,
            )
            response = await llm.ainvoke([
                SystemMessage(content="你是一位专业的课程评估老师。只返回JSON格式。"),
                HumanMessage(content=prompt),
            ])
            result = json.loads(response.content)
            is_correct = result.get("is_correct", False)
            feedback = result.get("feedback", "")
            knowledge_gaps = result.get("knowledge_gaps", [])
            recommended_review = result.get("recommended_review", [])
            similar_questions_hint = result.get("similar_questions_hint", "")
        except Exception as e:
            logger.warning(f"LLM评估答案失败，使用简单比较: {e}")
            is_correct = request.student_answer.strip() == request.correct_answer.strip()
            feedback = _generate_simple_feedback(
                request.question_content,
                request.student_answer,
                request.correct_answer,
                is_correct,
            )
            knowledge_gaps = []
            recommended_review = []
            similar_questions_hint = ""
    else:
        is_correct = request.student_answer.strip() == request.correct_answer.strip()
        feedback = _generate_simple_feedback(
            request.question_content,
            request.student_answer,
            request.correct_answer,
            is_correct,
        )
        knowledge_gaps = []
        recommended_review = []
        similar_questions_hint = ""

    evaluation = {
        "id": evaluation_id,
        "student_id": request.student_id,
        "question_id": request.question_id,
        "question_content": request.question_content,
        "student_answer": request.student_answer,
        "correct_answer": request.correct_answer,
        "is_correct": is_correct,
        "question_type": request.question_type,
        "course_name": request.course_name,
        "evaluated_at": datetime.now().isoformat(),
        "feedback": feedback,
        "knowledge_gaps": knowledge_gaps,
        "recommended_review": recommended_review,
        "similar_questions_hint": similar_questions_hint,
    }

    record = GeneratedContent(
        student_id=request.student_id,
        content_type="evaluation",
        topic=request.course_name,
        content_data=json.dumps(evaluation, ensure_ascii=False),
    )
    db.add(record)

    attempt = QuizAttempt(
        student_id=request.student_id,
        course_name=request.course_name,
        topic="",
        question_id=request.question_id,
        question_type=request.question_type,
        question_content=request.question_content,
        student_answer=request.student_answer,
        correct_answer=request.correct_answer,
        is_correct=1 if is_correct else 0,
        score=100.0 if is_correct else 0.0,
        time_spent_seconds=0,
        feedback=feedback,
    )
    db.add(attempt)

    await db.flush()
    await db.commit()

    # 构建返回结果
    result = {
        "evaluation_id": evaluation_id,
        "is_correct": is_correct,
        "feedback": feedback,
        "knowledge_gaps": knowledge_gaps,
        "recommended_review": recommended_review,
        "similar_questions_hint": similar_questions_hint,
        "message": "答案已提交并评估",
    }

    # 自适应闭环：答错时自动触发路径调整和资源再生成
    if not is_correct:
        try:
            from app.services.adaptive_loop_service import adaptive_loop_service

            # 获取学生画像
            profile = {}
            try:
                profile_result = await db.execute(
                    select(StudentProfile).where(
                        StudentProfile.student_id == request.student_id
                    )
                )
                profile_record = profile_result.scalar_one_or_none()
                if profile_record:
                    profile = {
                        "student_id": profile_record.student_id,
                        "name": profile_record.name or "",
                        "cognitive_style": profile_record.cognitive_style or "",
                        "learning_pace": profile_record.learning_pace or "",
                        "major": profile_record.major or "",
                        "grade_level": profile_record.grade_level or "",
                        "strengths": profile_record.strengths or [],
                        "weaknesses": profile_record.weaknesses or [],
                        "preferred_resource_types": profile_record.preferred_resource_types or [],
                        "knowledge_base_level": profile_record.knowledge_base_level or "",
                        "target_courses": profile_record.target_courses or [],
                        "learning_goals": profile_record.learning_goals or [],
                    }
            except Exception as profile_err:
                logger.warning(f"获取学生画像失败: {profile_err}")

            # 获取当前学习路径
            current_path = None
            try:
                async with async_session_maker() as path_session:
                    path_stmt = select(GeneratedContent).where(
                        GeneratedContent.student_id == request.student_id,
                        GeneratedContent.content_type == "path",
                        GeneratedContent.topic == request.course_name,
                    )
                    path_result = await path_session.execute(path_stmt)
                    path_record = path_result.scalar_one_or_none()
                    if path_record:
                        current_path = json.loads(path_record.content_data)
            except Exception as path_err:
                logger.warning(f"获取学习路径失败: {path_err}")

            # 执行自适应闭环
            loop_result = await adaptive_loop_service.run_post_evaluation_loop(
                student_profile=profile,
                evaluation_results=evaluation,
                learning_path=current_path,
            )
            result["adaptive_adjustments"] = loop_result
        except Exception as e:
            logger.warning(f"自适应闭环执行失败: {e}")

    return result


def _generate_simple_feedback(
    question: str,
    student_answer: str,
    correct_answer: str,
    is_correct: bool,
) -> str:
    if is_correct:
        return f"回答正确！你对「{question}」的理解是准确的，继续保持！"
    else:
        return f"回答有误。你的答案是「{student_answer}」，正确答案是「{correct_answer}」。建议回顾相关知识点。"


@router.post("/generate-quiz")
async def generate_quiz(
    request: GenerateQuizRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    _feature=Depends(require_feature("evaluation")),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    
    difficulty = request.difficulty
    if isinstance(difficulty, str):
        difficulty = DIFFICULTY_MAP.get(difficulty.lower(), 3)
    elif isinstance(difficulty, int):
        difficulty = max(1, min(5, difficulty))
    else:
        difficulty = 3
    
    topic = request.topic or request.course_name
    type_names = {
        "single_choice": "单选题",
        "true_false": "判断题",
        "short_answer": "简答题",
    }
    types_str = "、".join([type_names.get(t, t) for t in request.question_types])

    try:
        llm = get_llm()
        prompt = QUIZ_GENERATION_PROMPT.format(
            course_name=request.course_name,
            topic=topic,
            difficulty=difficulty,
            count=request.question_count,
            types=types_str,
        )
        response = await llm.ainvoke([
            SystemMessage(content="你是一位专业的课程出题老师。只返回JSON格式，不要其他内容。"),
            HumanMessage(content=prompt),
        ])

        content = response.content.strip()
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1])

        quiz_data = json.loads(content)
        questions = quiz_data.get("questions", [])

        for i, q in enumerate(questions):
            q["id"] = q.get("id", f"quiz_{i + 1}")
            q["number"] = i + 1
            q["difficulty"] = request.difficulty
            q["estimated_time"] = q.get("estimated_time", 60)

        quiz = {
            "id": str(uuid.uuid4()),
            "student_id": request.student_id,
            "course_name": request.course_name,
            "topic": topic,
            "difficulty": request.difficulty,
            "total_questions": len(questions),
            "generated_at": datetime.now().isoformat(),
            "questions": questions,
        }

        return quiz

    except Exception as e:
        logger.error(f"LLM生成测验失败: {e}")
        raise HTTPException(
            status_code=500,
            detail="生成测验失败，请稍后重试",
        )


@router.get("/progress/{student_id}")
async def get_progress_report(
    student_id: str,
    course_name: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user["student_id"] != student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    evaluations = await _get_evaluations(db, student_id, course_name)

    total = len(evaluations)
    correct = sum(1 for e in evaluations if e.get("is_correct", False))
    accuracy = round(correct / total * 100, 1) if total > 0 else 0

    by_type: Dict[str, Dict[str, int]] = {}
    for e in evaluations:
        q_type = e.get("question_type", "unknown")
        if q_type not in by_type:
            by_type[q_type] = {"total": 0, "correct": 0}
        by_type[q_type]["total"] += 1
        if e.get("is_correct", False):
            by_type[q_type]["correct"] += 1

    type_report = {}
    for t, counts in by_type.items():
        type_report[t] = {
            "total": counts["total"],
            "correct": counts["correct"],
            "accuracy": round(counts["correct"] / counts["total"] * 100, 1) if counts["total"] > 0 else 0,
        }

    strengths = []
    weaknesses = []
    for t, report in type_report.items():
        if report["accuracy"] >= 70:
            strengths.append(t)
        else:
            weaknesses.append(t)

    report = {
        "student_id": student_id,
        "course_name": course_name or "全部课程",
        "total_questions": total,
        "correct_answers": correct,
        "accuracy": accuracy,
        "by_question_type": type_report,
        "summary": {
            "strengths": strengths,
            "weaknesses": weaknesses,
            "recommendation": (
                "你的整体表现不错，继续保持！" if accuracy >= 70
                else "建议针对薄弱知识点加强练习"
            ),
        },
        "generated_at": datetime.now().isoformat(),
    }

    return report


@router.post("/analyze")
async def analyze_performance(
    request: AnalyzeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    _feature=Depends(require_feature("evaluation")),
):
    if current_user["student_id"] != request.student_id and current_user.get("role") not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="无权访问该资源")
    evaluations = await _get_evaluations(db, request.student_id, request.course_name)

    total = len(evaluations)
    if total == 0:
        return {
            "student_id": request.student_id,
            "course_name": request.course_name or "全部课程",
            "time_range": request.time_range,
            "total_evaluations": 0,
            "accuracy": 0,
            "level": "暂无数据",
            "recommendation": "暂无评估数据，请先完成一些练习后再来分析。",
            "next_steps": ["完成一次测验来获取学习分析"],
            "generated_at": datetime.now().isoformat(),
        }

    correct = sum(1 for e in evaluations if e.get("is_correct", False))
    accuracy = round(correct / total * 100, 1)

    wrong_questions = [e for e in evaluations if not e.get("is_correct", False)]
    wrong_summary = "\n".join([
        f"- {e.get('question_content', '未知题目')}（你的答案: {e.get('student_answer', '')}，正确答案: {e.get('correct_answer', '')}）"
        for e in wrong_questions[:5]
    ])

    try:
        llm = get_llm()
        analysis_prompt = f"""你是一位学习分析专家，请根据以下数据为学生提供个性化学习分析。

课程：{request.course_name or "全部课程"}
总答题数：{total}
正确数：{correct}
正确率：{accuracy}%

错题摘要：
{wrong_summary if wrong_summary else "全部正确，没有错题"}

请以JSON格式返回分析结果：
{{
  "level": "当前水平评价（优秀/良好/一般/需要提升）",
  "recommendation": "个性化学习建议，不要使用Markdown格式",
  "next_steps": ["具体的下一步行动建议1", "建议2", "建议3"]
}}

只返回JSON，不要其他内容。"""

        response = await llm.ainvoke([
            SystemMessage(content="你是一位学习分析专家。只返回JSON格式。"),
            HumanMessage(content=analysis_prompt),
        ])

        content = response.content.strip()
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1])

        result = json.loads(content)
        level = result.get("level", "一般")
        recommendation = result.get("recommendation", "")
        next_steps = result.get("next_steps", [])

    except Exception as e:
        logger.warning(f"LLM学习分析失败，使用默认分析: {e}")
        if accuracy >= 85:
            level = "优秀"
            recommendation = "你对该课程的知识掌握得很好，可以尝试更具挑战性的内容。"
            next_steps = ["尝试综合性项目实践", "探索该领域的前沿研究"]
        elif accuracy >= 70:
            level = "良好"
            recommendation = "你的基础知识较为扎实，但仍有提升空间。"
            next_steps = ["针对错题进行针对性复习", "多做综合性练习题"]
        elif accuracy >= 50:
            level = "一般"
            recommendation = "你掌握了一半左右的知识点，需要更加系统地回顾和练习。"
            next_steps = ["重新梳理基础概念", "从简单的练习题开始逐步提高"]
        else:
            level = "需要提升"
            recommendation = "目前的知识掌握程度还不够理想，建议从基础开始重新学习。"
            next_steps = ["从最基础的概念开始学习", "制定详细的学习计划"]

    analysis = {
        "student_id": request.student_id,
        "course_name": request.course_name or "全部课程",
        "time_range": request.time_range,
        "total_evaluations": total,
        "accuracy": accuracy,
        "level": level,
        "recommendation": recommendation,
        "next_steps": next_steps,
        "generated_at": datetime.now().isoformat(),
    }

    return analysis
