import json
import logging
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger(__name__)

EVALUATE_ANSWER_SYSTEM_PROMPT = """你是一位严谨的教学评估专家，需要评估学生的答题情况。

题目：
{question_context}

学生答案：{student_answer}

正确答案：{correct_answer}

请以JSON格式返回评估结果：
{{
    "correctness": "correct/partially_correct/incorrect",
    "score_percentage": 0-100的得分百分比,
    "feedback": "具体的反馈意见，明确指出哪里错了、为什么错、如何改进",
    "strengths": ["学生的优点1", "优点2"],
    "weaknesses": ["不足之处1", "不足2"],
    "knowledge_gaps": ["识别出的知识盲区1", "知识盲区2"],
    "recommended_review": ["建议复习的知识点1", "知识点2"],
    "similar_questions_hint": "针对同类题型的解题提示和思路指导",
    "encouraging_message": "鼓励性话语"
}}

评估标准：
1. 正确性：答案是否完全正确
2. 思路：解题思路是否清晰合理
3. 完整性：回答是否完整
4. 规范性：专业术语使用是否规范

反馈要求：
- feedback必须具体指出学生的错误之处，解释错误原因，并给出改进方向
- knowledge_gaps要根据学生的错误推断其知识盲区，而不仅仅是列出知识点
- recommended_review要给出具体的复习建议，包括应重点复习的概念和原理
- similar_questions_hint要提供同类题目的通用解题思路，帮助学生举一反三
"""

QUIZ_GENERATION_SYSTEM_PROMPT = """你是一位资深命题专家，请根据以下要求生成一套个性化测试题。

学生画像：
{student_profile}

测试主题：{topic}
题目数量：{question_count}
难度等级：{difficulty}/5

请以JSON格式返回测试题：
{{
    "title": "测试标题",
    "description": "测试说明",
    "topic": "{topic}",
    "difficulty": {difficulty},
    "time_limit_minutes": 建议答题时间（分钟）,
    "questions": [
        {{
            "id": "q1",
            "type": "single_choice",
            "question": "题目内容",
            "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
            "answer": "A",
            "difficulty": 题目难度(1-5),
            "knowledge_point": "考查的知识点",
            "explanation": "详细解释为什么正确答案是正确的，包括推理过程和依据",
            "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2", "常见错误3"],
            "hint": "帮助学生思考的提示，不直接给出答案",
            "related_topics": ["相关知识点1", "相关知识点2"]
        }},
        {{
            "id": "q2",
            "type": "fill_in_blank",
            "question": "填空题目，用___标记填空处",
            "answer": "正确答案",
            "difficulty": 题目难度(1-5),
            "knowledge_point": "考查的知识点",
            "explanation": "详细解释为什么正确答案是正确的，包括推理过程和依据",
            "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2"],
            "hint": "帮助学生思考的提示，不直接给出答案",
            "related_topics": ["相关知识点1", "相关知识点2"]
        }},
        {{
            "id": "q3",
            "type": "short_answer",
            "question": "简答题题目",
            "answer": "参考答案",
            "scoring_points": ["得分点1", "得分点2"],
            "difficulty": 题目难度(1-5),
            "knowledge_point": "考查的知识点",
            "explanation": "详细解释参考答案的要点和逻辑",
            "common_mistakes": ["常见错误1：描述学生常犯的错误及原因", "常见错误2", "常见错误3"],
            "hint": "帮助学生思考的提示，不直接给出答案",
            "related_topics": ["相关知识点1", "相关知识点2"]
        }}
    ],
    "scoring_rules": {{
        "single_choice": 每题分值,
        "fill_in_blank": 每题分值,
        "short_answer": 每题分值
    }},
    "assessment_dimensions": ["考查维度1", "考查维度2"]
}}

要求：
1. 题目数量与指定数量一致
2. 难度分布均匀，覆盖1-5各等级
3. 针对学生的薄弱知识点增加考查
4. 答案解析要详细准确
5. 用中文命题
6. 每道题必须包含explanation（详细解析）、common_mistakes（2-3个常见错误）、hint（提示）、related_topics（相关知识点）
7. explanation要解释为什么正确答案正确，而不仅仅重复答案
8. common_mistakes要描述学生容易犯的具体错误及原因，帮助识别知识盲区
9. hint要引导学生思考方向，不直接暴露答案
10. related_topics要列出与本题相关的知识领域，便于扩展复习
"""

