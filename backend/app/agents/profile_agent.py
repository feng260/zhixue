import json
import logging
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger(__name__)

PROFILE_DIMENSIONS = {
    "knowledge_base": "知识基础",
    "cognitive_style": "认知风格",
    "learning_pace": "学习节奏",
    "preferred_resource_types": "资源类型偏好",
    "learning_goals": "学习目标",
    "major": "专业",
    "grade_level": "学历水平",
    "target_courses": "目标课程",
    "learning_time_per_week": "每周学习时间",
    "error_prone_areas": "易错点偏好",
}

CORE_DIMENSIONS_ORDER = [
    "grade_level",
    "major",
    "target_courses",
    "learning_goals",
    "learning_time_per_week",
    "cognitive_style",
    "preferred_resource_types",
    "learning_pace",
    "knowledge_base",
    "error_prone_areas",
]

DEFAULT_PROFILE: Dict[str, Any] = {
    "knowledge_base": {"level": "中等", "known_concepts": [], "weak_concepts": []},
    "cognitive_style": "reading",
    "learning_pace": "moderate",
    "preferred_resource_types": ["doc", "exercise"],
    "learning_goals": [],
    "major": "",
    "grade_level": "",
    "target_courses": [],
    "learning_time_per_week": "3-5小时",
    "error_prone_areas": [],
    "completeness": 0.0,
    "asked_dimensions": [],
    "_explicitly_set": [],
}

PROFILE_ANALYSIS_SYSTEM_PROMPT = """你是一位专业的教育学分析专家，擅长根据学生的对话内容分析其学习特征。请从学生的对话历史中提取以下维度的信息。

请以JSON格式返回分析结果，格式如下：
{
    "knowledge_base": {
        "level": "入门/中等/进阶/精通",
        "known_concepts": ["已掌握的知识点1", "已掌握的知识点2"],
        "weak_concepts": ["薄弱知识点1", "薄弱知识点2"]
    },
    "cognitive_style": "visual/auditory/reading/kinesthetic",
    "learning_pace": "slow/moderate/fast",
    "preferred_resource_types": ["doc", "mindmap", "exercise", "reading", "video", "code", "ppt"],
    "learning_goals": ["学习目标1", "学习目标2"],
    "major": "专业名称",
    "grade_level": "小学/初中/高中/专科/本科/硕士/博士",
    "target_courses": ["课程1", "课程2"],
    "learning_time_per_week": "每周学习时间描述",
    "error_prone_areas": ["容易出错的题目类型或知识点1", "容易出错的题目类型或知识点2"],
    "completeness": 0.0-1.0之间的数值，表示画像完整度
}

注意：
1. 如果对话中没有相关信息，字段可以设为空字符串、空列表或合理的默认值。
2. cognitive_style 必须从 visual、auditory、reading、kinesthetic 中选择。
3. learning_pace 必须从 slow、moderate、fast 中选择。
4. preferred_resource_types 从 doc、mindmap、exercise、reading、video、code、ppt 中选择。
5. 请基于对话内容合理推断，不要编造不存在的信。
6. grade_level 从 小学、初中、高中、专科、本科、硕士、博士 中选择。
7. target_courses 不局限于特定学科，可以是任何学生提到的课程。
"""

COMBINED_UPDATE_AND_QUESTION_PROMPT = """你是一位教育顾问，需要同时完成两个任务：更新学生画像和生成下一个问题。

当前学生画像：
{current_profile}

学生刚回答了关于「{current_dimension_name}」的问题，回答内容：
{answer}

请完成以下两个任务：

任务1：根据学生的回答更新画像。如果新信息与现有信息冲突，以新信息为准。没有相关信息的字段保持原值。

任务2：从以下尚未询问的维度中，选择最重要的1个维度，生成1个友好自然的问题。
尚未询问的维度：{remaining_dimensions}
如果所有维度都已完善，questions 设为空数组。

请以JSON格式返回：
{{
    "updated_profile": {{
        "knowledge_base": {{"level": "...", "known_concepts": [], "weak_concepts": []}},
        "cognitive_style": "...",
        "learning_pace": "...",
        "preferred_resource_types": [...],
        "learning_goals": [...],
        "major": "...",
        "grade_level": "...",
        "target_courses": [...],
        "learning_time_per_week": "...",
        "error_prone_areas": [...]
    }},
    "response_text": "对学生的回答做出简短友好的回应（1-2句话即可）",
    "next_question": {{
        "dimension": "维度代码",
        "dimension_name": "维度中文名称",
        "question": "具体问题",
        "options": ["选项1", "选项2", "选项3", "选项4"]
    }}
}}

问题要求：
1. 语气友好自然，像朋友之间的交流
2. 每次只问1个问题
3. 优先询问最重要的维度
4. 如果适合选择题形式，提供3-5个选项；否则options设为空数组
5. response_text 要简短，不要重复学生已说的内容
"""

