"""自适应闭环服务 - 评估结果自动触发路径调整和资源再生成"""

import logging
from typing import Any, Dict, Optional

from app.agents.collaboration import CollaborationChain, CollaborationContext

logger = logging.getLogger(__name__)


class AdaptiveLoopService:
    """自适应闭环服务

    当评估结果低于阈值时，自动触发协作链：
    评估结果 → 路径调整 → 资源再生成
    """

    async def run_post_evaluation_loop(
        self,
        student_profile: Dict[str, Any],
        evaluation_results: Dict[str, Any],
        learning_path: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行评估后的自适应闭环

        Args:
            student_profile: 学生画像数据
            evaluation_results: 评估结果（包含答题详情）
            learning_path: 当前学习路径（可选）

        Returns:
            包含调整后路径、新生成资源和薄弱点的结果字典
        """
        # 从评估结果中提取薄弱点
        weak_areas = []
        for q in evaluation_results.get("question_results", []):
            if not q.get("is_correct", False):
                kp = q.get("knowledge_point", "")
                if kp:
                    weak_areas.append(kp)

        # 如果没有question_results，尝试从其他字段提取
        if not weak_areas:
            weak_areas = evaluation_results.get("weak_areas", [])

        # 从knowledge_gaps中补充薄弱点
        knowledge_gaps = evaluation_results.get("knowledge_gaps", [])
        for gap in knowledge_gaps:
            if gap and gap not in weak_areas:
                weak_areas.append(gap)

        # 从recommended_review中补充薄弱点
        recommended_review = evaluation_results.get("recommended_review", [])
        for topic in recommended_review:
            if topic and topic not in weak_areas:
                weak_areas.append(topic)

        # 如果答错且没有提取到薄弱点，使用课程名称作为兜底
        if not weak_areas and not evaluation_results.get("is_correct", True):
            course_name = evaluation_results.get("course_name", "")
            if course_name:
                weak_areas.append(course_name)

        chain = CollaborationChain()
        ctx = CollaborationContext(
            student_profile=student_profile,
            evaluation_results=evaluation_results,
            learning_path=learning_path or {},
            weak_areas=[w for w in weak_areas if w],
        )
        ctx = await chain.evaluate_then_adjust(ctx)

        return {
            "adjusted_path": ctx.learning_path,
            "new_resources": ctx.generated_resources,
            "weak_areas": ctx.weak_areas,
            "iterations": ctx.iteration_count,
        }


adaptive_loop_service = AdaptiveLoopService()
