import json
import logging
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings
from app.services.video_generation_service import video_generation_service

logger = logging.getLogger(__name__)

RESOURCE_TEMPLATES: Dict[str, str] = {
    "course_doc": """你是一位资深课程讲师，请根据以下要求生成一份详细的课程讲解文档。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份结构完整的Markdown格式课程文档，包含以下内容：
1. 标题和简介（说明本节学习目标）
2. 核心概念讲解（用通俗易懂的语言解释关键概念）
3. 详细知识拆解（分小节讲解，每节包含定义、原理、示例）
4. 重要知识点总结（用表格或列表形式）
5. 拓展思考题（2-3个思考题）

要求：
- 根据学生的知识水平调整内容深度
- 使用中文撰写
- 包含实际案例和应用场景
- 内容结构清晰，易于阅读""",

    "mindmap": """你是一位思维导图设计专家，请根据以下要求生成一份思维导图结构。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份Markdown格式的思维导图结构，格式如下：
# {topic} 思维导图

## 核心概念
- 概念1
  - 子概念1.1
  - 子概念1.2
- 概念2
  - 子概念2.1
  - 子概念2.2

## 关键原理
- 原理1
  - 应用场景A
  - 应用场景B

## 重点难点
- 难点1
  - 理解要点
  - 常见误区
- 难点2

## 关联知识
- 前置知识
- 后续知识
- 跨学科联系

要求：
- 层次结构清晰，最多4层嵌套
- 用中文撰写
- 标注重点和难点""",

    "exercises": """你是一位资深命题专家，请根据以下要求生成一套练习题。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一套包含以下类型的练习，以JSON格式返回：
{{
    "title": "练习题标题",
    "topic": "{topic}",
    "difficulty": {difficulty},
    "questions": [
        {{
            "type": "single_choice",
            "question": "题目内容",
            "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
            "answer": "A",
            "explanation": "解析"
        }},
        {{
            "type": "fill_in_blank",
            "question": "填空题目，用___标记填空处",
            "answer": "正确答案",
            "explanation": "解析"
        }},
        {{
            "type": "short_answer",
            "question": "简答题题目",
            "answer": "参考答案",
            "scoring_points": ["得分点1", "得分点2"]
        }}
    ],
    "total_score": 100
}}

生成要求：
- 至少包含3道单选题、2道填空题、1道简答题
- 难度与指定等级匹配
- 题目要有区分度
- 解析要详细，说明考点和易错点""",

    "reading_material": """你是一位学科研究员，请根据以下要求生成一份拓展阅读材料。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份Markdown格式的拓展阅读材料，包含以下内容：
1. 前沿动态（该领域的最新发展）
2. 经典论文/著作推荐（2-3个，附简要介绍）
3. 行业应用案例（1-2个实际应用）
4. 深度思考（引导性问题）
5. 延伸阅读建议（推荐的进一步学习资源）

要求：
- 内容有深度，但语言通俗易懂
- 标注阅读难度和预计阅读时间
- 用中文撰写
- 提供实际的参考文献或资源链接思路""",

    "teaching_video_script": """你是一位教学视频编导，请根据以下要求生成一份教学视频脚本。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份详细的教学视频脚本，以JSON格式返回：
{{
    "title": "视频标题",
    "duration": "预计时长（分钟）",
    "target_audience": "目标学习者描述",
    "scenes": [
        {{
            "scene_number": 1,
            "scene_title": "场景标题",
            "duration": "本场景时长（秒）",
            "visual": "画面描述（包括动画、图表、文字等）",
            "narration": "旁白/解说词",
            "notes": "制作注意事项"
        }}
    ],
    "key_points": ["要点1", "要点2"],
    "summary": "总结语"
}}

要求：
- 视频时长控制在10-15分钟
- 语言生动有趣，适合视频讲解
- 画面描述要具体，便于后期制作
- 包含开场引入、核心讲解、小结回顾三个环节""",

    "code_practice": """你是一位编程教学导师，请根据以下要求生成代码实操练习。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份代码实操案例，以JSON格式返回：
{{
    "title": "实操标题",
    "description": "实操目标描述",
    "difficulty": {difficulty},
    "prerequisites": ["前置知识1", "前置知识2"],
    "tasks": [
        {{
            "task_number": 1,
            "title": "任务标题",
            "description": "任务描述",
            "hints": ["提示1", "提示2"],
            "solution_code": "参考代码",
            "explanation": "代码解释",
            "expected_output": "预期输出"
        }}
    ],
    "key_concepts": ["涉及的关键概念1", "关键概念2"],
    "common_mistakes": ["常见错误1", "常见错误2"]
}}

要求：
- 代码示例要完整可运行
- 由浅入深设计任务
- 解释要清晰，说明每行代码的作用
- 标注常见错误和解决方法""",

    "ppt_outline": """你是一位课程设计专家，请根据以下要求生成一份PPT大纲。

学生画像：
{student_profile}

课程主题：{topic}
难度等级：{difficulty}/5

请生成一份PPT演示文稿大纲，以JSON格式返回：
{{
    "title": "PPT标题",
    "total_slides": 幻灯片数量,
    "estimated_time": "预计讲解时长",
    "slides": [
        {{
            "slide_number": 1,
            "title": "幻灯片标题",
            "layout": "标题页/内容页/总结页/图表页",
            "key_points": ["要点1", "要点2"],
            "visual_suggestion": "视觉效果建议",
            "notes": "讲解备注"
        }}
    ],
    "learning_objectives": ["目标1", "目标2"],
    "summary_slide": "总结页内容"
}}

要求：
- 幻灯片总数为15-25页
- 结构完整，从引入到总结
- 每页关键点不超过5个
- 视觉效果建议要具体
- 包含互动环节设计""",
}

