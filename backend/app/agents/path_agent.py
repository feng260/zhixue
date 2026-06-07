import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger(__name__)

COURSE_CHAPTERS: Dict[str, List[Dict[str, Any]]] = {
    "数据库": [
        {"id": "db_01", "title": "数据库系统概论", "difficulty": 2, "estimated_hours": 2},
        {"id": "db_02", "title": "关系数据库与关系代数", "difficulty": 3, "estimated_hours": 3},
        {"id": "db_03", "title": "SQL查询语言", "difficulty": 3, "estimated_hours": 4},
        {"id": "db_04", "title": "数据库设计与ER模型", "difficulty": 3, "estimated_hours": 3},
        {"id": "db_05", "title": "关系数据库规范化理论", "difficulty": 4, "estimated_hours": 4},
        {"id": "db_06", "title": "数据库事务与并发控制", "difficulty": 4, "estimated_hours": 3},
        {"id": "db_07", "title": "数据库索引与查询优化", "difficulty": 4, "estimated_hours": 3},
        {"id": "db_08", "title": "NoSQL与新型数据库", "difficulty": 3, "estimated_hours": 2},
    ],
    "计算机组成原理": [
        {"id": "co_01", "title": "计算机系统概述", "difficulty": 2, "estimated_hours": 2},
        {"id": "co_02", "title": "数据的表示与运算", "difficulty": 3, "estimated_hours": 4},
        {"id": "co_03", "title": "存储系统与层次结构", "difficulty": 4, "estimated_hours": 4},
        {"id": "co_04", "title": "指令系统", "difficulty": 3, "estimated_hours": 3},
        {"id": "co_05", "title": "中央处理器(CPU)", "difficulty": 4, "estimated_hours": 4},
        {"id": "co_06", "title": "总线与I/O系统", "difficulty": 3, "estimated_hours": 2},
    ],
    "操作系统": [
        {"id": "os_01", "title": "操作系统概述", "difficulty": 2, "estimated_hours": 2},
        {"id": "os_02", "title": "进程管理", "difficulty": 3, "estimated_hours": 4},
        {"id": "os_03", "title": "内存管理", "difficulty": 4, "estimated_hours": 4},
        {"id": "os_04", "title": "文件系统", "difficulty": 3, "estimated_hours": 3},
        {"id": "os_05", "title": "设备管理", "difficulty": 3, "estimated_hours": 2},
        {"id": "os_06", "title": "死锁与并发", "difficulty": 4, "estimated_hours": 3},
    ],
    "计算机网络基础": [
        {"id": "cn_01", "title": "计算机网络概述", "difficulty": 2, "estimated_hours": 2},
        {"id": "cn_02", "title": "物理层", "difficulty": 2, "estimated_hours": 2},
        {"id": "cn_03", "title": "数据链路层", "difficulty": 3, "estimated_hours": 3},
        {"id": "cn_04", "title": "网络层", "difficulty": 4, "estimated_hours": 4},
        {"id": "cn_05", "title": "传输层", "difficulty": 4, "estimated_hours": 3},
        {"id": "cn_06", "title": "应用层", "difficulty": 3, "estimated_hours": 3},
    ],
}

REVIEW_INTERVALS = [1, 3, 7, 14, 30]

PATH_GENERATION_SYSTEM_PROMPT = """你是一位学习路径规划专家，负责为中国大学生设计个性化的学习路径。

请根据学生的画像信息，为指定课程规划学习路径。需要基于课程章节内容进行编排。

学生画像：
{student_profile}

课程名称：{course_name}

课程章节信息：
{chapters_info}

请以JSON格式返回学习路径：
{{
    "course_name": "课程名称",
    "total_estimated_hours": 总预计学习时长（小时）,
    "weekly_plan": {{
        "sessions_per_week": 每周建议学习次数,
        "hours_per_session": 每次学习建议时长
    }},
    "nodes": [
        {{
            "node_id": "节点ID",
            "chapter_id": "对应章节ID",
            "title": "学习节点标题",
            "difficulty": 难度等级(1-5),
            "estimated_hours": 预计学习时长,
            "prerequisites": ["前置节点ID"],
            "resources": {{
                "primary": ["主要学习资源建议"],
                "supplementary": ["辅助学习资源建议"]
            }},
            "learning_objectives": ["学习目标1", "学习目标2"],
            "assessment_checkpoint": true/false,
            "order": 节点顺序编号
        }}
    ],
    "recommendations": {{
        "study_strategy": "学习策略建议",
        "key_focus_areas": ["重点关注的领域"],
        "risk_areas": ["需要注意的难点领域"]
    }}
}}

要求：
1. 根据学生的知识基础调整章节难度和顺序
2. 如果学生在某些章节已有基础，可以标注为快速通过
3. 为学生薄弱的知识点增加额外的学习节点
4. 学习路径要符合认知规律，由浅入深
5. 合理分配学习时间，考虑学生的学习节奏
"""

