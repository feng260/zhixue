import json
import math
import uuid
import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.core.config import settings
from app.models.student import CATSession, CATResponse

logger = logging.getLogger(__name__)

THETA_MIN = -4.0
THETA_MAX = 4.0
THETA_PRIOR_MEAN = 0.0
THETA_PRIOR_SD = 1.0
EAP_QUADRATURE_POINTS = 61
MAX_ITEMS = 20
SE_THRESHOLD = 0.3
D_CONST = 1.7


def _prob_3pl(theta: float, a: float, b: float, c: float) -> float:
    z = D_CONST * a * (theta - b)
    z = max(-30.0, min(30.0, z))
    return c + (1.0 - c) / (1.0 + math.exp(-z))


def _info_3pl(theta: float, a: float, b: float, c: float) -> float:
    p = _prob_3pl(theta, a, b, c)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return (a ** 2) * ((p - c) ** 2) * (1.0 - p) / (((1.0 - c) ** 2) * p * (1.0 - p))


def _eap_estimate(
    responses: List[Dict[str, Any]],
    prior_mean: float = THETA_PRIOR_MEAN,
    prior_sd: float = THETA_PRIOR_SD,
) -> Tuple[float, float]:
    points = []
    step = (THETA_MAX - THETA_MIN) / (EAP_QUADRATURE_POINTS - 1)
    for i in range(EAP_QUADRATURE_POINTS):
        points.append(THETA_MIN + i * step)

    prior_var = prior_sd ** 2

    numerator = 0.0
    denominator = 0.0

    for theta in points:
        prior = math.exp(-0.5 * ((theta - prior_mean) ** 2) / prior_var) / (
            prior_sd * math.sqrt(2.0 * math.pi)
        )

        likelihood = 1.0
        for r in responses:
            a, b, c = r["a"], r["b"], r["c"]
            p = _prob_3pl(theta, a, b, c)
            if r["correct"]:
                likelihood *= max(p, 1e-10)
            else:
                likelihood *= max(1.0 - p, 1e-10)

        weight = likelihood * prior
        numerator += theta * weight
        denominator += weight

    if denominator <= 0.0:
        return prior_mean, prior_sd

    theta_est = numerator / denominator

    var_num = 0.0
    for theta in points:
        prior = math.exp(-0.5 * ((theta - prior_mean) ** 2) / prior_var) / (
            prior_sd * math.sqrt(2.0 * math.pi)
        )
        likelihood = 1.0
        for r in responses:
            a, b, c = r["a"], r["b"], r["c"]
            p = _prob_3pl(theta, a, b, c)
            if r["correct"]:
                likelihood *= max(p, 1e-10)
            else:
                likelihood *= max(1.0 - p, 1e-10)

        weight = likelihood * prior
        var_num += ((theta - theta_est) ** 2) * weight

    se = math.sqrt(var_num / denominator) if denominator > 0 else prior_sd
    return theta_est, se


def _theta_to_level(theta: float) -> str:
    if theta >= 2.0:
        return "优秀"
    elif theta >= 1.0:
        return "良好"
    elif theta >= -0.5:
        return "中等"
    elif theta >= -1.5:
        return "需要提升"
    else:
        return "基础薄弱"