RESOURCE_TITLES: Dict[str, str] = {
    "course_doc": "课程讲解文档",
    "mindmap": "思维导图",
    "exercises": "练习题集",
    "reading_material": "拓展阅读材料",
    "teaching_video_script": "教学视频脚本",
    "code_practice": "代码实操案例",
    "ppt_outline": "PPT教学大纲",
}

FALLBACK_CONTENT: Dict[str, Dict[str, Any]] = {
    "course_doc": {
        "title": "课程讲解文档",
        "content": """# 课程讲解文档

## 简介
本课程将帮助你系统地掌握核心知识。建议按照章节顺序学习，并结合练习题巩固。

## 核心概念
课程核心概念将根据你的学习进度和知识水平进行适配。请先补充学生画像信息以获得更精准的内容推荐。

## 学习建议
- 每章节学习后及时完成配套练习
- 遇到问题可以使用辅导功能寻求帮助
- 定期使用评估功能检测学习效果""",
    },
    "mindmap": {
        "title": "思维导图",
        "content": """# 思维导图

## 核心概念
- 基础概念
  - 定义与范围
  - 理论基础
- 进阶概念
  - 深入理解
  - 应用场景

## 关键知识点
- 重点内容
  - 理解要点
  - 注意事项
- 难点突破
  - 常见误区
  - 攻克方法""",
    },
    "exercises": {
        "title": "练习题集",
        "content": {
            "questions": [
                {
                    "type": "single_choice",
                    "question": "请选择以下描述中正确的选项。",
                    "options": ["A. 选项一", "B. 选项二", "C. 选项三", "D. 选项四"],
                    "answer": "A",
                    "explanation": "这是默认练习，请提供具体课程主题以生成针对性练习。",
                },
                {
                    "type": "fill_in_blank",
                    "question": "在计算机科学中，___是数据处理的核心单元。",
                    "answer": "CPU",
                    "explanation": "CPU是计算机的核心处理单元。",
                },
            ],
        },
    },
    "reading_material": {
        "title": "拓展阅读材料",
        "content": """# 拓展阅读材料

## 推荐阅读
本课程相关的拓展阅读材料将根据你的学习进度推荐。

## 学习建议
- 关注领域前沿动态
- 阅读经典教材和论文
- 参与相关社区讨论""",
    },
}

DIFFICULTY_LEVELS = {
    1: "入门级 - 适合零基础学习者，内容以概念介绍和基础操作为主",
    2: "初级 - 适合有一定了解的学习者，内容涵盖基础知识和简单应用",
    3: "中级 - 适合有较好基础的学习者，内容涵盖核心原理和综合应用",
    4: "高级 - 适合基础扎实的学习者，内容涵盖深入原理和复杂场景",
    5: "专家级 - 适合深入研究的学习者，内容涵盖前沿理论和高阶应用",
}