PROFILE_SUMMARY_SYSTEM_PROMPT = """你是一位教育顾问，请根据学生的画像数据，生成一段自然、友好的学生概况描述。

学生画像数据：
{profile_data}

请生成一段200-300字的概况描述，包含以下要点：
1. 学生基本情况（专业、年级）
2. 学习目标和课程
3. 知识基础水平
4. 学习偏好和风格
5. 需要注意的薄弱环节
6. 建议的学习方向

请以自然流畅的中文输出，不要使用JSON格式，直接输出纯文本描述。
"""

FALLBACK_QUESTIONS_MAP = {
    "grade_level": {
        "dimension": "grade_level",
        "dimension_name": "学习阶段",
        "question": "你目前处于哪个学习阶段呢？",
        "options": ["初中", "高中", "本科", "硕士", "博士", "在职学习"],
    },
    "major": {
        "dimension": "major",
        "dimension_name": "专业/方向",
        "question": "你的专业或学习方向是什么？",
        "options": [],
    },
    "target_courses": {
        "dimension": "target_courses",
        "dimension_name": "目标课程",
        "question": "你目前想学习或提升哪些课程？",
        "options": [],
    },
    "learning_goals": {
        "dimension": "learning_goals",
        "dimension_name": "学习目标",
        "question": "你学习这些课程的主要目标是什么？",
        "options": ["应对考试", "找工作面试", "提升专业技能", "兴趣学习", "考研/考公"],
    },
    "learning_time_per_week": {
        "dimension": "learning_time_per_week",
        "dimension_name": "每周学习时间",
        "question": "你每周大概能投入多少时间学习？",
        "options": ["1-2小时", "3-5小时", "6-8小时", "10小时以上"],
    },
    "cognitive_style": {
        "dimension": "cognitive_style",
        "dimension_name": "学习风格",
        "question": "你更喜欢哪种学习方式？",
        "options": ["看视频/图表", "听讲解/讨论", "阅读文档/笔记", "动手实践/做题"],
    },
    "preferred_resource_types": {
        "dimension": "preferred_resource_types",
        "dimension_name": "资源类型偏好",
        "question": "你更偏好哪类学习资源？",
        "options": ["文档笔记", "练习题", "思维导图", "视频讲解", "代码示例"],
    },
    "learning_pace": {
        "dimension": "learning_pace",
        "dimension_name": "学习节奏",
        "question": "你平时的学习节奏是怎样的？",
        "options": ["慢慢消化理解", "适中稳步推进", "快速高效学习"],
    },
    "knowledge_base": {
        "dimension": "knowledge_base",
        "dimension_name": "知识基础",
        "question": "你对自己目前的知识基础怎么评价？",
        "options": ["刚入门，很多不懂", "有一些基础", "中等水平", "比较扎实", "已经很精通"],
    },
    "error_prone_areas": {
        "dimension": "error_prone_areas",
        "dimension_name": "易错点偏好",
        "question": "你在学习过程中，哪些类型的题目或知识点最容易出错？",
        "options": ["概念辨析题", "计算推导题", "综合应用题", "代码实现题", "记忆类题目"],
    },
}

GRADE_KEYWORDS = {
    "小学": "小学", "初中": "初中", "高中": "高中",
    "专科": "专科", "大专": "专科", "本科": "本科",
    "硕士": "硕士", "研究生": "硕士", "博士": "博士",
    "考研": "硕士", "考公": "本科",
}

COGNITIVE_STYLE_MAP = {
    "看视频": "visual", "视频": "visual", "图表": "visual", "视觉": "visual", "图": "visual",
    "听": "auditory", "讲解": "auditory", "讨论": "auditory", "听觉": "auditory",
    "阅读": "reading", "文档": "reading", "笔记": "reading", "看书": "reading",
    "动手": "kinesthetic", "实践": "kinesthetic", "做题": "kinesthetic", "练习": "kinesthetic", "操作": "kinesthetic",
}

