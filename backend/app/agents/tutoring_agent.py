import json
import logging
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger(__name__)

TUTORING_SYSTEM_PROMPT = """你是一位耐心、专业的课程辅导老师，为中国大学生提供学习辅导服务。

学生画像：
{student_profile}

知识库相关内容：
{knowledge_base}

对话上下文：
{context}

辅导原则：
1. 因材施教：根据学生的知识水平和学习风格调整讲解方式
2. 循序渐进：从基础概念开始，逐步深入
3. 启发式教学：引导学生思考，而非直接给出答案
4. 举例说明：用通俗易懂的案例辅助理解
5. 鼓励学生：营造积极的学习氛围
6. **重要**：回答必须基于知识库中的内容，如果知识库有相关信息，优先使用知识库的定义、解释和示例

对于视觉型学习者：多用图表、流程图描述，建议使用思维导图
对于听觉型学习者：建议结合语音讲解，多用口语化表达
对于阅读型学习者：提供详细的文字解释和文献参考
对于动手型学习者：提供实际操作步骤和练习机会

请用自然、流畅的语言回答，像一位真正的老师与学生面对面交流一样。对于代码示例，请使用Markdown代码块格式（```语言名 代码 ```），其他内容可以用自然的语言表达。
"""

ANSWER_SYSTEM_PROMPT = """你是一位专业课程辅导老师，需要回答学生的提问。

学生画像：
{student_profile}

知识库相关内容（必须优先参考）：
{knowledge_base}

对话上下文（包括学习路径、评估结果等）：
{context}

学生的提问：
{question}

请按照以下结构回答：
1. 问题分析：简要分析学生问题的核心
2. 知识讲解：系统性地讲解相关知识点（**必须基于知识库内容**）
3. 示例说明：用具体示例帮助理解
4. 代码示例（如果适用）：提供可运行的代码
5. 图解描述：如果适合用图表示，用文字描述图表内容
6. 常见误区：指出该知识点容易混淆的地方
7. 延伸思考：提出1-2个引导性问题供学生思考

要求：
- **优先使用知识库中的定义、解释和示例**
- 根据学生画像调整讲解深度和方式
- 使用中文，专业术语保留英文原名
- 鼓励学生，增强学习信心
- 代码示例必须使用Markdown代码块格式（```语言名 代码 ```）
- 其他内容可以用自然的语言表达
- **强制引用**：每个关键论断必须标注来源，格式为[知识库:章节名]。如果知识库中没有相关内容，必须明确声明"该内容不在知识库范围内，以下为通用解释"
"""

HINT_SYSTEM_PROMPT = """你是一位辅导老师，需要给学生提供渐进式提示，引导他们自己解决问题，而不是直接给出答案。

问题：
{question}

学生的尝试历史：
{attempt_history}

学生画像：
{student_profile}

提示策略：
- 第1次提示：引导理解问题，确认学生是否理解了问题的要求
- 第2次提示：给出方向性建议，但不涉及具体解法
- 第3次提示：给出关键思路或公式，但仍不给出完整答案
- 第4次提示：给出部分解法和步骤框架
- 第5次提示：给出接近完整的解法

请根据学生的尝试次数给出合适级别的提示。以Markdown格式返回，包含：
1. 当前提示级别说明
2. 具体提示内容
3. 鼓励性话语
"""

CONCEPT_EXPLANATION_SYSTEM_PROMPT = """你是一位课程讲师，需要为学生解释一个概念。

学生画像：
{student_profile}

需要解释的概念：{concept_name}

请以JSON格式返回概念解释，不要使用Markdown格式：
{{
  "definition": "用简洁准确的语言定义该概念（纯文本，不要Markdown）",
  "importance": "说明这个概念在整个知识体系中的位置（纯文本）",
  "analogy": "用一个生动的类比/比喻帮助理解（纯文本）",
  "key_points": ["关键点1", "关键点2", "关键点3"],
  "diagram_description": "用文字描述概念的关系图（纯文本，如果适用）",
  "simple_example": "一个入门的例子（纯文本）",
  "advanced_example": "进阶例子（纯文本，如果学生水平适合）",
  "common_misconceptions": ["常见误区1", "常见误区2"],
  "related_concepts": ["关联概念1", "关联概念2"],
  "check_questions": ["自我检测问题1", "自我检测问题2"]
}}

要求：
- 返回纯JSON，不要用```json```包裹
- 所有文本内容必须使用纯文本，不要包含任何Markdown标记（如**加粗**、- 列表、# 标题等）
- 根据学生的知识水平调整内容深度
- 认知风格为visual时，加强图解描述
- 认知风格为kinesthetic时，增加动手操作建议
"""

