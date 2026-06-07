import logging
from typing import Dict, List, Optional, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.models.student import KnowledgeState

logger = logging.getLogger(__name__)

DEFAULT_P_L0 = 0.2
DEFAULT_P_T = 0.1
DEFAULT_P_G = 0.25
DEFAULT_P_S = 0.2


class KnowledgeTracingService:

    @staticmethod
    def _bkt_update(p_known: float, p_learn: float, p_guess: float, p_slip: float, correct: bool) -> float:
        if correct:
            p_correct_given_known = 1.0 - p_slip
            p_correct_given_unknown = p_guess
            p_correct = p_known * p_correct_given_known + (1.0 - p_known) * p_correct_given_unknown
            if p_correct < 1e-10:
                p_correct = 1e-10
            p_known_post = (p_known * p_correct_given_known) / p_correct
        else:
            p_incorrect_given_known = p_slip
            p_incorrect_given_unknown = 1.0 - p_guess
            p_incorrect = p_known * p_incorrect_given_known + (1.0 - p_known) * p_incorrect_given_unknown
            if p_incorrect < 1e-10:
                p_incorrect = 1e-10
            p_known_post = (p_known * p_incorrect_given_known) / p_incorrect

        p_known_post = p_known_post + (1.0 - p_known_post) * p_learn
        return max(0.0, min(1.0, p_known_post))

    async def update_state(
        self,
        db: AsyncSession,
        student_id: str,
        knowledge_id: str,
        correct: bool,
        course_name: str = "",
        knowledge_title: str = "",
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(KnowledgeState).where(
                KnowledgeState.student_id == student_id,
                KnowledgeState.knowledge_id == knowledge_id,
            )
        )
        state = result.scalar_one_or_none()

        if state is None:
            state = KnowledgeState(
                student_id=student_id,
                knowledge_id=knowledge_id,
                course_name=course_name,
                knowledge_title=knowledge_title,
                p_known=DEFAULT_P_L0,
                p_learn=DEFAULT_P_T,
                p_guess=DEFAULT_P_G,
                p_slip=DEFAULT_P_S,
                total_attempts=0,
                correct_attempts=0,
            )
            db.add(state)
            await db.flush()

        new_p_known = self._bkt_update(
            p_known=state.p_known,
            p_learn=state.p_learn,
            p_guess=state.p_guess,
            p_slip=state.p_slip,
            correct=correct,
        )

        state.p_known = new_p_known
        state.total_attempts += 1
        if correct:
            state.correct_attempts += 1
        if course_name:
            state.course_name = course_name
        if knowledge_title:
            state.knowledge_title = knowledge_title

        await db.commit()
        await db.refresh(state)

        return state.to_dict()

    async def get_state(
        self,
        db: AsyncSession,
        student_id: str,
        knowledge_id: str,
    ) -> Optional[Dict[str, Any]]:
        result = await db.execute(
            select(KnowledgeState).where(
                KnowledgeState.student_id == student_id,
                KnowledgeState.knowledge_id == knowledge_id,
            )
        )
        state = result.scalar_one_or_none()
        if state is None:
            return None
        return state.to_dict()

    async def get_weak_knowledge(
        self,
        db: AsyncSession,
        student_id: str,
        threshold: float = 0.5,
    ) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(KnowledgeState)
            .where(
                KnowledgeState.student_id == student_id,
                KnowledgeState.p_known < threshold,
            )
            .order_by(KnowledgeState.p_known.asc())
        )
        states = result.scalars().all()
        return [s.to_dict() for s in states]

    async def get_knowledge_heatmap(
        self,
        db: AsyncSession,
        student_id: str,
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(KnowledgeState)
            .where(KnowledgeState.student_id == student_id)
            .order_by(KnowledgeState.course_name, KnowledgeState.knowledge_id)
        )
        states = result.scalars().all()

        courses: Dict[str, List[Dict[str, Any]]] = {}
        for state in states:
            course = state.course_name or "未分类"
            if course not in courses:
                courses[course] = []
            courses[course].append({
                "knowledge_id": state.knowledge_id,
                "knowledge_title": state.knowledge_title or state.knowledge_id,
                "p_known": round(state.p_known, 4),
                "total_attempts": state.total_attempts,
                "correct_attempts": state.correct_attempts,
                "accuracy": round(state.correct_attempts / state.total_attempts, 4) if state.total_attempts > 0 else 0.0,
            })

        all_p_known = [s.p_known for s in states]
        avg_p_known = round(sum(all_p_known) / len(all_p_known), 4) if all_p_known else 0.0

        return {
            "student_id": student_id,
            "total_knowledge_points": len(states),
            "average_mastery": avg_p_known,
            "courses": courses,
        }

    async def predict_performance(
        self,
        db: AsyncSession,
        student_id: str,
        knowledge_ids: List[str],
    ) -> Dict[str, Any]:
        if not knowledge_ids:
            return {
                "student_id": student_id,
                "overall_probability": 0.0,
                "details": [],
            }

        result = await db.execute(
            select(KnowledgeState).where(
                KnowledgeState.student_id == student_id,
                KnowledgeState.knowledge_id.in_(knowledge_ids),
            )
        )
        states = result.scalars().all()
        state_map = {s.knowledge_id: s for s in states}

        details = []
        probabilities = []

        for kid in knowledge_ids:
            state = state_map.get(kid)
            if state:
                p_known = state.p_known
                p_guess = state.p_guess
                p_slip = state.p_slip
                p_correct = p_known * (1.0 - p_slip) + (1.0 - p_known) * p_guess
                details.append({
                    "knowledge_id": kid,
                    "knowledge_title": state.knowledge_title or kid,
                    "p_known": round(p_known, 4),
                    "p_correct": round(p_correct, 4),
                    "attempts": state.total_attempts,
                })
                probabilities.append(p_correct)
            else:
                p_correct = DEFAULT_P_L0 * (1.0 - DEFAULT_P_S) + (1.0 - DEFAULT_P_L0) * DEFAULT_P_G
                details.append({
                    "knowledge_id": kid,
                    "knowledge_title": kid,
                    "p_known": DEFAULT_P_L0,
                    "p_correct": round(p_correct, 4),
                    "attempts": 0,
                })
                probabilities.append(p_correct)

        overall = sum(probabilities) / len(probabilities) if probabilities else 0.0

        return {
            "student_id": student_id,
            "overall_probability": round(overall, 4),
            "details": details,
        }


kt_service = KnowledgeTracingService()