class ContentGenerationAgent:
    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.5,
            )
        return self._llm

    def generate_resource(
        self,
        student_profile: Dict[str, Any],
        resource_type: str,
        topic: str,
        difficulty: int = 3,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        difficulty = max(settings.MIN_DIFFICULTY, min(settings.MAX_DIFFICULTY, difficulty))
        difficulty = self._adapt_difficulty_to_profile(difficulty, student_profile)

        if resource_type not in RESOURCE_TEMPLATES:
            return {
                "type": resource_type,
                "topic": topic,
                "title": f"{topic} - {RESOURCE_TITLES.get(resource_type, '资源')}",
                "content": f"不支持的资源类型: {resource_type}",
                "error": "unsupported_resource_type",
            }

        template = RESOURCE_TEMPLATES[resource_type]
        profile_str = self._format_profile_for_prompt(student_profile)
        
        kb_str = ""
        if context and context.get("knowledge_base"):
            kb_str = f"\n\n知识库参考内容（必须优先使用）：\n{context['knowledge_base']}"
        
        prompt = template.format(
            student_profile=profile_str,
            topic=topic,
            difficulty=difficulty,
        ) + kb_str

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位专业的教育内容生成专家。请严格按照指定格式生成内容。**必须优先使用知识库中的定义、解释和示例**，确保内容的准确性和一致性。"),
                HumanMessage(content=prompt),
            ])
            content_raw = response.content
            result = self._parse_resource_content(resource_type, content_raw)
            result["type"] = resource_type
            result["topic"] = topic
            result["difficulty"] = difficulty
            result["title"] = result.get("title", f"{topic} - {RESOURCE_TITLES.get(resource_type, '资源')}")

            # 教学视频脚本生成后，尝试调用视频生成服务
            if resource_type == "teaching_video_script" and settings.VIDEO_GENERATION_ENABLED:
                try:
                    video_result = video_generation_service.generate_video_from_script(result)
                    # 同步调用异步方法
                    import asyncio
                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        loop = None
                    if loop and loop.is_running():
                        # 在已有事件循环中，创建任务
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as pool:
                            video_result = pool.submit(
                                asyncio.run,
                                video_generation_service.generate_video_from_script(result)
                            ).result()
                    else:
                        video_result = asyncio.run(
                            video_generation_service.generate_video_from_script(result)
                        )
                    result["video_generation"] = video_result
                except Exception as ve:
                    logger.warning(f"视频生成服务调用失败，仅返回脚本: {ve}")
                    result["video_generation"] = {
                        "status": "fallback",
                        "video_url": "",
                        "fallback_reason": str(ve),
                        "message": "视频生成服务暂不可用，已返回视频脚本",
                    }

            # 生成后自动幻觉检测
            if settings.HALLUCINATION_CHECK_ENABLED and context and context.get("knowledge_base"):
                try:
                    from app.services.safety_service import get_safety_service
                    safety = get_safety_service()
                    content_str = result.get("content", "") if isinstance(result, dict) else str(result)
                    if content_str and len(content_str) > 50:
                        hallucination_result = safety.hallucination_check(content_str, context["knowledge_base"])
                        result["hallucination_check"] = {
                            "likely_hallucination": hallucination_result.get("likely_hallucination", False),
                            "confidence": hallucination_result.get("confidence", 0),
                            "confidence_level": hallucination_result.get("confidence_level", "low"),
                            "unsupported_claims_count": len(hallucination_result.get("unsupported_claims", [])),
                        }
                        if hallucination_result.get("likely_hallucination"):
                            logger.warning(f"资源 [{resource_type}] 可能存在幻觉，置信度: {hallucination_result.get('confidence')}")
                except Exception as e:
                    logger.warning(f"幻觉检测执行失败: {e}")

            return result
        except Exception as e:
            logger.warning(f"LLM生成资源失败 [{resource_type}]: {e}")
            return self._get_fallback_resource(resource_type, topic, difficulty)

    def batch_generate(
        self,
        profile: Dict[str, Any],
        topics_list: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for item in topics_list:
            resource_type = item.get("type", "course_doc")
            topic = item.get("topic", "未指定主题")
            difficulty = item.get("difficulty", 3)
            result = self.generate_resource(profile, resource_type, topic, difficulty)
            results.append(result)
        return results

    def generate_resource_stream(
        self,
        student_profile: Dict[str, Any],
        resource_type: str,
        topic: str,
        difficulty: int = 3,
    ):
        difficulty = max(settings.MIN_DIFFICULTY, min(settings.MAX_DIFFICULTY, difficulty))
        difficulty = self._adapt_difficulty_to_profile(difficulty, student_profile)

        if resource_type not in RESOURCE_TEMPLATES:
            yield {"type": "error", "message": f"不支持的资源类型: {resource_type}"}
            return

        template = RESOURCE_TEMPLATES[resource_type]
        profile_str = self._format_profile_for_prompt(student_profile)
        prompt = template.format(
            student_profile=profile_str,
            topic=topic,
            difficulty=difficulty,
        )

        try:
            yield {"type": "status", "message": "正在生成内容..."}
            for chunk in self.llm.stream([
                SystemMessage(content="你是一位专业的教育内容生成专家。请严格按照指定格式生成内容。"),
                HumanMessage(content=prompt),
            ]):
                if hasattr(chunk, "content") and chunk.content:
                    yield {"type": "chunk", "content": chunk.content}
            yield {"type": "done", "message": "内容生成完成"}
        except Exception as e:
            logger.warning(f"流式生成失败: {e}")
            yield {"type": "error", "message": f"生成失败: {str(e)}"}

    async def generate_video_resource(
        self,
        student_profile: Dict[str, Any],
        topic: str,
        difficulty: int = 3,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        专门处理视频资源生成流程：先生成脚本，再生成视频

        Args:
            student_profile: 学生画像
            topic: 主题
            difficulty: 难度等级
            context: 上下文信息

        Returns:
            包含脚本和视频生成结果的字典
        """
        # 第一步：生成教学视频脚本
        script_result = self.generate_resource(
            student_profile=student_profile,
            resource_type="teaching_video_script",
            topic=topic,
            difficulty=difficulty,
            context=context,
        )

        # 第二步：尝试调用视频生成服务
        try:
            video_result = await video_generation_service.generate_video_from_script(script_result)
            script_result["video_generation"] = video_result
        except Exception as ve:
            logger.warning(f"视频生成服务调用失败，仅返回脚本: {ve}")
            script_result["video_generation"] = {
                "status": "fallback",
                "video_url": "",
                "fallback_reason": str(ve),
                "message": "视频生成服务暂不可用，已返回视频脚本",
            }

        return script_result

    def _parse_resource_content(self, resource_type: str, content: str) -> Dict[str, Any]:
        if resource_type in ("exercises", "teaching_video_script", "code_practice", "ppt_outline"):
            try:
                cleaned = content.strip()
                if "```json" in cleaned:
                    cleaned = cleaned.split("```json")[1].split("```")[0].strip()
                elif "```" in cleaned:
                    sections = cleaned.split("```")
                    for s in sections:
                        s = s.strip()
                        if s.startswith("{") and s.endswith("}"):
                            cleaned = s
                            break
                return json.loads(cleaned)
            except (json.JSONDecodeError, IndexError):
                return {"content": content}
        return {"content": content}

    def _get_fallback_resource(
        self, resource_type: str, topic: str, difficulty: int
    ) -> Dict[str, Any]:
        fallback = FALLBACK_CONTENT.get(resource_type)
        if fallback:
            result = dict(fallback)
            result["type"] = resource_type
            result["topic"] = topic
            result["difficulty"] = difficulty
            result["title"] = f"{topic} - {RESOURCE_TITLES.get(resource_type, '资源')}"
            result["is_fallback"] = True
            return result
        return {
            "type": resource_type,
            "topic": topic,
            "difficulty": difficulty,
            "title": f"{topic} - {RESOURCE_TITLES.get(resource_type, '资源')}",
            "content": f"生成失败，请稍后重试。",
            "is_fallback": True,
        }

    def _adapt_difficulty_to_profile(
        self, difficulty: int, profile: Dict[str, Any]
    ) -> int:
        kb = profile.get("knowledge_base", {})
        kb_level = kb.get("level", "")
        pace = profile.get("learning_pace", "moderate")

        level_adjust: Dict[str, int] = {"入门": -1, "中等": 0, "进阶": 1, "精通": 1}
        pace_adjust: Dict[str, int] = {"slow": -1, "moderate": 0, "fast": 1}

        adjusted = difficulty
        adjusted += level_adjust.get(kb_level, 0) if kb_level else 0
        adjusted += pace_adjust.get(pace, 0)

        return max(settings.MIN_DIFFICULTY, min(settings.MAX_DIFFICULTY, adjusted))

    @staticmethod
    def _format_profile_for_prompt(profile: Dict[str, Any]) -> str:
        if not profile:
            return "学生画像尚未建立，请提供通用内容。"

        parts: List[str] = []
        if profile.get("major"):
            parts.append(f"专业: {profile['major']}")
        if profile.get("grade_level"):
            parts.append(f"学历: {profile['grade_level']}")
        kb = profile.get("knowledge_base", {})
        if kb.get("level"):
            parts.append(f"知识水平: {kb['level']}")
        if profile.get("cognitive_style"):
            style_map = {"visual": "视觉型", "auditory": "听觉型", "reading": "阅读型", "kinesthetic": "动手型"}
            parts.append(f"学习风格: {style_map.get(profile['cognitive_style'], profile['cognitive_style'])}")
        if profile.get("learning_pace"):
            pace_map = {"slow": "较慢", "moderate": "适中", "fast": "较快"}
            parts.append(f"学习节奏: {pace_map.get(profile['learning_pace'], '适中')}")
        if profile.get("error_prone_areas"):
            parts.append(f"易错领域: {', '.join(profile['error_prone_areas'])}")
        if profile.get("preferred_resource_types"):
            type_names = [RESOURCE_TITLES.get(t, t) for t in profile.get("preferred_resource_types", [])]
            parts.append(f"偏好资源类型: {', '.join(type_names)}")

        if not parts:
            return "学生画像信息有限，请提供通用内容。"

        return "\n".join(parts)