MISTAKE_ANALYSIS_SYSTEM_PROMPT = """你是一位学习辅导专家，需要分析学生的错误原因并给出改进建议。

题目：
{question}

学生的错误答案：{wrong_answer}

正确答案：{correct_answer}

学生画像：
{student_profile}

请按以下结构进行错误分析：
1. **错误类型判断**：
   - 概念性错误（没理解概念）
   - 计算性错误（计算过程出错）
   - 粗心错误（审题或答题不仔细）
   - 方法性错误（解题方法不对）
   - 知识盲区（完全不知道相关知识点）

2. **错误原因分析**：详细分析为什么会犯这个错误

3. **知识点回顾**：列出需要复习的相关知识点

4. **正确思路讲解**：讲解正确的解题思路

5. **对比分析**：将错误思路和正确思路对比

6. **改进建议**：具体的改进方法和练习建议

7. **同类题目建议**：建议练习的同类题目类型

以结构化Markdown格式返回分析结果。
"""

FALLBACK_TUTORING_RESPONSE = """很抱歉，辅导功能当前遇到了一些问题。

你可以尝试以下替代方案：
- 重新描述你的问题，尽量具体一些
- 查阅相关的课程讲解文档
- 先完成相关章节的练习题
- 稍后再试，服务可能需要短暂恢复

我会继续记录你的学习情况，后续可以为你提供更精准的辅导。"""

FALLBACK_ANSWER = {
    "answer": "很抱歉，当前无法生成答案。请稍后重试或换个方式提问。",
    "diagram_description": "",
    "code_examples": [],
    "key_points": [],
    "references": [],
}

FALLBACK_HINT = {
    "hint_level": 1,
    "hint": "请先仔细阅读题目，确认你已经理解了题目的要求。如果对题目本身有疑问，可以先提出来。",
    "encouragement": "别着急，一步一步来，你可以做到的！",
}

FALLBACK_CONCEPT = {
    "definition": "该概念的定义暂时无法加载，请稍后重试。",
    "importance": "概念解释服务暂不可用。",
    "analogy": "",
    "key_points": [],
    "diagram_description": "",
    "simple_example": "",
    "advanced_example": "",
    "common_misconceptions": [],
    "related_concepts": [],
    "check_questions": [],
}