PACE_MAP = {
    "慢": "slow", "慢慢": "slow", "消化": "slow", "仔细": "slow",
    "快": "fast", "快速": "fast", "高效": "fast", "冲刺": "fast",
    "适中": "moderate", "中等": "moderate", "稳步": "moderate", "一般": "moderate",
}

RESOURCE_TYPE_MAP = {
    "文档": "doc", "笔记": "doc", "阅读": "reading", "材料": "reading",
    "练习": "exercise", "题": "exercise", "做题": "exercise",
    "思维导图": "mindmap", "导图": "mindmap",
    "视频": "video", "讲解": "video",
    "代码": "code", "编程": "code",
    "课件": "ppt", "演示": "ppt",
}


class ProfileAgent:
    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.3,
            )
        return self._llm

    def analyze_conversation(self, messages: List[BaseMessage]) -> Dict[str, Any]:
        all_content = ""
        for msg in messages:
            if isinstance(msg, HumanMessage):
                all_content += f"学生: {msg.content}\n"
            elif hasattr(msg, "content"):
                role = getattr(msg, "type", "assistant")
                if role == "ai" or role == "assistant":
                    all_content += f"AI: {msg.content}\n"

        if not all_content.strip():
            return dict(DEFAULT_PROFILE)

        try:
            response = self.llm.invoke([
                SystemMessage(content=PROFILE_ANALYSIS_SYSTEM_PROMPT),
                HumanMessage(content=f"请分析以下对话内容，提取学生学习特征：\n\n{all_content}"),
            ])
            return self._parse_profile_response(response.content)
        except Exception as e:
            logger.warning(f"LLM分析对话失败，使用默认画像: {e}")
            return dict(DEFAULT_PROFILE)

    def generate_profile_questions(self, existing_profile: Dict[str, Any]) -> Dict[str, Any]:
        asked = set(existing_profile.get("asked_dimensions", []))
        missing = self._find_missing_dimensions(existing_profile)
        unanswered = [d for d in missing if d not in asked]

        if not unanswered:
            if not missing:
                return {
                    "questions": [],
                    "introduction": "你的学习画像已经比较完整了！让我们开始学习吧。",
                }
            unanswered = missing

        next_dim = unanswered[0] if unanswered else None
        if next_dim and next_dim in FALLBACK_QUESTIONS_MAP:
            question = dict(FALLBACK_QUESTIONS_MAP[next_dim])
            return {
                "questions": [question],
                "introduction": "让我来了解一下你的学习情况吧！",
            }

        return {
            "questions": [FALLBACK_QUESTIONS_MAP["grade_level"]],
            "introduction": "让我来了解一下你的学习情况吧！",
        }

    def update_profile_with_question(
        self,
        profile: Dict[str, Any],
        answer: str,
        current_dimension: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not profile:
            profile = dict(DEFAULT_PROFILE)

        asked = list(profile.get("asked_dimensions", []))
        if current_dimension and current_dimension not in asked:
            asked.append(current_dimension)

        updated = self._heuristic_update(profile, answer, current_dimension)

        remaining = self._find_missing_dimensions(updated)
        unanswered = [d for d in remaining if d not in asked]

        if not unanswered:
            updated["asked_dimensions"] = asked
            updated["completeness"] = self._calculate_completeness(updated)
            return {
                "updated_profile": updated,
                "response_text": "太好了！你的学习画像已经构建得很完整了。现在你可以开始使用智能辅导、学习资源生成等功能，我会根据你的画像为你提供个性化的学习体验！",
                "next_question": None,
            }

        try:
            current_dim_name = PROFILE_DIMENSIONS.get(current_dimension, current_dimension)
            remaining_str = "、".join(PROFILE_DIMENSIONS.get(d, d) for d in unanswered)
            profile_for_prompt = {k: v for k, v in updated.items() if k not in ("asked_dimensions", "_explicitly_set")}
            prompt = COMBINED_UPDATE_AND_QUESTION_PROMPT.format(
                current_profile=json.dumps(profile_for_prompt, ensure_ascii=False, indent=2),
                current_dimension_name=current_dim_name or "综合信息",
                answer=answer[:500],
                remaining_dimensions=remaining_str,
            )
            response = self.llm.invoke([
                SystemMessage(content=prompt),
                HumanMessage(content="请更新画像并生成下一个问题。"),
            ])
            result = self._parse_json_response(response.content, None)

            if result and "updated_profile" in result:
                llm_profile = result["updated_profile"]
                for key in DEFAULT_PROFILE:
                    if key not in llm_profile and key not in ("asked_dimensions", "_explicitly_set"):
                        llm_profile[key] = updated.get(key, DEFAULT_PROFILE[key])
                # 将 current_dimension 标记为显式设置
                if current_dimension and current_dimension in PROFILE_DIMENSIONS:
                    explicitly_set = list(llm_profile.get("_explicitly_set", updated.get("_explicitly_set", [])))
                    if current_dimension not in explicitly_set:
                        explicitly_set.append(current_dimension)
                    llm_profile["_explicitly_set"] = explicitly_set
                llm_profile["asked_dimensions"] = asked
                llm_profile["completeness"] = self._calculate_completeness(llm_profile)
                self._validate_profile_fields(llm_profile)

                next_q = result.get("next_question")
                if next_q and next_q.get("dimension") in unanswered:
                    next_q_dim = next_q["dimension"]
                    if next_q_dim not in asked:
                        asked.append(next_q_dim)
                        llm_profile["asked_dimensions"] = asked
                elif unanswered:
                    next_q = dict(FALLBACK_QUESTIONS_MAP.get(unanswered[0], FALLBACK_QUESTIONS_MAP["grade_level"]))
                    if unanswered[0] not in asked:
                        asked.append(unanswered[0])
                        llm_profile["asked_dimensions"] = asked

                return {
                    "updated_profile": llm_profile,
                    "response_text": result.get("response_text", "收到！"),
                    "next_question": next_q,
                }
        except Exception as e:
            logger.warning(f"LLM合并更新失败，使用启发式: {e}")

        next_q = dict(FALLBACK_QUESTIONS_MAP.get(unanswered[0], FALLBACK_QUESTIONS_MAP["grade_level"]))
        if unanswered[0] not in asked:
            asked.append(unanswered[0])

        updated["asked_dimensions"] = asked
        updated["completeness"] = self._calculate_completeness(updated)
        return {
            "updated_profile": updated,
            "response_text": "收到！让我继续了解你——",
            "next_question": next_q,
        }

    def update_profile(self, profile: Dict[str, Any], new_info: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not profile:
            profile = dict(DEFAULT_PROFILE)

        kb_str = ""
        if context and context.get("knowledge_base"):
            kb_str = f"\n\n知识库参考：\n{context['knowledge_base']}"

        try:
            update_prompt = f"""根据学生提供的新信息更新学习画像。

当前画像：
{json.dumps({k: v for k, v in profile.items() if k != "_explicitly_set"}, ensure_ascii=False, indent=2)}

学生新信息：
{new_info}
{kb_str}

请分析新信息，更新画像中相关字段，以JSON格式返回完整的更新后画像。
如果新信息与现有信息冲突，以新信息为准。
对于没有相关信息的字段，保持原值不变。
**重要**：如果知识库中有相关的课程或知识点信息，可以据此更新学生的课程列表和知识水平。"""

            response = self.llm.invoke([
                SystemMessage(content="你是一位教育数据分析师，负责维护学生画像。请严格以JSON格式返回完整画像。优先使用知识库中的信息来丰富画像内容。"),
                HumanMessage(content=update_prompt),
            ])
            updated = self._parse_profile_response(response.content)
            if updated and updated != DEFAULT_PROFILE:
                updated["completeness"] = self._calculate_completeness(updated)
                return updated
        except Exception as e:
            logger.warning(f"LLM更新画像失败，使用启发式更新: {e}")

        return self._heuristic_update(profile, new_info, "")

    def get_profile_summary(self, profile: Dict[str, Any]) -> str:
        if not profile:
            return "尚未建立学生画像，请先提供一些基本信息。"

        try:
            profile_data_str = json.dumps({k: v for k, v in profile.items() if k != "_explicitly_set"}, ensure_ascii=False, indent=2)
            prompt = PROFILE_SUMMARY_SYSTEM_PROMPT.format(profile_data=profile_data_str)
            response = self.llm.invoke([
                SystemMessage(content=prompt),
                HumanMessage(content="请生成学生概况描述。"),
            ])
            return response.content.strip()
        except Exception as e:
            logger.warning(f"LLM生成画像摘要失败: {e}")
            return self._build_fallback_summary(profile)

    def generate_profile_visualization_data(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "radar": {
                "labels": ["知识基础", "认知风格", "学习投入", "目标清晰度", "资源偏好", "易错点认知"],
                "values": [
                    self._dimension_score(profile, "knowledge_base"),
                    self._dimension_score(profile, "cognitive_style"),
                    self._time_to_score(profile.get("learning_time_per_week", "")),
                    self._goals_to_score(profile.get("learning_goals", [])),
                    len(profile.get("preferred_resource_types", [])) / 7 * 100,
                    min(len(profile.get("error_prone_areas", [])) / 3 * 100, 100),
                ],
            },
            "completeness": profile.get("completeness", 0),
            "dimensions_detail": {
                "knowledge_base": profile.get("knowledge_base", {}),
                "cognitive_style": profile.get("cognitive_style", ""),
                "error_prone_areas": profile.get("error_prone_areas", []),
                "learning_pace": profile.get("learning_pace", ""),
                "preferred_resource_types": profile.get("preferred_resource_types", []),
                "learning_goals": profile.get("learning_goals", []),
                "major": profile.get("major", ""),
                "grade_level": profile.get("grade_level", ""),
                "target_courses": profile.get("target_courses", []),
                "learning_time_per_week": profile.get("learning_time_per_week", ""),
            },
        }

    def _heuristic_update(self, profile: Dict[str, Any], answer: str, dimension: str) -> Dict[str, Any]:
        updated = dict(profile)
        answer_lower = answer.lower().strip()
        explicitly_set = list(updated.get("_explicitly_set", []))

        if dimension == "grade_level" or not dimension:
            for kw, grade in GRADE_KEYWORDS.items():
                if kw in answer:
                    updated["grade_level"] = grade
                    if "grade_level" not in explicitly_set:
                        explicitly_set.append("grade_level")
                    break

        if dimension == "major" or not dimension:
            if "专业" in answer:
                parts = answer.split("专业")
                major = parts[0].strip()[-30:]
                if len(major) >= 2:
                    updated["major"] = major
                    if "major" not in explicitly_set:
                        explicitly_set.append("major")
            elif dimension == "major" and len(answer.strip()) >= 2:
                updated["major"] = answer.strip()[:30]
                if "major" not in explicitly_set:
                    explicitly_set.append("major")

        if dimension == "target_courses" or not dimension:
            courses = [c.strip() for c in answer.replace("、", ",").replace("，", ",").split(",") if c.strip()]
            if courses:
                existing = updated.get("target_courses", [])
                for c in courses:
                    if c and c not in existing:
                        existing.append(c)
                updated["target_courses"] = existing
                if "target_courses" not in explicitly_set:
                    explicitly_set.append("target_courses")

        if dimension == "learning_goals" or not dimension:
            goals = [g.strip() for g in answer.replace("、", ",").replace("，", ",").split(",") if g.strip()]
            if goals:
                existing = updated.get("learning_goals", [])
                for g in goals:
                    if g and g not in existing:
                        existing.append(g)
                updated["learning_goals"] = existing
                if "learning_goals" not in explicitly_set:
                    explicitly_set.append("learning_goals")

        if dimension == "learning_time_per_week" or not dimension:
            import re
            nums = re.findall(r'\d+', answer)
            if nums:
                n = int(nums[0])
                if n <= 2:
                    updated["learning_time_per_week"] = "1-2小时"
                elif n <= 5:
                    updated["learning_time_per_week"] = "3-5小时"
                elif n <= 8:
                    updated["learning_time_per_week"] = "6-8小时"
                else:
                    updated["learning_time_per_week"] = "10小时以上"
                if "learning_time_per_week" not in explicitly_set:
                    explicitly_set.append("learning_time_per_week")
            elif any(kw in answer for kw in ["少", "没多少", "不太"]):
                updated["learning_time_per_week"] = "1-2小时"
                if "learning_time_per_week" not in explicitly_set:
                    explicitly_set.append("learning_time_per_week")
            elif any(kw in answer for kw in ["多", "很多", "大量"]):
                updated["learning_time_per_week"] = "10小时以上"
                if "learning_time_per_week" not in explicitly_set:
                    explicitly_set.append("learning_time_per_week")

        if dimension == "cognitive_style" or not dimension:
            for kw, style in COGNITIVE_STYLE_MAP.items():
                if kw in answer:
                    updated["cognitive_style"] = style
                    if "cognitive_style" not in explicitly_set:
                        explicitly_set.append("cognitive_style")
                    break

        if dimension == "learning_pace" or not dimension:
            for kw, pace in PACE_MAP.items():
                if kw in answer:
                    updated["learning_pace"] = pace
                    if "learning_pace" not in explicitly_set:
                        explicitly_set.append("learning_pace")
                    break

        if dimension == "preferred_resource_types" or not dimension:
            types = []
            for kw, rtype in RESOURCE_TYPE_MAP.items():
                if kw in answer and rtype not in types:
                    types.append(rtype)
            if types:
                updated["preferred_resource_types"] = types
                if "preferred_resource_types" not in explicitly_set:
                    explicitly_set.append("preferred_resource_types")

        if dimension == "knowledge_base" or not dimension:
            level_map = {"入门": "入门", "基础": "入门", "初学": "入门", "不懂": "入门",
                         "中等": "中等", "一般": "中等", "还行": "中等", "有一些": "中等",
                         "进阶": "进阶", "扎实": "进阶", "较好": "进阶", "不错": "进阶",
                         "精通": "精通", "很好": "精通", "很强": "精通"}
            kb = updated.get("knowledge_base", {})
            if isinstance(kb, dict):
                for kw, level in level_map.items():
                    if kw in answer:
                        kb["level"] = level
                        if "knowledge_base" not in explicitly_set:
                            explicitly_set.append("knowledge_base")
                        break
                updated["knowledge_base"] = kb

        # 易错点提取逻辑
        if dimension == "error_prone_areas" or not dimension:
            error_keywords = ["容易错", "老错", "总是错", "搞混", "分不清", "容易混淆", "经常错", "常出错"]
            if any(kw in answer for kw in error_keywords):
                areas = [a.strip() for a in answer.replace("、", ",").replace("，", ",").split(",") if a.strip()]
                existing = updated.get("error_prone_areas", [])
                for a in areas:
                    if a and a not in existing:
                        existing.append(a)
                updated["error_prone_areas"] = existing
                if "error_prone_areas" not in explicitly_set:
                    explicitly_set.append("error_prone_areas")

        updated["_explicitly_set"] = explicitly_set
        updated["completeness"] = self._calculate_completeness(updated)
        return updated

    @staticmethod
    def _parse_profile_response(content: str) -> Dict[str, Any]:
        if not content:
            return dict(DEFAULT_PROFILE)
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
            data = json.loads(content)
            for key, default_value in DEFAULT_PROFILE.items():
                if key not in data:
                    data[key] = default_value
            if "completeness" not in data:
                data["completeness"] = ProfileAgent._calculate_completeness(data)
            ProfileAgent._validate_profile_fields(data)
            return data
        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"解析画像JSON失败: {e}, 原始内容: {content[:200]}")
            return dict(DEFAULT_PROFILE)

    @staticmethod
    def _validate_profile_fields(data: Dict[str, Any]) -> None:
        if data.get("cognitive_style") not in settings.ALLOWED_COGNITIVE_STYLES:
            data["cognitive_style"] = "reading"
        if data.get("learning_pace") not in settings.ALLOWED_LEARNING_PACE:
            data["learning_pace"] = "moderate"

    @staticmethod
    def _find_missing_dimensions(profile: Dict[str, Any]) -> List[str]:
        missing = []
        if not profile.get("grade_level"):
            missing.append("grade_level")
        if not profile.get("major"):
            missing.append("major")
        if not profile.get("target_courses"):
            missing.append("target_courses")
        if not profile.get("learning_goals"):
            missing.append("learning_goals")
        if not profile.get("learning_time_per_week"):
            missing.append("learning_time_per_week")
        if not profile.get("cognitive_style"):
            missing.append("cognitive_style")
        if not profile.get("preferred_resource_types"):
            missing.append("preferred_resource_types")
        if not profile.get("learning_pace"):
            missing.append("learning_pace")
        kb = profile.get("knowledge_base", {})
        if not kb or (isinstance(kb, dict) and not kb.get("known_concepts") and not kb.get("weak_concepts") and not kb.get("level")):
            missing.append("knowledge_base")
        if not profile.get("error_prone_areas"):
            missing.append("error_prone_areas")
        ordered = [d for d in CORE_DIMENSIONS_ORDER if d in missing]
        return ordered if ordered else missing

    @staticmethod
    def _calculate_completeness(profile: Dict[str, Any]) -> float:
        explicitly_set = set(profile.get("_explicitly_set", []))
        total = len([k for k in PROFILE_DIMENSIONS if k != "error_prone_areas"])  # 易错点可选
        if not explicitly_set:
            # 兼容旧画像：使用原始逻辑但去掉对默认值的歧视
            checks = {
                "knowledge_base": lambda v: isinstance(v, dict) and (v.get("known_concepts") or v.get("weak_concepts") or v.get("level") not in (None, "")),
                "cognitive_style": lambda v: bool(v and str(v).strip()),
                "learning_pace": lambda v: bool(v and str(v).strip()),
                "preferred_resource_types": lambda v: bool(v and len(v) > 0),
                "learning_goals": lambda v: bool(v and len(v) > 0),
                "major": lambda v: bool(v and str(v).strip()),
                "grade_level": lambda v: bool(v and str(v).strip()),
                "target_courses": lambda v: bool(v and len(v) > 0),
                "learning_time_per_week": lambda v: bool(v and str(v).strip()),
                "error_prone_areas": lambda v: bool(v and len(v) > 0),
            }
            filled = sum(1 for key, check in checks.items() if check(profile.get(key)))
            return round(filled / len(checks), 2)
        filled = sum(1 for key in PROFILE_DIMENSIONS if key in explicitly_set)
        return round(filled / total, 2)

    @staticmethod
    def _parse_json_response(content: str, default: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not content:
            return default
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
        except (json.JSONDecodeError, IndexError):
            return default

    def _build_fallback_summary(self, profile: Dict[str, Any]) -> str:
        parts: List[str] = []
        if profile.get("major") and profile.get("grade_level"):
            parts.append(f"一名{profile['grade_level']}{profile['major']}专业的学生")
        elif profile.get("major"):
            parts.append(f"一名{profile['major']}专业的学生")
        else:
            parts.append("一名热爱学习的学生")

        if profile.get("target_courses"):
            courses = "、".join(profile["target_courses"])
            parts.append(f"正在学习{courses}等课程")

        if profile.get("learning_goals"):
            goals = "、".join(profile["learning_goals"])
            parts.append(f"学习目标为{goals}")

        cognitive_map = {"visual": "视觉型", "auditory": "听觉型", "reading": "阅读型", "kinesthetic": "动手实践型"}
        style = cognitive_map.get(profile.get("cognitive_style", ""), "")
        if style:
            parts.append(f"属于{style}学习者")

        pace_map = {"slow": "较慢", "moderate": "适中", "fast": "较快"}
        pace = pace_map.get(profile.get("learning_pace", ""), "")
        if pace:
            parts.append(f"学习节奏{pace}")

        if profile.get("error_prone_areas"):
            areas = "、".join(profile["error_prone_areas"])
            parts.append(f"容易在{areas}方面出错")

        if not parts:
            return "学生画像尚未建立，请先提供基本信息。"

        return "，".join(parts) + "。"

    @staticmethod
    def _dimension_score(profile: Dict[str, Any], dimension: str) -> float:
        if dimension == "knowledge_base":
            kb = profile.get("knowledge_base", {})
            level_map = {"入门": 25, "中等": 50, "进阶": 75, "精通": 100}
            return float(level_map.get(kb.get("level", ""), 50))
        if dimension == "cognitive_style":
            style = profile.get("cognitive_style", "")
            return 75.0 if style in settings.ALLOWED_COGNITIVE_STYLES else 30.0
        return 50.0

    @staticmethod
    def _time_to_score(time_str: str) -> float:
        if not time_str:
            return 30.0
        time_lower = time_str.lower()
        if "10" in time_lower or "多" in time_lower:
            return 90.0
        if "5" in time_lower or "6" in time_lower or "7" in time_lower or "8" in time_lower:
            return 70.0
        if "3" in time_lower or "4" in time_lower:
            return 50.0
        if "1" in time_lower or "2" in time_lower or "少" in time_lower:
            return 30.0
        return 50.0

    @staticmethod
    def _goals_to_score(goals: List[str]) -> float:
        if not goals:
            return 20.0
        return min(float(len(goals) * 25), 100.0)
