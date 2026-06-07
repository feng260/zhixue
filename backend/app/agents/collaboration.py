"""智能体深度协作链模块

定义智能体之间的协作链，实现前一个智能体的输出作为后一个智能体的输入，
形成闭环协作，提升学习效果。
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.agents.profile_agent import ProfileAgent
from app.agents.content_agent import ContentGenerationAgent
from app.agents.path_agent import PathPlanningAgent
from app.agents.tutoring_agent import TutoringAgent
from app.agents.evaluation_agent import EvaluationAgent

logger = logging.getLogger(__name__)


@dataclass
class CollaborationContext:
    """协作链上下文，在智能体之间传递数据"""

    # 学生画像
    student_profile: Dict[str, Any] = field(default_factory=dict)
    # 评估结果
    evaluation_results: Dict[str, Any] = field(default_factory=dict)
    # 已生成的资源列表
    generated_resources: List[Dict[str, Any]] = field(default_factory=list)
    # 学习路径
    learning_path: Dict[str, Any] = field(default_factory=dict)
    # 薄弱领域
    weak_areas: List[str] = field(default_factory=list)
    # 知识盲区
    knowledge_gaps: List[str] = field(default_factory=list)
    # 当前迭代次数
    iteration_count: int = 0
    # 最大迭代次数
    max_iterations: int = 3
    # 错误追踪
    errors: List[Dict[str, Any]] = field(default_factory=list)
    # 部分结果（用于降级恢复）
    partial_results: Dict[str, Any] = field(default_factory=dict)


class CollaborationChain:
    """智能体协作链

    实现多种智能体协作模式，每个协作链中前一个智能体的输出
    作为后一个智能体的输入，形成深度协作闭环。
    """

    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm
        self._profile_agent: Optional[ProfileAgent] = None
        self._content_agent: Optional[ContentGenerationAgent] = None
        self._path_agent: Optional[PathPlanningAgent] = None
        self._tutoring_agent: Optional[TutoringAgent] = None
        self._evaluation_agent: Optional[EvaluationAgent] = None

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

    def _ensure_agents(self) -> None:
        """延迟初始化所有智能体实例"""
        if self._profile_agent is None:
            self._profile_agent = ProfileAgent(self.llm)
            self._content_agent = ContentGenerationAgent(self.llm)
            self._path_agent = PathPlanningAgent(self.llm)
            self._tutoring_agent = TutoringAgent(self.llm)
            self._evaluation_agent = EvaluationAgent(self.llm)

    def _record_error(self, ctx: CollaborationContext, stage: str, error: Exception, recoverable: bool = True) -> None:
        """记录协作链执行中的错误"""
        error_info = {
            "stage": stage,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "recoverable": recoverable,
            "timestamp": datetime.now().isoformat(),
        }
        ctx.errors.append(error_info)
        if recoverable:
            logger.warning(f"协作链 [{stage}] 阶段可恢复错误: {error}")
        else:
            logger.error(f"协作链 [{stage}] 阶段不可恢复错误: {error}")

    def _try_recover(self, ctx: CollaborationContext, stage: str) -> bool:
        """尝试从错误中恢复，返回是否可以继续"""
        stage_errors = [e for e in ctx.errors if e["stage"] == stage and not e["recoverable"]]
        if stage_errors:
            logger.error(f"协作链 [{stage}] 存在不可恢复错误，终止该阶段")
            return False
        return True

    def _log_error_summary(self, ctx: CollaborationContext, chain_name: str) -> None:
        """输出协作链执行的错误摘要日志"""
        if ctx.errors:
            recoverable_count = sum(1 for e in ctx.errors if e["recoverable"])
            logger.warning(f"协作链 [{chain_name}] 执行完成，共 {len(ctx.errors)} 个错误（{recoverable_count} 个可恢复）")

    async def evaluate_then_adjust(
        self,
        ctx: CollaborationContext,
        topic: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> CollaborationContext:
        """评估→调整路径→生成针对性资源 协作链

        1. 评估智能体生成测验并检测薄弱点
        2. 路径智能体根据评估结果调整学习路径
        3. 内容智能体针对薄弱点生成针对性资源

        Args:
            ctx: 协作链上下文
            topic: 评估主题
            context: 额外上下文（如知识库内容）

        Returns:
            更新后的协作链上下文
        """
        self._ensure_agents()
        ctx.iteration_count += 1
        logger.info(f"协作链 [evaluate_then_adjust] 开始，第 {ctx.iteration_count} 次迭代")

        # 第一步：评估智能体生成测验
        try:
            quiz = await asyncio.to_thread(
                self._evaluation_agent.generate_quiz,
                profile=ctx.student_profile,
                topic=topic or "综合知识",
                question_count=5,
                difficulty=ctx.student_profile.get("knowledge_level", 3),
                context=context,
            )
            ctx.evaluation_results = quiz

            # 提取薄弱点和知识盲区
            weak_areas = quiz.get("weak_areas", [])
            knowledge_gaps = []
            for q in quiz.get("questions", []):
                for gap in q.get("related_topics", []):
                    if gap and gap not in knowledge_gaps:
                        knowledge_gaps.append(gap)

            if weak_areas:
                ctx.weak_areas = weak_areas
            if knowledge_gaps:
                ctx.knowledge_gaps = knowledge_gaps

            logger.info(f"评估完成，检测到薄弱点: {ctx.weak_areas}, 知识盲区: {ctx.knowledge_gaps}")
        except Exception as e:
            self._record_error(ctx, "评估阶段", e, recoverable=True)
            # 尝试降级恢复：使用已有评估结果中的薄弱点继续后续步骤
            if not ctx.weak_areas and ctx.evaluation_results:
                ctx.weak_areas = ctx.evaluation_results.get("weak_areas", [])

        # 如果没有薄弱点且迭代未超限，直接返回
        if not ctx.weak_areas and not ctx.knowledge_gaps:
            logger.info("未检测到薄弱点，协作链结束")
            self._log_error_summary(ctx, "evaluate_then_adjust")
            return ctx

        # 第二步：路径智能体根据评估结果调整学习路径
        if ctx.learning_path and ctx.evaluation_results:
            try:
                adjusted_path = await asyncio.to_thread(
                    self._path_agent.adjust_path,
                    path=ctx.learning_path,
                    evaluation_results=ctx.evaluation_results,
                    profile=ctx.student_profile,
                )
                ctx.learning_path = adjusted_path
                logger.info("学习路径已根据评估结果调整")
            except Exception as e:
                self._record_error(ctx, "路径调整阶段", e, recoverable=True)
                # 降级恢复：保留原路径继续

        # 第三步：内容智能体针对薄弱点生成针对性资源
        for weak_topic in ctx.weak_areas[:3]:
            try:
                resource = await asyncio.to_thread(
                    self._content_agent.generate_resource,
                    student_profile=ctx.student_profile,
                    resource_type="exercises",
                    topic=weak_topic,
                    difficulty=max(1, ctx.student_profile.get("knowledge_level", 3) - 1),
                    context=context,
                )
                ctx.generated_resources.append(resource)
                logger.info(f"已为薄弱点「{weak_topic}」生成针对性资源")
            except Exception as e:
                self._record_error(ctx, "资源生成阶段", e, recoverable=True)
                # 记录错误但继续处理其他薄弱点

        logger.info(f"协作链 [evaluate_then_adjust] 完成，共生成 {len(ctx.generated_resources)} 项资源")
        self._log_error_summary(ctx, "evaluate_then_adjust")
        return ctx

    async def profile_then_path(
        self,
        ctx: CollaborationContext,
        message: str = "",
        course_name: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> CollaborationContext:
        """画像更新→路径规划→资源推送 协作链

        1. 画像智能体根据新信息更新学生画像
        2. 路径智能体根据更新后的画像规划学习路径
        3. 内容智能体根据路径推送资源

        Args:
            ctx: 协作链上下文
            message: 学生新信息
            course_name: 课程名称
            context: 额外上下文

        Returns:
            更新后的协作链上下文
        """
        self._ensure_agents()
        ctx.iteration_count += 1
        logger.info(f"协作链 [profile_then_path] 开始，第 {ctx.iteration_count} 次迭代")

        # 第一步：画像智能体更新学生画像
        if message:
            try:
                updated_profile = await asyncio.to_thread(
                    self._profile_agent.update_profile,
                    profile=ctx.student_profile,
                    new_info=message,
                    context=context,
                )
                ctx.student_profile = updated_profile
                logger.info("学生画像已更新")
            except Exception as e:
                self._record_error(ctx, "画像更新阶段", e, recoverable=True)
                # 降级恢复：保留原画像继续后续步骤

        # 第二步：路径智能体根据画像规划学习路径
        if course_name or ctx.student_profile.get("target_courses"):
            target_course = course_name
            if not target_course:
                target_courses = ctx.student_profile.get("target_courses", [])
                target_course = target_courses[0] if target_courses else ""

            if target_course:
                try:
                    path = await asyncio.to_thread(
                        self._path_agent.generate_learning_path,
                        profile=ctx.student_profile,
                        course_name=target_course,
                        context=context,
                    )
                    ctx.learning_path = path
                    logger.info(f"已为课程「{target_course}」规划学习路径")
                except Exception as e:
                    self._record_error(ctx, "路径规划阶段", e, recoverable=True)
                    # 降级恢复：保留原路径继续

        # 第三步：内容智能体根据路径推送资源
        if ctx.learning_path and ctx.learning_path.get("nodes"):
            try:
                push_result = await asyncio.to_thread(
                    self._path_agent.get_resource_push_list,
                    profile=ctx.student_profile,
                    path=ctx.learning_path,
                )
                # 根据推送列表生成前2项资源
                for item in push_result.get("push_list", [])[:2]:
                    try:
                        resource = await asyncio.to_thread(
                            self._content_agent.generate_resource,
                            student_profile=ctx.student_profile,
                            resource_type=item.get("resource_type", "course_doc"),
                            topic=item.get("topic", ""),
                            difficulty=item.get("difficulty", 3),
                            context=context,
                        )
                        ctx.generated_resources.append(resource)
                    except Exception as e:
                        self._record_error(ctx, "资源推送阶段", e, recoverable=True)
                        # 记录错误但继续处理其他推送项
                logger.info(f"已根据路径推送 {len(ctx.generated_resources)} 项资源")
            except Exception as e:
                self._record_error(ctx, "推送列表生成阶段", e, recoverable=True)
                # 降级恢复：推送列表生成失败，跳过资源推送

        logger.info(f"协作链 [profile_then_path] 完成")
        self._log_error_summary(ctx, "profile_then_path")
        return ctx

    async def tutor_then_evaluate(
        self,
        ctx: CollaborationContext,
        question: str = "",
        context: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> CollaborationContext:
        """辅导讲解→评估检测 协作链

        1. 辅导智能体针对问题进行讲解
        2. 评估智能体生成测验检测理解程度
        3. 如果检测到薄弱点，继续辅导

        Args:
            ctx: 协作链上下文
            question: 学生问题
            context: 额外上下文
            history: 对话历史

        Returns:
            更新后的协作链上下文
        """
        self._ensure_agents()
        ctx.iteration_count += 1
        logger.info(f"协作链 [tutor_then_evaluate] 开始，第 {ctx.iteration_count} 次迭代")

        # 第一步：辅导智能体讲解
        tutoring_result = {}
        if question:
            try:
                tutoring_result = await asyncio.to_thread(
                    self._tutoring_agent.answer_question,
                    profile=ctx.student_profile,
                    question=question,
                    context=context,
                    history=history,
                )
                logger.info("辅导讲解完成")
            except Exception as e:
                self._record_error(ctx, "辅导阶段", e, recoverable=True)
                # 降级恢复：辅导失败仍可继续评估

        # 第二步：评估智能体生成测验检测理解程度
        topic = question[:50] if question else "综合知识"
        try:
            quiz = await asyncio.to_thread(
                self._evaluation_agent.generate_quiz,
                profile=ctx.student_profile,
                topic=topic,
                question_count=3,
                difficulty=ctx.student_profile.get("knowledge_level", 3),
                context=context,
            )
            ctx.evaluation_results = quiz

            # 提取薄弱点
            weak_areas = quiz.get("weak_areas", [])
            if weak_areas:
                ctx.weak_areas = weak_areas
                logger.info(f"评估检测到薄弱点: {weak_areas}")

                # 第三步：如果检测到薄弱点且未超过最大迭代，继续辅导
                if ctx.iteration_count < ctx.max_iterations:
                    weak_topics = ", ".join(weak_areas)
                    try:
                        follow_up = await asyncio.to_thread(
                            self._tutoring_agent.answer_question,
                            profile=ctx.student_profile,
                            question=f"请针对以下薄弱知识点进行详细讲解：{weak_topics}",
                            context=context,
                            history=history,
                        )
                        # 将后续辅导结果合并到原始辅导结果中
                        if isinstance(tutoring_result, dict) and isinstance(follow_up, dict):
                            original_answer = tutoring_result.get("answer", "")
                            follow_up_answer = follow_up.get("answer", "")
                            tutoring_result["answer"] = (
                                original_answer + "\n\n---\n\n针对薄弱点的补充讲解：\n" + follow_up_answer
                                if original_answer
                                else follow_up_answer
                            )
                        logger.info("已针对薄弱点生成补充辅导")
                    except Exception as e:
                        self._record_error(ctx, "补充辅导阶段", e, recoverable=True)
                        # 降级恢复：补充辅导失败，保留已有辅导结果
        except Exception as e:
            self._record_error(ctx, "评估阶段", e, recoverable=True)
            # 降级恢复：评估失败，尝试使用已有评估结果中的薄弱点
            if not ctx.weak_areas and ctx.evaluation_results:
                ctx.weak_areas = ctx.evaluation_results.get("weak_areas", [])

        logger.info(f"协作链 [tutor_then_evaluate] 完成")
        self._log_error_summary(ctx, "tutor_then_evaluate")
        return ctx

    async def full_learning_cycle(
        self,
        ctx: CollaborationContext,
        message: str = "",
        course_name: str = "",
        context: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> CollaborationContext:
        """完整学习闭环：画像→路径→评估→调整→辅导

        1. 画像智能体更新学生画像
        2. 路径智能体规划学习路径
        3. 评估智能体检测掌握程度
        4. 路径智能体根据评估结果调整路径
        5. 辅导智能体针对薄弱点进行辅导

        Args:
            ctx: 协作链上下文
            message: 学生消息
            course_name: 课程名称
            context: 额外上下文
            history: 对话历史

        Returns:
            更新后的协作链上下文
        """
        self._ensure_agents()
        ctx.iteration_count += 1
        logger.info(f"协作链 [full_learning_cycle] 开始，第 {ctx.iteration_count} 次迭代")

        # 第一步：画像智能体更新学生画像
        if message:
            try:
                updated_profile = await asyncio.to_thread(
                    self._profile_agent.update_profile,
                    profile=ctx.student_profile,
                    new_info=message,
                    context=context,
                )
                ctx.student_profile = updated_profile
                logger.info("完整闭环：学生画像已更新")
            except Exception as e:
                self._record_error(ctx, "画像更新阶段", e, recoverable=True)
                # 降级恢复：保留原画像继续后续步骤

        # 第二步：路径智能体规划学习路径
        target_course = course_name
        if not target_course:
            target_courses = ctx.student_profile.get("target_courses", [])
            target_course = target_courses[0] if target_courses else ""

        if target_course:
            try:
                path = await asyncio.to_thread(
                    self._path_agent.generate_learning_path,
                    profile=ctx.student_profile,
                    course_name=target_course,
                    context=context,
                )
                ctx.learning_path = path
                logger.info(f"完整闭环：已为课程「{target_course}」规划学习路径")
            except Exception as e:
                self._record_error(ctx, "路径规划阶段", e, recoverable=True)
                # 降级恢复：保留原路径继续

        # 第三步：评估智能体检测掌握程度
        topic = message[:50] if message else (target_course or "综合知识")
        try:
            quiz = await asyncio.to_thread(
                self._evaluation_agent.generate_quiz,
                profile=ctx.student_profile,
                topic=topic,
                question_count=5,
                difficulty=ctx.student_profile.get("knowledge_level", 3),
                context=context,
            )
            ctx.evaluation_results = quiz

            weak_areas = quiz.get("weak_areas", [])
            knowledge_gaps = []
            for q in quiz.get("questions", []):
                for gap in q.get("related_topics", []):
                    if gap and gap not in knowledge_gaps:
                        knowledge_gaps.append(gap)
            if weak_areas:
                ctx.weak_areas = weak_areas
            if knowledge_gaps:
                ctx.knowledge_gaps = knowledge_gaps

            logger.info(f"完整闭环：评估完成，薄弱点: {ctx.weak_areas}")
        except Exception as e:
            self._record_error(ctx, "评估阶段", e, recoverable=True)
            # 降级恢复：评估失败，尝试使用已有评估结果中的薄弱点
            if not ctx.weak_areas and ctx.evaluation_results:
                ctx.weak_areas = ctx.evaluation_results.get("weak_areas", [])

        # 第四步：路径智能体根据评估结果调整路径
        if ctx.learning_path and ctx.evaluation_results:
            try:
                adjusted_path = await asyncio.to_thread(
                    self._path_agent.adjust_path,
                    path=ctx.learning_path,
                    evaluation_results=ctx.evaluation_results,
                    profile=ctx.student_profile,
                )
                ctx.learning_path = adjusted_path
                logger.info("完整闭环：学习路径已根据评估结果调整")
            except Exception as e:
                self._record_error(ctx, "路径调整阶段", e, recoverable=True)
                # 降级恢复：保留原路径继续

        # 第五步：辅导智能体针对薄弱点进行辅导
        if ctx.weak_areas:
            weak_topics = ", ".join(ctx.weak_areas)
            try:
                tutoring_response = await asyncio.to_thread(
                    self._tutoring_agent.answer_question,
                    profile=ctx.student_profile,
                    question=f"请针对以下薄弱知识点进行详细讲解：{weak_topics}",
                    context=context,
                    history=history,
                )
                logger.info("完整闭环：已针对薄弱点生成辅导内容")

                # 针对薄弱点生成针对性资源
                for weak_topic in ctx.weak_areas[:2]:
                    try:
                        resource = await asyncio.to_thread(
                            self._content_agent.generate_resource,
                            student_profile=ctx.student_profile,
                            resource_type="exercises",
                            topic=weak_topic,
                            difficulty=max(1, ctx.student_profile.get("knowledge_level", 3) - 1),
                            context=context,
                        )
                        ctx.generated_resources.append(resource)
                    except Exception as e:
                        self._record_error(ctx, "资源生成阶段", e, recoverable=True)
                        # 记录错误但继续处理其他薄弱点
            except Exception as e:
                self._record_error(ctx, "辅导阶段", e, recoverable=True)
                # 降级恢复：辅导失败，保留已有结果继续

        logger.info(f"协作链 [full_learning_cycle] 完成，共生成 {len(ctx.generated_resources)} 项资源")
        self._log_error_summary(ctx, "full_learning_cycle")
        return ctx


# 全局单例
collaboration_chain = CollaborationChain()