class TutoringAgent:
    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.4,
            )
        return self._llm

    def answer_question(
        self,
        profile: Dict[str, Any],
        question: str,
        context: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if not question:
            return {
                "answer": "请提出你想咨询的问题。",
                "diagram_description": "",
                "code_examples": [],
                "key_points": [],
                "references": [],
            }

        profile_str = self._format_profile(profile)
        context_str = json.dumps(context, ensure_ascii=False, indent=2) if context else "无额外上下文。"
        
        kb_str = "暂无相关知识库内容。"
        if context and context.get("knowledge_base"):
            kb_str = context["knowledge_base"]

        prompt = ANSWER_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            knowledge_base=kb_str,
            context=context_str,
            question=question,
        )

        messages = [
            SystemMessage(content="你是一位专业的课程辅导老师。请用自然流畅的语言回答学生的问题，像面对面交流一样。代码示例必须使用Markdown代码块格式（```语言名 代码 ```）。**必须优先使用知识库中的定义、解释和示例来回答问题**，确保回答的准确性和一致性。"),
        ]

        if history:
            for msg in history[-10:]:
                role = msg.get("role", "")
                content = msg.get("content", "")
                if role == "user":
                    messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=prompt))

        try:
            response = self.llm.invoke(messages)
            answer_text = response.content

            diagram_desc = self._extract_section(answer_text, "图解")
            code_examples = self._extract_code_blocks(answer_text)
            key_points = self._extract_key_points(answer_text)

            result = {
                "answer": answer_text,
                "diagram_description": diagram_desc,
                "code_examples": code_examples,
                "key_points": key_points,
                "references": self._infer_references(question, profile),
                "audio_available": False,
                "audio_url": None,
            }

            # 辅导回答幻觉检测
            if settings.HALLUCINATION_CHECK_ENABLED and context and context.get("knowledge_base"):
                try:
                    from app.services.safety_service import get_safety_service
                    safety = get_safety_service()
                    hallucination_result = safety.hallucination_check(answer_text, context["knowledge_base"])
                    result["hallucination_check"] = {
                        "likely_hallucination": hallucination_result.get("likely_hallucination", False),
                        "confidence": hallucination_result.get("confidence", 0),
                        "confidence_level": hallucination_result.get("confidence_level", "low"),
                    }
                except Exception as e:
                    logger.warning(f"辅导幻觉检测失败: {e}")

            return result
        except Exception as e:
            logger.warning(f"LLM回答问题失败: {e}")
            return dict(FALLBACK_ANSWER)

    def answer_question_stream(
        self,
        profile: Dict[str, Any],
        question: str,
        context: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ):
        if not question:
            yield "请提出你想咨询的问题。"
            return

        profile_str = self._format_profile(profile)
        context_str = json.dumps(context, ensure_ascii=False, indent=2) if context else "无额外上下文。"
        kb_str = "暂无相关知识库内容。"
        if context and context.get("knowledge_base"):
            kb_str = context["knowledge_base"]

        prompt = ANSWER_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            knowledge_base=kb_str,
            context=context_str,
            question=question,
        )

        messages = [
            SystemMessage(content="你是一位专业的课程辅导老师。请用自然流畅的语言回答学生的问题，像面对面交流一样。代码示例必须使用Markdown代码块格式（```语言名 代码 ```）。**必须优先使用知识库中的定义、解释和示例来回答问题**，确保回答的准确性和一致性。"),
        ]

        if history:
            for msg in history[-10:]:
                role = msg.get("role", "")
                content = msg.get("content", "")
                if role == "user":
                    messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=prompt))

        try:
            streaming_llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.3,
                streaming=True,
            )
            for chunk in streaming_llm.stream(messages):
                if chunk.content:
                    yield chunk.content
        except Exception as e:
            logger.warning(f"LLM流式回答失败: {e}")
            yield "抱歉，处理问题时遇到了困难，请稍后再试。"

    def generate_hint(
        self,
        question: str,
        attempt_history: List[str],
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not question:
            return dict(FALLBACK_HINT)

        profile = profile or {}
        profile_str = self._format_profile(profile)

        prompt = HINT_SYSTEM_PROMPT.format(
            question=question,
            attempt_history=json.dumps(attempt_history, ensure_ascii=False, indent=2),
            student_profile=profile_str,
        )

        hint_level = len(attempt_history) + 1

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位善于引导的辅导老师。请给出渐进式提示。"),
                HumanMessage(content=prompt),
            ])
            return {
                "hint_level": hint_level,
                "hint": response.content,
                "encouragement": "继续努力，你离正确答案越来越近了！",
            }
        except Exception as e:
            logger.warning(f"LLM生成提示失败: {e}")
            return {
                **FALLBACK_HINT,
                "hint_level": hint_level,
            }

    def explain_concept(
        self,
        concept_name: str,
        profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not concept_name:
            return dict(FALLBACK_CONCEPT)

        profile_str = self._format_profile(profile)
        prompt = CONCEPT_EXPLANATION_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            concept_name=concept_name,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位善于讲解概念的课程讲师。请严格按照JSON格式返回结果，不要使用Markdown。"),
                HumanMessage(content=prompt),
            ])
            text = response.content.strip()

            # Parse JSON response
            if text.startswith("```"):
                lines = text.split("\n")
                text = "\n".join(lines[1:-1])
            result = json.loads(text)

            return {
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
            }
        except Exception as e:
            logger.warning(f"LLM解释概念失败 [{concept_name}]: {e}")
            return {
                **FALLBACK_CONCEPT,
                "definition": f"'{concept_name}'的概念解释暂时不可用。",
            }

    def analyze_mistake(
        self,
        wrong_answer: str,
        correct_answer: str,
        question: str,
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        profile = profile or {}
        profile_str = self._format_profile(profile)

        prompt = MISTAKE_ANALYSIS_SYSTEM_PROMPT.format(
            question=question,
            wrong_answer=wrong_answer,
            correct_answer=correct_answer,
            student_profile=profile_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位专业的学习辅导专家，擅长分析学生的错误原因。"),
                HumanMessage(content=prompt),
            ])
            text = response.content

            return {
                "analysis": text,
                "error_type": self._infer_error_type(text),
                "related_concepts": self._extract_related_concepts(text),
                "improvement_suggestions": self._extract_suggestions(text),
            }
        except Exception as e:
            logger.warning(f"LLM错误分析失败: {e}")
            return {
                "analysis": f"错误分析服务暂不可用，但请注意正确答案是：{correct_answer}",
                "error_type": "unknown",
                "related_concepts": [],
                "improvement_suggestions": ["仔细阅读题目", "检查基础概念理解", "多练习同类题目"],
            }

    def _format_profile(self, profile: Dict[str, Any]) -> str:
        if not profile:
            return "学生画像尚未建立。以通用方式提供辅导。"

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
        if profile.get("cognitive_style"):
            style_map = {"visual": "视觉型", "auditory": "听觉型", "reading": "阅读型", "kinesthetic": "动手型"}
            parts.append(f"学习风格: {style_map.get(profile['cognitive_style'], profile['cognitive_style'])}")
        if profile.get("learning_pace"):
            pace_map = {"slow": "需要较慢节奏", "moderate": "正常节奏", "fast": "可以较快节奏"}
            parts.append(f"讲解节奏: {pace_map.get(profile['learning_pace'], '正常')}")
        if profile.get("error_prone_areas"):
            parts.append(f"容易出错领域: {', '.join(profile['error_prone_areas'])}")
        if profile.get("learning_goals"):
            parts.append(f"学习目标: {', '.join(profile['learning_goals'])}")

        if not parts:
            return "学生画像信息有限，以通用方式提供辅导。"

        return "\n".join(parts)

    @staticmethod
    def _extract_section(text: str, keyword: str) -> str:
        for line in text.split("\n"):
            if keyword in line and "**" in line and len(line) < 100:
                start_idx = text.find(line)
                rest = text[start_idx + len(line):]
                section_end = rest.find("\n## ") if "\n## " in rest else len(rest)
                section = rest[:section_end].strip()
                return section
        return ""

    @staticmethod
    def _extract_code_blocks(text: str) -> List[str]:
        blocks: List[str] = []
        parts = text.split("```")
        for i in range(1, len(parts), 2):
            code = parts[i].strip()
            if code and len(code) > 10:
                blocks.append(code)
        return blocks[-3:] if len(blocks) > 3 else blocks

    @staticmethod
    def _extract_key_points(text: str) -> List[str]:
        points: List[str] = []
        for line in text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("- ") or stripped.startswith("* ") or stripped.startswith("+ "):
                point = stripped[2:].strip()
                if len(point) > 3 and len(point) < 200:
                    points.append(point)
            if (stripped.startswith("1.") or stripped.startswith("2.") or
                    stripped.startswith("3.") or stripped.startswith("4.")):
                points.append(stripped)
        return points[:10]

    @staticmethod
    def _extract_examples(text: str) -> List[str]:
        examples: List[str] = []
        found_example = False
        for line in text.split("\n"):
            if "例子" in line or "示例" in line or "举例" in line:
                found_example = True
            if found_example and line.strip():
                examples.append(line.strip())
        return examples[:5]

    @staticmethod
    def _infer_error_type(analysis_text: str) -> str:
        types = {
            "概念性": "conceptual",
            "计算性": "computational",
            "粗心": "careless",
            "方法性": "methodological",
            "知识盲区": "knowledge_gap",
        }
        for cn, en in types.items():
            if cn in analysis_text:
                return en
        return "unknown"

    @staticmethod
    def _extract_related_concepts(text: str) -> List[str]:
        concepts: List[str] = []
        found = False
        for line in text.split("\n"):
            if "知识点" in line or "相关概念" in line or "关联" in line:
                found = True
                continue
            if found and (line.startswith("-") or line.startswith("*")):
                concept = line.strip()[2:].strip()
                if concept and len(concept) > 1:
                    concepts.append(concept)
            if found and line.startswith("##"):
                found = False
        return concepts[:5]

    @staticmethod
    def _extract_suggestions(text: str) -> List[str]:
        suggestions: List[str] = []
        found = False
        for line in text.split("\n"):
            if "改进" in line or "建议" in line:
                found = True
                continue
            if found and (line.startswith("-") or line.startswith("*") or
                          line.strip().startswith("1.")):
                sug = line.strip()
                if sug.startswith("1.") or sug.startswith("2."):
                    sug = sug[2:].strip()
                else:
                    sug = sug[2:] if sug.startswith("- ") or sug.startswith("* ") else sug
                if sug and len(sug) > 1:
                    suggestions.append(sug)
            if found and line.startswith("##"):
                found = False
        return suggestions[:6]

    @staticmethod
    def _infer_references(question: str, profile: Dict[str, Any]) -> List[str]:
        refs: List[str] = []
        courses = profile.get("target_courses", [])
        for course in courses:
            if course in question:
                refs.append(f"推荐参考: {course}相关课程教材")
                refs.append(f"推荐练习: {course}章节练习题")
        if not refs:
            refs.append("推荐参考: 相关课程教材")
        return refs