class CATService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def start_adaptive_test(
        self, student_id: str, course_name: str, topic: str = ""
    ) -> Dict[str, Any]:
        session_id = str(uuid.uuid4())[:12]
        session = CATSession(
            id=session_id,
            student_id=student_id,
            course_name=course_name,
            topic=topic,
            current_theta=0.0,
            se=1.0,
            status="active",
        )
        self.db.add(session)
        await self.db.flush()

        questions = await self._generate_question_pool(course_name, topic)
        if not questions:
            return {
                "session_id": session_id,
                "status": "no_questions",
                "message": "无法生成题目，请稍后重试",
            }

        pool_data = json.dumps(questions, ensure_ascii=False)
        session.topic = topic + "|||POOL|||" + pool_data
        await self.db.flush()

        return {
            "session_id": session_id,
            "status": "active",
            "current_theta": 0.0,
            "se": 1.0,
            "message": "自适应测试已开始",
        }

    async def get_next_question(self, session_id: str) -> Dict[str, Any]:
        stmt = select(CATSession).where(CATSession.id == session_id)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session:
            return {"error": "会话不存在"}
        if session.status != "active":
            return {"status": "completed", "message": "测试已结束"}

        responses_stmt = select(CATResponse).where(CATResponse.session_id == session_id)
        resp_result = await self.db.execute(responses_stmt)
        existing_responses = resp_result.scalars().all()

        if self._should_stop(session, existing_responses):
            session.status = "completed"
            await self.db.flush()
            return await self.get_test_result(session_id)

        all_questions = self._load_question_pool(session)
        answered_ids = {r.question_id for r in existing_responses}
        available = [q for q in all_questions if q["id"] not in answered_ids]

        if not available:
            session.status = "completed"
            await self.db.flush()
            return await self.get_test_result(session_id)

        next_q = self._select_next_question(session.current_theta, available)

        return {
            "status": "active",
            "question": {
                "id": next_q["id"],
                "type": next_q.get("type", "single_choice"),
                "content": next_q["content"],
                "options": next_q.get("options", []),
                "difficulty": next_q.get("difficulty", 3),
            },
            "current_theta": round(session.current_theta, 4),
            "se": round(session.se, 4),
            "answered_count": len(existing_responses),
            "max_items": MAX_ITEMS,
        }

    async def submit_answer(
        self, session_id: str, question_id: str, answer: str
    ) -> Dict[str, Any]:
        stmt = select(CATSession).where(CATSession.id == session_id)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session:
            return {"error": "会话不存在"}
        if session.status != "active":
            return {"error": "测试已结束"}

        all_questions = self._load_question_pool(session)
        question = None
        for q in all_questions:
            if q["id"] == question_id:
                question = q
                break

        if not question:
            return {"error": "题目不存在"}

        correct_answer = question.get("answer", "")
        is_correct = answer.strip() == correct_answer.strip()

        theta_before = session.current_theta
        info = _info_3pl(theta_before, question["a"], question["b"], question["c"])

        irt_responses = await self._build_irt_responses(session_id, is_correct, question)

        theta_after, se_after = _eap_estimate(irt_responses)

        session.current_theta = theta_after
        session.se = se_after

        cat_resp = CATResponse(
            session_id=session_id,
            question_id=question_id,
            correct=1 if is_correct else 0,
            theta_before=theta_before,
            theta_after=theta_after,
            info=info,
        )
        self.db.add(cat_resp)
        await self.db.flush()

        responses_stmt = select(CATResponse).where(CATResponse.session_id == session_id)
        resp_result = await self.db.execute(responses_stmt)
        all_responses = resp_result.scalars().all()

        if self._should_stop(session, all_responses):
            session.status = "completed"
            await self.db.flush()

        return {
            "is_correct": is_correct,
            "correct_answer": correct_answer if not is_correct else "",
            "theta_before": round(theta_before, 4),
            "theta_after": round(theta_after, 4),
            "se": round(se_after, 4),
            "info": round(info, 4),
            "status": session.status,
            "explanation": question.get("explanation", ""),
        }

    async def get_test_result(self, session_id: str) -> Dict[str, Any]:
        stmt = select(CATSession).where(CATSession.id == session_id)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session:
            return {"error": "会话不存在"}

        responses_stmt = select(CATResponse).where(CATResponse.session_id == session_id)
        resp_result = await self.db.execute(responses_stmt)
        responses = resp_result.scalars().all()

        theta = session.current_theta
        se = session.se
        ci_lower = theta - 1.96 * se
        ci_upper = theta + 1.96 * se
        level = _theta_to_level(theta)
        correct_count = sum(1 for r in responses if r.correct)

        return {
            "session_id": session_id,
            "status": session.status,
            "theta": round(theta, 4),
            "se": round(se, 4),
            "ci_lower": round(ci_lower, 4),
            "ci_upper": round(ci_upper, 4),
            "level": level,
            "total_questions": len(responses),
            "correct_count": correct_count,
            "accuracy": round(correct_count / len(responses), 4) if responses else 0.0,
            "course_name": session.course_name,
            "topic": session.topic.split("|||POOL|||")[0] if "|||POOL|||" in (session.topic or "") else session.topic,
            "responses": [r.to_dict() for r in responses],
        }

    def _estimate_theta(self, responses: List[Dict[str, Any]]) -> Tuple[float, float]:
        return _eap_estimate(responses)

    def _select_next_question(
        self, theta: float, available_questions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        best_q = None
        best_info = -1.0
        for q in available_questions:
            info = _info_3pl(theta, q["a"], q["b"], q["c"])
            if info > best_info:
                best_info = info
                best_q = q
        return best_q or available_questions[0]

    def _should_stop(self, session: CATSession, responses: List) -> bool:
        if len(responses) >= MAX_ITEMS:
            return True
        if len(responses) >= 5 and session.se < SE_THRESHOLD:
            return True
        return False

    async def _build_irt_responses(
        self, session_id: str, new_correct: bool, new_question: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        stmt = select(CATResponse).where(CATResponse.session_id == session_id)
        result = await self.db.execute(stmt)
        existing = result.scalars().all()

        all_questions = self._load_question_pool(
            (await self.db.execute(select(CATSession).where(CATSession.id == session_id))).scalar_one()
        )
        q_map = {q["id"]: q for q in all_questions}

        irt_responses = []
        for r in existing:
            q = q_map.get(r.question_id)
            if q:
                irt_responses.append({
                    "a": q["a"],
                    "b": q["b"],
                    "c": q["c"],
                    "correct": bool(r.correct),
                })

        irt_responses.append({
            "a": new_question["a"],
            "b": new_question["b"],
            "c": new_question["c"],
            "correct": new_correct,
        })

        return irt_responses

    def _load_question_pool(self, session: CATSession) -> List[Dict[str, Any]]:
        topic_field = session.topic or ""
        if "|||POOL|||" not in topic_field:
            return []
        _, pool_json = topic_field.split("|||POOL|||", 1)
        try:
            return json.loads(pool_json)
        except (json.JSONDecodeError, TypeError):
            return []

    async def _generate_question_pool(
        self, course_name: str, topic: str
    ) -> List[Dict[str, Any]]:
        try:
            llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.5,
            )
            prompt = CAT_QUESTION_PROMPT.format(
                course_name=course_name,
                topic=topic or course_name,
            )
            response = await llm.ainvoke([
                SystemMessage(content="你是一位专业的课程出题老师。只返回JSON格式，不要其他内容。"),
                HumanMessage(content=prompt),
            ])
            content = response.content.strip()
            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1])

            data = json.loads(content)
            questions = data.get("questions", [])

            for i, q in enumerate(questions):
                q["id"] = q.get("id", f"cat_{i + 1}")
                q.setdefault("type", "single_choice")
                q.setdefault("difficulty", 3)
                q.setdefault("a", 1.0 + (q.get("difficulty", 3) - 1) * 0.3)
                q.setdefault("b", -2.0 + (q.get("difficulty", 3) - 1) * 1.0)
                q.setdefault("c", 0.2 if q.get("type") == "single_choice" else 0.0)

            return questions

        except Exception as e:
            logger.error(f"LLM生成CAT题库失败: {e}")
            return self._generate_fallback_pool(course_name)


    def _generate_fallback_pool(self, course_name: str) -> List[Dict[str, Any]]:
        difficulties = [1, 2, 3, 4, 5]
        pool = []
        for i, diff in enumerate(difficulties):
            a = 0.8 + diff * 0.3
            b = -2.0 + (diff - 1) * 1.0
            c = 0.2
            for j in range(4):
                pool.append({
                    "id": f"cat_fb_{i * 4 + j + 1}",
                    "type": "single_choice",
                    "content": f"{course_name} 难度{diff}级 第{j + 1}题（示例题目，请替换为实际题目）",
                    "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
                    "answer": "A. 选项1",
                    "difficulty": diff,
                    "a": a,
                    "b": b,
                    "c": c,
                    "explanation": "示例解析",
                })
        return pool


CAT_QUESTION_PROMPT = """你是一位专业的课程出题老师，需要为自适应测试生成题库。

课程：{course_name}
主题：{topic}

请生成20道单选题，覆盖不同难度等级（1-5级各约4题），以JSON格式返回：
{{
  "questions": [
    {{
      "id": "cat_1",
      "type": "single_choice",
      "content": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "answer": "A. 选项1",
      "difficulty": 3,
      "explanation": "答案解析"
    }}
  ]
}}

要求：
- 题目必须专业、准确，符合大学课程水平
- 每道题必须有4个选项，只有一个正确答案
- 难度从1到5递增：1=入门，2=基础，3=中等，4=进阶，5=高级
- 每个难度等级约4道题
- 每道题都要有explanation（详细解析）
- 只返回JSON，不要其他内容
"""