PATH_ADJUST_SYSTEM_PROMPT = """你是一位学习路径调整专家。根据学生的评估结果，动态调整学习路径。

当前学习路径：
{current_path}

评估结果：
{evaluation_results}

学生画像：
{student_profile}

请以JSON格式返回调整后的学习路径（保持与原来相同的JSON结构）。
调整原则：
1. 对掌握不好的知识点，增加复习节点
2. 对掌握好的知识点，减少或跳过
3. 根据评估结果重新排序后续节点
4. 调整学习时间估计
"""

NEXT_RESOURCE_SYSTEM_PROMPT = """你是一位学习资源推荐专家。根据学生的学习路径和完成情况，推荐下一步应该学习的资源。

学生画像：
{student_profile}

学习路径：
{learning_path}

已完成的节点：
{completed_nodes}

请以JSON格式返回推荐：
{{
    "next_node": {{
        "node_id": "推荐的下一节点ID",
        "reason": "推荐理由"
    }},
    "alternative_nodes": [
        {{
            "node_id": "备选节点ID",
            "reason": "备选理由"
        }}
    ],
    "suggested_resource_types": ["推荐的资源类型1", "推荐的资源类型2"],
    "study_tips": "学习建议",
    "estimated_completion": "预计完成时间"
}}
"""

RESOURCE_PUSH_SYSTEM_PROMPT = """你是一位学习资源推送专家。根据学生的学习路径，生成优先级排序的资源推送列表。

学生画像：
{student_profile}

学习路径：
{learning_path}

请以JSON格式返回资源推送列表：
{{
    "push_list": [
        {{
            "priority": 1,
            "resource_type": "资源类型(course_doc/mindmap/exercises/reading_material/teaching_video_script/code_practice/ppt_outline)",
            "topic": "资源主题",
            "reason": "推送理由",
            "urgency": "high/medium/low",
            "difficulty": 难度等级(1-5)
        }}
    ],
    "push_strategy": "推送策略说明"
}}

要求：
1. 按照学习路径的顺序和紧急程度排序
2. 优先推送基础性、前置性的学习资源
3. 考虑学生的资源类型偏好
4. 每种资源类型至少推荐一个
"""

FALLBACK_PATH: Dict[str, Any] = {
    "nodes": [
        {
            "node_id": "node_01",
            "title": "课程概述与基础知识",
            "difficulty": 2,
            "estimated_hours": 2,
            "prerequisites": [],
            "resource_suggestions": ["课程文档", "思维导图"],
            "learning_objectives": ["了解课程框架", "掌握基础概念"],
            "assessment_checkpoint": True,
            "order": 1,
        },
        {
            "node_id": "node_02",
            "title": "核心概念与原理",
            "difficulty": 3,
            "estimated_hours": 4,
            "prerequisites": ["node_01"],
            "resource_suggestions": ["课程文档", "练习题", "拓展阅读"],
            "learning_objectives": ["掌握核心原理", "能够应用基本方法"],
            "assessment_checkpoint": True,
            "order": 2,
        },
        {
            "node_id": "node_03",
            "title": "进阶内容与综合应用",
            "difficulty": 4,
            "estimated_hours": 4,
            "prerequisites": ["node_02"],
            "resource_suggestions": ["代码实操", "练习题", "教学视频"],
            "learning_objectives": ["理解进阶原理", "解决复杂问题"],
            "assessment_checkpoint": True,
            "order": 3,
        },
        {
            "node_id": "node_04",
            "title": "复习与总结",
            "difficulty": 3,
            "estimated_hours": 2,
            "prerequisites": ["node_03"],
            "resource_suggestions": ["思维导图", "综合练习题"],
            "learning_objectives": ["全面回顾", "查漏补缺"],
            "assessment_checkpoint": False,
            "order": 4,
        },
    ],
    "course_name": "默认课程",
    "total_estimated_hours": 12,
    "weekly_plan": {"sessions_per_week": 3, "hours_per_session": 1},
    "recommendations": {
        "study_strategy": "按照课程章节顺序学习，每个节点完成后进行自我评估。",
        "key_focus_areas": ["基础概念理解", "核心原理掌握"],
        "risk_areas": ["综合应用", "复杂问题解决"],
    },
}