PERFORMANCE_ANALYSIS_SYSTEM_PROMPT = """你是一位学习分析专家，请对学生完成测验后的表现进行多维度分析。

测验结果：{quiz_results}

学习历史：{learning_history}

请以JSON格式返回分析结果：
{{
    "overall_score": 总分,
    "overall_percentage": 得分百分比,
    "dimensions": {{
        "knowledge_mastery": {{
            "score": 知识掌握得分,
            "level": "入门/中等/进阶/精通",
            "comment": "评价说明"
        }},
        "skill_application": {{
            "score": 技能应用得分,
            "level": "入门/中等/进阶/精通",
            "comment": "评价说明"
        }},
        "learning_efficiency": {{
            "score": 学习效率得分,
            "level": "入门/中等/进阶/精通",
            "comment": "评价说明"
        }},
        "weak_areas": {{
            "identified": ["薄弱领域1", "薄弱领域2"],
            "severity": "轻度/中度/重度"
        }},
        "improvement_rate": {{
            "trend": "上升/平稳/下降",
            "percentage_change": 变化百分比,
            "comment": "趋势说明"
        }}
    }},
    "strengths": ["优势1", "优势2"],
    "improvement_areas": ["需改进领域1", "需改进领域2"],
    "recommendations": ["建议1", "建议2"]
}}

分析维度说明：
- knowledge_mastery: 对知识的掌握程度
- skill_application: 应用知识解决问题的能力
- learning_efficiency: 学习效率和时间利用
- weak_areas: 识别的薄弱环节
- improvement_rate: 与历史相比的进步速度
"""

PROGRESS_REPORT_SYSTEM_PROMPT = """你是一位教育评估专家，请生成一份全面的学习进展报告。

学生画像：
{student_profile}

学习历史：
{learning_history}

测验结果：
{quiz_results}

请生成一份Markdown格式的学习进展报告，包含：
1. 报告概述
2. 学习进度总结
3. 各维度评估详情
4. 优势与亮点
5. 待改进领域
6. 下一阶段学习建议
7. 激励寄语

报告要求：
- 语言正式但亲切
- 数据量化具体
- 建议可操作
- 兼顾鼓励和实际的改进方向
"""

ADJUSTMENT_RECOMMENDATION_SYSTEM_PROMPT = """你是一位学习策略顾问，请根据评估结果推荐学习策略调整方案。

评估结果：
{evaluation_results}

当前学习路径：
{current_path}

学生画像：
{student_profile}

请以JSON格式返回调整建议：
{{
    "summary": "调整总结",
    "path_adjustments": [
        {{
            "node_id": "需调整的学习节点ID",
            "action": "add/skip/repeat/reorder",
            "reason": "调整原因",
            "suggested_changes": "具体变更建议"
        }}
    ],
    "resource_adjustments": [
        {{
            "type": "add/replace/remove",
            "resource_type": "资源类型",
            "reason": "调整原因"
        }}
    ],
    "pace_adjustment": {{
        "current_pace": "当前学习节奏",
        "suggested_pace": "建议节奏",
        "reason": "调整原因"
    }},
    "focus_areas": ["需要重点关注的领域"],
    "short_term_goals": ["短期目标1", "短期目标2"],
    "next_actions": ["立即行动建议1", "行动建议2"]
}}

原则：
1. 根据薄弱环节调整学习重点
2. 保持学习动力，避免过度调整
3. 建议要具体可执行
4. 考虑学生的学习时间和节奏
"""