class PathPlanningAgent:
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

    async def _discover_chapters_from_kb(self, course_name: str) -> List[Dict[str, Any]]:
        try:
            from app.services.vector_service import get_vector_service
            vs = get_vector_service()
            if not vs._ensure_init() or not vs._collection:
                return []

            results = await asyncio.to_thread(
                vs._collection.get,
                where={"course_name": course_name},
                include=["metadatas"],
            )

            if not results or not results.get("metadatas"):
                return []

            chapter_sections: Dict[str, Set[str]] = defaultdict(set)
            for meta in results["metadatas"]:
                chapter = meta.get("chapter", "")
                section = meta.get("section", "")
                if chapter:
                    if section:
                        chapter_sections[chapter].add(section)
                    else:
                        chapter_sections[chapter].add("")

            if not chapter_sections:
                return []

            chapters: List[Dict[str, Any]] = []
            for i, (chapter, sections) in enumerate(sorted(chapter_sections.items())):
                non_empty = [s for s in sections if s]
                difficulty = 2 + min(i, 3)
                estimated_hours = max(2, len(non_empty)) if non_empty else 2
                chapters.append({
                    "id": f"kb_{course_name}_{i+1:02d}",
                    "title": chapter,
                    "difficulty": difficulty,
                    "estimated_hours": estimated_hours,
                    "sections": sorted(non_empty) if non_empty else [],
                    "source": "knowledge_base",
                })

            return chapters
        except Exception as e:
            logger.warning(f"从知识库发现章节失败 [{course_name}]: {e}")
            return []

    def _get_chapters(self, course_name: str, kb_chapters: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        if kb_chapters:
            return kb_chapters
        return COURSE_CHAPTERS.get(course_name, [])

    async def generate_learning_path(
        self,
        profile: Dict[str, Any],
        course_name: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not course_name:
            course_name = self._infer_course_from_profile(profile)

        kb_chapters = await self._discover_chapters_from_kb(course_name)
        chapters = self._get_chapters(course_name, kb_chapters if kb_chapters else None)

        if not chapters:
            return self._build_fallback_path(course_name, profile)

        profile_str = self._format_profile(profile)
        chapters_str = json.dumps(
            [{k: v for k, v in ch.items() if k != "source"} for ch in chapters],
            ensure_ascii=False, indent=2,
        )

        kb_str = ""
        if context and context.get("knowledge_base"):
            kb_str = f"\n\n知识库参考内容（用于丰富学习目标和资源建议）：\n{context['knowledge_base']}"

        prompt = PATH_GENERATION_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            course_name=course_name,
            chapters_info=chapters_str,
        ) + kb_str

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习路径规划专家。请严格按照JSON格式返回结果。**必须基于提供的课程章节信息来规划路径**，并优先使用知识库中的内容来丰富每个节点的学习目标和资源建议。"),
                HumanMessage(content=prompt),
            ])
            path = self._parse_json_response(response.content)
            if path and path.get("nodes"):
                path["course_name"] = course_name
                path = self._adjust_timing_by_profile(path, profile)
                path = self._insert_review_nodes(path)
                return path
        except Exception as e:
            logger.warning(f"LLM路径规划失败 [{course_name}]: {e}")

        fallback = self._build_fallback_path(course_name, profile)
        fallback = self._insert_review_nodes(fallback)
        return fallback

    async def auto_adjust_path_after_evaluation(
        self,
        path: Dict[str, Any],
        evaluation_results: Dict[str, Any],
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not path or not path.get("nodes"):
            return path

        adjusted = self.adjust_path(path, evaluation_results, profile)
        adjusted = self._update_node_statuses(adjusted, evaluation_results)
        adjusted = self._insert_reinforcement_nodes(adjusted, evaluation_results)
        adjusted = self._insert_review_nodes(adjusted)
        return adjusted

    def _update_node_statuses(
        self,
        path: Dict[str, Any],
        evaluation_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        results_by_topic: Dict[str, Dict[str, Any]] = {}
        for r in evaluation_results.get("results", []):
            topic = r.get("topic", "")
            if topic:
                results_by_topic[topic] = r

        for node in path.get("nodes", []):
            title = node.get("title", "")
            if title in results_by_topic:
                r = results_by_topic[title]
                score = r.get("score", 0)
                if score >= 80:
                    node["status"] = "mastered"
                elif score >= 50:
                    node["status"] = "learning"
                else:
                    node["status"] = "not_started"
        return path

    def _insert_reinforcement_nodes(
        self,
        path: Dict[str, Any],
        evaluation_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        weak_topics: List[str] = []
        for r in evaluation_results.get("results", []):
            score = r.get("score", 0)
            if score < 60:
                weak_topics.append(r.get("topic", ""))

        if not weak_topics:
            return path

        nodes = path.get("nodes", [])
        existing_ids = {n.get("node_id", n.get("id", "")) for n in nodes}
        max_order = max((n.get("order", 0) for n in nodes), default=0)
        reinforcement_nodes: List[Dict[str, Any]] = []

        for i, topic in enumerate(weak_topics):
            node_id = f"reinforce_{topic[:20]}_{i+1}"
            if node_id in existing_ids:
                continue
            max_order += 1
            reinforcement_nodes.append({
                "node_id": node_id,
                "chapter_id": "",
                "title": f"加强学习: {topic}",
                "difficulty": 3,
                "estimated_hours": 1,
                "prerequisites": [],
                "resource_suggestions": ["针对性练习题", "概念辨析材料", "错题回顾"],
                "learning_objectives": [f"巩固{topic}的核心概念", f"纠正{topic}的常见误区"],
                "assessment_checkpoint": True,
                "order": max_order,
                "node_type": "reinforcement",
                "related_topic": topic,
            })

        if reinforcement_nodes:
            nodes.extend(reinforcement_nodes)
            path["nodes"] = nodes
            path["total_estimated_hours"] = path.get("total_estimated_hours", 0) + sum(
                n.get("estimated_hours", 1) for n in reinforcement_nodes
            )
        return path

    def _insert_review_nodes(self, path: Dict[str, Any]) -> Dict[str, Any]:
        nodes = path.get("nodes", [])
        if not nodes:
            return path

        existing_ids = {n.get("node_id", n.get("id", "")) for n in nodes}
        learning_nodes = [
            n for n in nodes
            if n.get("node_type") not in ("review", "reinforcement")
            and n.get("assessment_checkpoint", False)
        ]

        if not learning_nodes:
            return path

        review_nodes: List[Dict[str, Any]] = []
        max_order = max((n.get("order", 0) for n in nodes), default=0)

        for node in learning_nodes:
            node_id = node.get("node_id", node.get("id", ""))
            title = node.get("title", "")
            for interval in REVIEW_INTERVALS:
                review_id = f"review_{node_id}_d{interval}"
                if review_id in existing_ids:
                    continue
                max_order += 1
                review_nodes.append({
                    "node_id": review_id,
                    "chapter_id": node.get("chapter_id", ""),
                    "title": f"复习: {title} ({interval}天后)",
                    "difficulty": node.get("difficulty", 2),
                    "estimated_hours": 0.5,
                    "prerequisites": [node_id],
                    "resource_suggestions": ["复习笔记", "快速练习题"],
                    "learning_objectives": [f"巩固{title}的记忆", "检测遗忘程度"],
                    "assessment_checkpoint": False,
                    "order": max_order,
                    "node_type": "review",
                    "review_for": node_id,
                    "review_interval_days": interval,
                    "scheduled_date": (datetime.now() + timedelta(days=interval)).isoformat()[:10],
                })

        if review_nodes:
            nodes.extend(review_nodes)
            path["nodes"] = nodes
            path["total_estimated_hours"] = path.get("total_estimated_hours", 0) + sum(
                n.get("estimated_hours", 0.5) for n in review_nodes
            )
        return path

    def adjust_path(
        self,
        path: Dict[str, Any],
        evaluation_results: Dict[str, Any],
        profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not path or not path.get("nodes"):
            return path

        profile = profile or {}
        profile_str = self._format_profile(profile)
        path_str = json.dumps(path, ensure_ascii=False, indent=2)
        eval_str = json.dumps(evaluation_results, ensure_ascii=False, indent=2)

        prompt = PATH_ADJUST_SYSTEM_PROMPT.format(
            current_path=path_str,
            evaluation_results=eval_str,
            student_profile=profile_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习路径调整专家。请严格按照JSON格式返回调整后的学习路径。"),
                HumanMessage(content=prompt),
            ])
            adjusted = self._parse_json_response(response.content)
            if adjusted and adjusted.get("nodes"):
                return adjusted
        except Exception as e:
            logger.warning(f"LLM路径调整失败: {e}")

        return path

    def recommend_next_resource(
        self,
        profile: Dict[str, Any],
        path: Dict[str, Any],
        completed_nodes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        completed_nodes = completed_nodes or []
        profile_str = self._format_profile(profile)
        path_str = json.dumps(path, ensure_ascii=False, indent=2)

        prompt = NEXT_RESOURCE_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            learning_path=path_str,
            completed_nodes=json.dumps(completed_nodes, ensure_ascii=False),
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习资源推荐专家。请严格按照JSON格式返回推荐结果。"),
                HumanMessage(content=prompt),
            ])
            result = self._parse_json_response(response.content)
            if result:
                return result
        except Exception as e:
            logger.warning(f"LLM资源推荐失败: {e}")

        nodes = path.get("nodes", [])
        all_ids = [n.get("node_id") or n.get("id", "") for n in nodes]
        next_id = None
        for nid in all_ids:
            if nid not in completed_nodes:
                next_id = nid
                break

        return {
            "next_node": {
                "node_id": next_id or "node_01",
                "reason": "按照学习路径顺序推荐",
            },
            "alternative_nodes": [],
            "suggested_resource_types": profile.get("preferred_resource_types", ["doc", "exercise"]),
            "study_tips": "建议按照学习路径顺序逐步学习。",
            "estimated_completion": "1-2课时",
        }

    def get_resource_push_list(
        self,
        profile: Dict[str, Any],
        path: Dict[str, Any],
        behavior_stats: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        profile_str = self._format_profile(profile)
        path_str = json.dumps(path, ensure_ascii=False, indent=2)

        prompt = RESOURCE_PUSH_SYSTEM_PROMPT.format(
            student_profile=profile_str,
            learning_path=path_str,
        )

        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一位学习资源推送专家。请严格按照JSON格式返回推送列表。"),
                HumanMessage(content=prompt),
            ])
            result = self._parse_json_response(response.content)
            if result and result.get("push_list"):
                # 如果有行为统计数据，优先插入低正确率知识点的资源
                if behavior_stats:
                    low_accuracy_topics = behavior_stats.get("low_accuracy_topics", [])
                    for topic in low_accuracy_topics[:3]:
                        result["push_list"].insert(0, {
                            "priority": 1,
                            "resource_type": "exercises",
                            "topic": topic,
                            "reason": f"近期「{topic}」正确率偏低，建议加强练习",
                            "urgency": "high",
                            "difficulty": 2,
                        })
                return result
        except Exception as e:
            logger.warning(f"LLM推送列表生成失败: {e}")

        nodes = path.get("nodes", [])
        preferred_types = profile.get("preferred_resource_types", ["doc", "exercise", "mindmap"])
        push_list: List[Dict[str, Any]] = []

        # 如果有行为统计数据，优先推送低正确率知识点的资源
        if behavior_stats:
            low_accuracy_topics = behavior_stats.get("low_accuracy_topics", [])
            for topic in low_accuracy_topics[:3]:
                push_list.append({
                    "priority": 1,
                    "resource_type": "exercises",
                    "topic": topic,
                    "reason": f"近期「{topic}」正确率偏低，建议加强练习",
                    "urgency": "high",
                    "difficulty": 2,
                })

        for i, node in enumerate(nodes[:6]):
            push_list.append({
                "priority": i + 1,
                "resource_type": preferred_types[i % len(preferred_types)],
                "topic": node.get("title", f"学习节点{i+1}"),
                "reason": "基于学习路径顺序",
                "urgency": "high" if i < 2 else ("medium" if i < 4 else "low"),
                "difficulty": node.get("difficulty", 3),
            })

        return {
            "push_list": push_list,
            "push_strategy": "按照学习路径从基础到进阶的顺序推送，优先推送基础学习资源。",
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
            logger.warning(f"解析路径JSON失败: {e}")
            return None

    def _build_fallback_path(
        self, course_name: str, profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        chapters = COURSE_CHAPTERS.get(course_name, [])
        if chapters:
            nodes: List[Dict[str, Any]] = []
            for i, ch in enumerate(chapters):
                nodes.append({
                    "node_id": ch.get("id", f"node_{i+1:02d}"),
                    "title": ch.get("title", f"章节{i+1}"),
                    "difficulty": ch.get("difficulty", 3),
                    "estimated_hours": ch.get("estimated_hours", 2),
                    "prerequisites": [chapters[i-1]["id"]] if i > 0 else [],
                    "resource_suggestions": ["课程文档", "练习题", "拓展阅读"],
                    "learning_objectives": [f"掌握{ch.get('title', '')}的基本内容"],
                    "assessment_checkpoint": True,
                    "order": i + 1,
                })
            total_hours = sum(ch.get("estimated_hours", 2) for ch in chapters)
            pace = profile.get("learning_pace", "moderate")
            if pace == "slow":
                total_hours = int(total_hours * 1.3)
            elif pace == "fast":
                total_hours = int(total_hours * 0.7)

            return {
                "course_name": course_name,
                "total_estimated_hours": total_hours,
                "weekly_plan": {"sessions_per_week": 3, "hours_per_session": 1},
                "nodes": nodes,
                "recommendations": {
                    "study_strategy": f"按照{course_name}课程章节顺序学习，每个节点完成后进行自我评估。",
                    "key_focus_areas": [ch.get("title", "") for ch in chapters[:3]],
                    "risk_areas": [ch.get("title", "") for ch in chapters[-2:]],
                },
            }

        result = dict(FALLBACK_PATH)
        result["course_name"] = course_name
        return result

    def _adjust_timing_by_profile(
        self, path: Dict[str, Any], profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        pace = profile.get("learning_pace", "moderate")
        if pace == "slow":
            multiplier = 1.3
        elif pace == "fast":
            multiplier = 0.7
        else:
            multiplier = 1.0

        path["total_estimated_hours"] = int(
            path.get("total_estimated_hours", 10) * multiplier
        )
        for node in path.get("nodes", []):
            node["estimated_hours"] = round(
                node.get("estimated_hours", 2) * multiplier, 1
            )
        return path

    @staticmethod
    def _format_profile(profile: Dict[str, Any]) -> str:
        if not profile:
            return "学生画像数据有限。"

        parts: List[str] = []
        if profile.get("major"):
            parts.append(f"专业: {profile['major']}")
        if profile.get("grade_level"):
            parts.append(f"学历: {profile['grade_level']}")
        if profile.get("target_courses"):
            parts.append(f"目标课程: {', '.join(profile['target_courses'])}")
        kb = profile.get("knowledge_base", {})
        if kb.get("level"):
            parts.append(f"知识水平: {kb['level']}")
        if kb.get("weak_concepts"):
            parts.append(f"薄弱知识点: {', '.join(kb['weak_concepts'])}")
        if profile.get("learning_pace"):
            parts.append(f"学习节奏: {profile['learning_pace']}")
        if profile.get("learning_time_per_week"):
            parts.append(f"每周学习时间: {profile['learning_time_per_week']}")
        if profile.get("learning_goals"):
            parts.append(f"学习目标: {', '.join(profile['learning_goals'])}")
        return "\n".join(parts)

    @staticmethod
    def _infer_course_from_profile(profile: Dict[str, Any]) -> str:
        target = profile.get("target_courses", [])
        if target:
            return target[0]
        return ""

    def get_course_chapters(self, course_name: str) -> List[Dict[str, Any]]:
        if course_name in COURSE_CHAPTERS:
            return COURSE_CHAPTERS[course_name]
        return []