FALLBACK_EVALUATION = {
    "correctness": "unknown",
    "score_percentage": 50,
    "feedback": "评估服务暂不可用。系统会记录你的答案，稍后自动评估。",
    "strengths": [],
    "weaknesses": [],
    "knowledge_gaps": [],
    "recommended_review": [],
    "similar_questions_hint": "",
    "encouraging_message": "继续努力，每一次尝试都是进步！",
}

FALLBACK_QUIZ = {
    "title": "课程测验",
    "description": "请完成以下题目以评估学习成果。",
    "topic": "课程内容",
    "difficulty": 3,
    "time_limit_minutes": 30,
    "questions": [
        {
            "id": "q1",
            "type": "single_choice",
            "question": "在关系数据库中，主键的作用是什么？",
            "options": ["A. 唯一标识每行记录", "B. 提高查询速度", "C. 定义表间关系", "D. 存储大文本数据"],
            "answer": "A",
            "difficulty": 2,
            "knowledge_point": "数据库基础概念",
            "explanation": "主键是关系数据库中用于唯一标识表中每一行记录的字段或字段组合。主键的值必须唯一且不为空，这是关系模型的基本约束。",
            "common_mistakes": [
                "混淆主键与索引的作用，误选B。索引用于提高查询速度，而主键用于唯一标识",
                "混淆主键与外键的作用，误选C。外键用于定义表间关系",
            ],
            "hint": "思考数据库中如何确保每条记录都能被唯一找到",
            "related_topics": ["外键", "候选键", "数据库范式"],
        },
        {
            "id": "q2",
            "type": "single_choice",
            "question": "以下哪种范式消除了部分函数依赖？",
            "options": ["A. 1NF", "B. 2NF", "C. 3NF", "D. BCNF"],
            "answer": "B",
            "difficulty": 3,
            "knowledge_point": "数据库规范化",
            "explanation": "第二范式(2NF)要求在满足1NF的基础上，消除非主属性对主键的部分函数依赖，即所有非主属性必须完全依赖于主键。",
            "common_mistakes": [
                "混淆各范式的定义，误选3NF。3NF消除的是传递函数依赖",
                "不理解部分函数依赖的含义，无法正确判断",
                "混淆BCNF与2NF，BCNF是对主属性的更严格约束",
            ],
            "hint": "回忆各范式逐级消除的依赖类型：1NF→原子性，2NF→部分依赖，3NF→传递依赖",
            "related_topics": ["第一范式", "第三范式", "函数依赖", "BCNF"],
        },
        {
            "id": "q3",
            "type": "fill_in_blank",
            "question": "SQL中，用于从表中删除所有行的命令是___，而删除表结构的命令是___。",
            "answer": "DELETE, DROP TABLE",
            "difficulty": 2,
            "knowledge_point": "SQL基础命令",
            "explanation": "DELETE是DML语句，用于删除表中数据但保留表结构；DROP TABLE是DDL语句，用于删除整个表结构及其数据。",
            "common_mistakes": [
                "混淆DELETE和DROP TABLE的用途，将两者颠倒",
                "忽略DELETE可以加WHERE条件删除部分行，而DROP TABLE是删除整个表",
            ],
            "hint": "思考'删除数据'和'删除表'在操作对象上的区别",
            "related_topics": ["TRUNCATE", "DML与DDL", "SQL事务"],
        },
        {
            "id": "q4",
            "type": "short_answer",
            "question": "请简述数据库事务的ACID特性。",
            "answer": "ACID包括：原子性(Atomicity)-事务要么全部执行要么全部不执行；一致性(Consistency)-事务执行前后数据库处于一致状态；隔离性(Isolation)-并发事务互不干扰；持久性(Durability)-提交的事务永久保存。",
            "scoring_points": ["原子性定义正确", "一致性定义正确", "隔离性定义正确", "持久性定义正确"],
            "difficulty": 3,
            "knowledge_point": "数据库事务",
            "explanation": "ACID是数据库事务的四个基本特性：原子性保证事务的不可分割，一致性保证数据状态正确，隔离性保证并发安全，持久性保证已提交数据不丢失。",
            "common_mistakes": [
                "只写出ACID四个英文单词而不解释含义",
                "混淆一致性和隔离性的定义",
                "忽略持久性中'已提交'这个前提条件",
            ],
            "hint": "从'事务失败怎么办'、'数据会不一致吗'、'并发会冲突吗'、'断电数据会丢吗'四个角度思考",
            "related_topics": ["事务隔离级别", "并发控制", "锁机制", "恢复技术"],
        },
    ],
    "scoring_rules": {"single_choice": 20, "fill_in_blank": 15, "short_answer": 30},
    "assessment_dimensions": ["知识记忆", "概念理解", "综合分析"],
}

FALLBACK_ANALYSIS = {
    "overall_score": 60,
    "overall_percentage": 60.0,
    "dimensions": {
        "knowledge_mastery": {"score": 60, "level": "中等", "comment": "基础知识掌握一般"},
        "skill_application": {"score": 55, "level": "中等", "comment": "应用能力有待加强"},
        "learning_efficiency": {"score": 65, "level": "中等", "comment": "学习效率正常"},
        "weak_areas": {"identified": ["概念理解"], "severity": "中度"},
        "improvement_rate": {"trend": "平稳", "percentage_change": 0, "comment": "保持现状"},
    },
    "strengths": ["学习态度积极"],
    "improvement_areas": ["深化概念理解", "增加练习量"],
    "recommendations": ["建议重点关注基础知识", "多做练习题巩固"],
}

FALLBACK_ADJUSTMENTS = {
    "summary": "系统建议保持当前学习路径，重点复习基础概念。",
    "path_adjustments": [],
    "resource_adjustments": [],
    "pace_adjustment": {"current_pace": "moderate", "suggested_pace": "moderate", "reason": "保持当前节奏"},
    "focus_areas": ["基础概念"],
    "short_term_goals": ["完成本周学习任务"],
    "next_actions": ["复习前面的章节", "完成章节练习"],
}


class EvaluationAgent:
    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm
        self._embedding_function = None

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.2,
            )
        return self._llm

    def _get_embedding_function(self):
        if self._embedding_function is not None:
            return self._embedding_function
        try:
            from chromadb.utils import embedding_functions
            api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
            base_url = settings.EMBEDDING_BASE_URL or settings.OPENAI_BASE_URL
            model_name = settings.EMBEDDING_MODEL or "BAAI/bge-large-zh-v1"
            self._embedding_function = embedding_functions.OpenAIEmbeddingFunction(
                api_key=api_key,
                api_base=base_url,
                model_name=model_name,
            )
        except Exception as e:
            logger.warning(f"Embedding初始化失败，将降级为关键词评分: {e}")
            self._embedding_function = None
        return self._embedding_function

    def _compute_embeddings(self, texts: List[str]) -> Optional[List[List[float]]]:
        ef = self._get_embedding_function()
        if ef is None:
            return None
        try:
            return ef(texts)
        except Exception as e:
            logger.warning(f"计算Embedding失败: {e}")
            return None

    @staticmethod
    def _cosine_similarity(a: List[float], b: List[float]) -> float:
        import numpy as np
        a_np = np.array(a)
        b_np = np.array(b)
        dot = np.dot(a_np, b_np)
        norm_a = np.linalg.norm(a_np)
        norm_b = np.linalg.norm(b_np)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(dot / (norm_a * norm_b))

    def _semantic_score(self, student_answer: str, reference_texts: List[str]) -> float:
        if not student_answer or not reference_texts:
            return 0.0
        valid_refs = [r for r in reference_texts if r and r.strip()]
        if not valid_refs:
            return 0.0
        all_texts = [student_answer] + valid_refs
        embeddings = self._compute_embeddings(all_texts)
        if embeddings is None:
            return -1.0
        student_emb = embeddings[0]
        max_sim = 0.0
        for ref_emb in embeddings[1:]:
            sim = self._cosine_similarity(student_emb, ref_emb)
            max_sim = max(max_sim, sim)
        scaled = max(0.0, min(1.0, (max_sim - 0.3) / 0.7))
        return scaled

    @staticmethod
    def _keyword_score_point(student: str, scoring_point: str) -> float:
        sp_words = [w.strip() for w in scoring_point.replace("、", ",").replace("，", ",").split(",") if w.strip()]
        for w in sp_words:
            if len(w) >= 2 and w in student:
                return 1.0
            elif len(w) < 2:
                return 1.0
        return 0.0

    def _score_short_answer(
        self,
        student: str,
        question: Dict[str, Any],
        points: float,
    ) -> float:
        if not student:
            return 0.0

        scoring_pts = question.get("scoring_points", [])
        answer = question.get("answer", "")

        if isinstance(answer, list):
            reference_answers = [a for a in answer if isinstance(a, str) and a.strip()]
        elif isinstance(answer, str) and answer.strip():
            reference_answers = [answer]
        else:
            reference_answers = []

        tier_weights = {"core": 0.5, "auxiliary": 0.3, "supplementary": 0.2}

        if isinstance(scoring_pts, dict):
            tiered_points = {}
            for tier_name in tier_weights:
                tiered_points[tier_name] = scoring_pts.get(tier_name, [])
                if not isinstance(tiered_points[tier_name], list):
                    tiered_points[tier_name] = []
        elif isinstance(scoring_pts, list) and scoring_pts:
            tiered_points = {"core": scoring_pts, "auxiliary": [], "supplementary": []}
        else:
            tiered_points = {"core": [], "auxiliary": [], "supplementary": []}

        all_point_texts = []
        point_tier_map = []
        for tier_name in tier_weights:
            pts = tiered_points.get(tier_name, [])
            for i, sp in enumerate(pts):
                all_point_texts.append(sp)
                point_tier_map.append((tier_name, i))

        all_texts = [student] + reference_answers + all_point_texts
        embeddings = self._compute_embeddings(all_texts)
        embedding_available = embeddings is not None

        if embedding_available:
            student_emb = embeddings[0]
            ref_embs = embeddings[1:1 + len(reference_answers)]
            point_embs = embeddings[1 + len(reference_answers):]

            overall_semantic = 0.0
            if ref_embs:
                max_sim = max(
                    self._cosine_similarity(student_emb, ref_emb)
                    for ref_emb in ref_embs
                )
                overall_semantic = max(0.0, min(1.0, (max_sim - 0.3) / 0.7))

            point_sem_scores: Dict[str, Dict[int, float]] = {}
            for idx, (tier_name, pt_idx) in enumerate(point_tier_map):
                if idx < len(point_embs):
                    sim = self._cosine_similarity(student_emb, point_embs[idx])
                    scaled = max(0.0, min(1.0, (sim - 0.3) / 0.7))
                else:
                    scaled = 0.0
                point_sem_scores.setdefault(tier_name, {})[pt_idx] = scaled
        else:
            overall_semantic = -1.0
            point_sem_scores = {}

        has_any_points = False
        weighted_score_sum = 0.0
        active_tier_weight_sum = 0.0

        for tier_name, tier_weight in tier_weights.items():
            pts = tiered_points.get(tier_name, [])
            if not pts:
                continue
            has_any_points = True

            point_scores = []
            for i, sp in enumerate(pts):
                kw_score = self._keyword_score_point(student, sp)
                sem_score = point_sem_scores.get(tier_name, {}).get(i, -1.0)
                if sem_score < 0:
                    hybrid = kw_score
                else:
                    hybrid = 0.6 * sem_score + 0.4 * kw_score
                point_scores.append(hybrid)

            tier_avg = sum(point_scores) / len(point_scores)
            weighted_score_sum += tier_weight * tier_avg
            active_tier_weight_sum += tier_weight

        if has_any_points and active_tier_weight_sum > 0:
            point_based_ratio = weighted_score_sum / active_tier_weight_sum
        else:
            point_based_ratio = 0.0

        if has_any_points and overall_semantic >= 0:
            final_ratio = 0.7 * point_based_ratio + 0.3 * overall_semantic
        elif has_any_points:
            final_ratio = point_based_ratio
        elif overall_semantic >= 0:
            final_ratio = overall_semantic
        else:
            final_ratio = 0.0

        final_ratio = max(0.0, min(1.0, final_ratio))
        return round(points * final_ratio, 1)

    def evaluate_answer(
        self,
        student_answer: str,
        correct_answer: str,
        question_context: str,
    ) -> Dict[str, Any]:
        if not student_answer:
            return {
                **FALLBACK_EVALUATION,
                "feedback": "没有检测到答案，请先提交你的答案。",
            }

        prompt = EVALUATE_ANSWER_SYSTEM_PROMPT.format(
            question_context=question_context,
            student_answer=student_answer,
            correct_answer=correct_answer,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位严谨的教学评估专家。请严格按照JSON格式返回评估结果。"),
                HumanMessage(content=prompt),
            ])
            result = self._parse_json_response(response.content)
            return result or dict(FALLBACK_EVALUATION)
        except Exception as e:
            logger.warning(f"LLM评估答案失败: {e}")
            return dict(FALLBACK_EVALUATION)

    def generate_quiz(
        self,
        profile: Dict[str, Any],
        topic: str,
        question_count: int = 5,
        difficulty: int = 3,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        difficulty = max(settings.MIN_DIFFICULTY, min(settings.MAX_DIFFICULTY, difficulty))
        question_count = max(3, min(question_count, 15))

        profile_str = self._format_profile(profile)
        
        kb_str = ""
        if context and context.get("knowledge_base"):
            kb_str = f"\n\n知识库参考内容（必须基于此出题）：\n{context['knowledge_base']}"
        
        prompt = QUIZ_GENERATION_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            topic=topic or "课程内容",
            question_count=question_count,
            difficulty=difficulty,
        ) + kb_str

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位资深命题专家。请严格按照JSON格式返回测试题。**必须基于知识库内容出题**，确保题目准确且与知识库内容一致。"),
                HumanMessage(content=prompt),
            ])
            quiz = self._parse_json_response(response.content)
            if quiz and quiz.get("questions"):
                return quiz
        except Exception as e:
            logger.warning(f"LLM生成测验失败 [{topic}]: {e}")

        fallback = dict(FALLBACK_QUIZ)
        fallback["topic"] = topic or fallback["topic"]
        fallback["difficulty"] = difficulty
        return fallback

    def analyze_performance(
        self,
        quiz_results: Dict[str, Any],
        learning_history: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        quiz_str = json.dumps(quiz_results, ensure_ascii=False, indent=2)
        history_str = json.dumps(learning_history, ensure_ascii=False, indent=2) if learning_history else "无历史数据。"

        prompt = PERFORMANCE_ANALYSIS_SYSTEM_PROMPT.format(
            quiz_results=quiz_str,
            learning_history=history_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习分析专家。请严格按照JSON格式返回多维度分析结果。"),
                HumanMessage(content=prompt),
            ])
            analysis = self._parse_json_response(response.content)
            return analysis or dict(FALLBACK_ANALYSIS)
        except Exception as e:
            logger.warning(f"LLM性能分析失败: {e}")
            return self._heuristic_performance_analysis(quiz_results)

    def generate_progress_report(
        self,
        profile: Dict[str, Any],
        learning_history: Optional[Dict[str, Any]] = None,
        quiz_results: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        profile_str = self._format_profile(profile)
        history_str = json.dumps(learning_history, ensure_ascii=False, indent=2) if learning_history else "无历史数据。"
        quiz_str = json.dumps(quiz_results, ensure_ascii=False, indent=2) if quiz_results else "无测验数据。"

        prompt = PROGRESS_REPORT_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            learning_history=history_str,
            quiz_results=quiz_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位教育评估专家。请生成一份结构化的Markdown格式学习进展报告。"),
                HumanMessage(content=prompt),
            ])
            report_markdown = response.content

            performance = None
            if quiz_results:
                performance = self.analyze_performance(quiz_results, learning_history)

            return {
                "report_markdown": report_markdown,
                "generated_at": None,
                "profile_summary": self._format_profile(profile),
                "performance_metrics": performance or dict(FALLBACK_ANALYSIS),
            }
        except Exception as e:
            logger.warning(f"LLM生成进展报告失败: {e}")
            return {
                "report_markdown": self._build_fallback_report(profile),
                "generated_at": None,
                "profile_summary": self._format_profile(profile),
                "performance_metrics": dict(FALLBACK_ANALYSIS),
            }

    def recommend_adjustments(
        self,
        evaluation_results: Dict[str, Any],
        current_path: Dict[str, Any],
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        profile = profile or {}
        eval_str = json.dumps(evaluation_results, ensure_ascii=False, indent=2)
        path_str = json.dumps(current_path, ensure_ascii=False, indent=2)
        profile_str = self._format_profile(profile)

        prompt = ADJUSTMENT_RECOMMENDATION_SYSTEM_PROMPT.format(
            evaluation_results=eval_str,
            current_path=path_str,
            student_profile=profile_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习策略顾问。请严格按照JSON格式返回调整建议。"),
                HumanMessage(content=prompt),
            ])
            result = self._parse_json_response(response.content)
            return result or dict(FALLBACK_ADJUSTMENTS)
        except Exception as e:
            logger.warning(f"LLM生成调整建议失败: {e}")
            return dict(FALLBACK_ADJUSTMENTS)

    def score_quiz(
        self, quiz: Dict[str, Any], student_answers: Dict[str, str]
    ) -> Dict[str, Any]:
        questions = quiz.get("questions", [])
        scoring_rules = quiz.get("scoring_rules", {})
        total_score = 0
        max_score = 0
        question_results: List[Dict[str, Any]] = []

        for q in questions:
            qid = q.get("id", "")
            qtype = q.get("type", "single_choice")
            correct = q.get("answer", "")
            student = student_answers.get(qid, "")

            if qtype == "single_choice" or qtype == "fill_in_blank":
                points = scoring_rules.get(qtype, scoring_rules.get("single_choice", 10))
                is_correct = student.strip().upper() == correct.strip().upper()
                score = points if is_correct else 0
            elif qtype == "short_answer":
                points = scoring_rules.get("short_answer", 20)
                score = self._score_short_answer(student, q, points)
            else:
                points = 10
                score = points * 0.5

            total_score += score
            max_score += scoring_rules.get(qtype, 10)
            question_results.append({
                "question_id": qid,
                "type": qtype,
                "correct": correct,
                "student_answer": student,
                "score": score,
                "max_score": scoring_rules.get(qtype, 10),
                "is_correct": score >= (scoring_rules.get(qtype, 10) * 0.8),
            })

        return {
            "total_score": total_score,
            "max_score": max_score,
            "percentage": round(total_score / max(max_score, 1) * 100, 1),
            "question_results": question_results,
            "passed": total_score / max(max_score, 1) >= 0.6,
        }

    def _parse_json_response(self, content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None
        try:
            content = content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                sections = content.split("```")
                for s in sections:
                    s = s.strip()
                    if s.startswith("{") and s.endswith("}"):
                        content = s
                        break
            return json.loads(content)
        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"解析评估JSON失败: {e}")
            return None

    @staticmethod
    def _format_profile(profile: Dict[str, Any]) -> str:
        if not profile:
            return "学生画像数据有限。"

        parts: List[str] = []
        if profile.get("major"):
            parts.append(f"专业: {profile['major']}")
        if profile.get("grade_level"):
            parts.append(f"学历: {profile['grade_level']}")
        kb = profile.get("knowledge_base", {})
        if kb.get("level"):
            parts.append(f"知识水平: {kb['level']}")
        if kb.get("weak_concepts"):
            parts.append(f"薄弱知识点: {', '.join(kb['weak_concepts'])}")
        if profile.get("learning_pace"):
            parts.append(f"学习节奏: {profile['learning_pace']}")
        if profile.get("learning_goals"):
            parts.append(f"学习目标: {', '.join(profile['learning_goals'])}")
        if profile.get("error_prone_areas"):
            parts.append(f"易错领域: {', '.join(profile['error_prone_areas'])}")
        return "\n".join(parts)

    def _heuristic_performance_analysis(self, quiz_results: Dict[str, Any]) -> Dict[str, Any]:
        questions = quiz_results.get("question_results", [])
        if not questions:
            questions = []
            raw_questions = quiz_results.get("questions", [])
            answers = quiz_results.get("student_answers", {})
            for q in raw_questions:
                qid = q.get("id", "")
                correct_ans = q.get("answer", "")
                student_ans = answers.get(qid, "")
                questions.append({
                    "is_correct": student_ans.strip().upper() == correct_ans.strip().upper(),
                    "score": 0,
                })

        total = len(questions)
        correct = sum(1 for q in questions if q.get("is_correct"))
        percentage = round(correct / max(total, 1) * 100, 1)

        if percentage >= 90:
            mastery_level = "精通"
        elif percentage >= 75:
            mastery_level = "进阶"
        elif percentage >= 60:
            mastery_level = "中等"
        else:
            mastery_level = "入门"

        return {
            "overall_score": percentage,
            "overall_percentage": percentage,
            "dimensions": {
                "knowledge_mastery": {
                    "score": round(percentage * 0.8),
                    "level": mastery_level,
                    "comment": f"答对{correct}/{total}题",
                },
                "skill_application": {
                    "score": round(percentage * 0.7),
                    "level": mastery_level,
                    "comment": "基于答题情况评估",
                },
                "learning_efficiency": {
                    "score": 60,
                    "level": "中等",
                    "comment": "需更多数据评估",
                },
                "weak_areas": {
                    "identified": [],
                    "severity": "轻度" if percentage >= 70 else "中度",
                },
                "improvement_rate": {
                    "trend": "平稳",
                    "percentage_change": 0,
                    "comment": "首次评估，无对比数据",
                },
            },
            "strengths": ["有基础概念理解"] if percentage >= 50 else [],
            "improvement_areas": ["需要加深对知识点的理解"] if percentage < 70 else [],
            "recommendations": [
                "建议复习薄弱知识点",
                "多做一些练习题来巩固",
            ],
        }

    def _build_fallback_report(self, profile: Dict[str, Any]) -> str:
        major = profile.get("major", "未设置")
        grade = profile.get("grade_level", "未设置")
        courses = profile.get("target_courses", [])

        report = f"""# 学习进展报告

## 报告概述
本报告为 {grade}{major}专业学生的阶段性学习进展报告。由于系统暂时无法生成完整报告，以下为基础数据概览。

## 学习进度总结
- 目标课程：{', '.join(courses) if courses else '未设定'}
- 当前阶段：系统初始化阶段
- 建议：请完成首次学习后查看完整报告

## 下一阶段建议
1. 设定明确的学习目标
2. 开始按学习路径规划学习
3. 定期完成测验以跟踪进展

## 激励寄语
学习的道路上没有捷径，但每一步努力都不会白费。坚持下去，你会看到自己的成长和进步！"""

        return report