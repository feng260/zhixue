import math
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.student import ReviewCard

logger = logging.getLogger(__name__)

FSRS_DEFAULT_WEIGHTS = [0.4, 0.6, 2.4, 5.8, 4.8, 1.3, 0.8, 0.2, 1.5, 0.3, 0.9, 0.4]
REQUEST_RETENTION = 0.9
MAXIMUM_INTERVAL = 365


class SRSService:
    def __init__(
        self,
        w: Optional[List[float]] = None,
        request_retention: float = REQUEST_RETENTION,
        maximum_interval: int = MAXIMUM_INTERVAL,
    ):
        self.w = w or FSRS_DEFAULT_WEIGHTS
        self.request_retention = request_retention
        self.maximum_interval = maximum_interval

    def _init_stability(self, rating: int) -> float:
        return self.w[rating - 1]

    def _init_difficulty(self, rating: int) -> float:
        d = self.w[4] - math.exp(self.w[5] * (rating - 1)) + 1
        return min(max(d, 1), 10)

    def _next_difficulty(self, d: float, rating: int) -> float:
        d_new = d + self.w[6] * (rating - 3)
        d_new = self.w[7] * self._init_difficulty(3) + (1 - self.w[7]) * d_new
        return min(max(d_new, 1), 10)

    def _retrievability(self, elapsed_days: float, stability: float) -> float:
        if stability <= 0:
            return 0
        return (1 + elapsed_days / (stability * 9)) ** (-1)

    def _next_stability_success(self, d: float, s: float, r: float) -> float:
        hard_penalty = 0.8 if d > 5 else 1.0
        return s * (
            1
            + math.exp(self.w[8])
            * (11 - d)
            * math.pow(max(s, 0.01), -self.w[9])
            * (math.exp(self.w[10] * (1 - r)) - 1)
            * hard_penalty
        )

    def _next_stability_fail(self, d: float, s: float, r: float) -> float:
        return (
            self.w[11]
            * math.pow(max(d, 0.01), -self.w[6])
            * (math.pow(max(s, 0.01) + 1, self.w[9]) - 1)
            * math.exp(self.w[10] * (1 - r))
        )

    def _next_interval(self, stability: float) -> int:
        interval = stability * 9 * ((1 / self.request_retention) ** 0.5 - 1)
        return min(max(int(round(interval)), 1), self.maximum_interval)

    async def review(
        self,
        db: AsyncSession,
        student_id: str,
        knowledge_id: int,
        rating: int,
        course_name: str = "",
        knowledge_title: str = "",
    ) -> Dict[str, Any]:
        if rating not in (1, 2, 3, 4):
            raise ValueError("rating 必须是 1(Again), 2(Hard), 3(Good), 4(Easy)")

        result = await db.execute(
            select(ReviewCard).where(
                and_(
                    ReviewCard.student_id == student_id,
                    ReviewCard.knowledge_id == knowledge_id,
                )
            )
        )
        card = result.scalar_one_or_none()

        now = datetime.now(timezone.utc)

        if card is None:
            stability = self._init_stability(rating)
            difficulty = self._init_difficulty(rating)
            retrievability = 1.0
            reps = 1
            lapses = 1 if rating == 1 else 0

            card = ReviewCard(
                student_id=student_id,
                knowledge_id=knowledge_id,
                course_name=course_name,
                knowledge_title=knowledge_title,
                difficulty=difficulty,
                stability=stability,
                retrievability=retrievability,
                reps=reps,
                lapses=lapses,
                last_review=now,
                next_review=now,
                created_at=now,
                updated_at=now,
            )
            db.add(card)
            await db.flush()

            interval = self._next_interval(stability)
            card.next_review = now + timedelta(days=interval)
            card.retrievability = self._retrievability(0, stability)
            card.updated_at = now
        else:
            elapsed_days = (
                (now - card.last_review).total_seconds() / 86400
                if card.last_review
                else 0
            )
            r = self._retrievability(elapsed_days, card.stability)

            new_difficulty = self._next_difficulty(card.difficulty, rating)

            if rating == 1:
                new_stability = self._next_stability_fail(
                    new_difficulty, card.stability, r
                )
                card.lapses += 1
            else:
                new_stability = self._next_stability_success(
                    new_difficulty, card.stability, r
                )

            new_stability = max(new_stability, 0.1)

            interval = self._next_interval(new_stability)

            card.difficulty = new_difficulty
            card.stability = new_stability
            card.retrievability = self._retrievability(0, new_stability)
            card.reps += 1
            card.last_review = now
            card.next_review = now + timedelta(days=interval)
            card.course_name = course_name or card.course_name
            card.knowledge_title = knowledge_title or card.knowledge_title
            card.updated_at = now

        await db.flush()
        await db.refresh(card)

        return {
            "id": card.id,
            "knowledge_id": card.knowledge_id,
            "difficulty": round(card.difficulty, 2),
            "stability": round(card.stability, 2),
            "retrievability": round(card.retrievability, 4),
            "reps": card.reps,
            "lapses": card.lapses,
            "next_review": card.next_review.isoformat() if card.next_review else None,
            "interval_days": self._next_interval(card.stability),
        }

    async def get_due_reviews(
        self, db: AsyncSession, student_id: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(ReviewCard)
            .where(
                and_(
                    ReviewCard.student_id == student_id,
                    ReviewCard.next_review <= now,
                )
            )
            .order_by(ReviewCard.next_review)
            .limit(limit)
        )
        cards = result.scalars().all()

        due_list = []
        for card in cards:
            elapsed_days = (
                (now - card.last_review).total_seconds() / 86400
                if card.last_review
                else 0
            )
            r = self._retrievability(elapsed_days, card.stability)
            due_list.append(
                {
                    "id": card.id,
                    "knowledge_id": card.knowledge_id,
                    "course_name": card.course_name,
                    "knowledge_title": card.knowledge_title,
                    "difficulty": round(card.difficulty, 2),
                    "stability": round(card.stability, 2),
                    "retrievability": round(r, 4),
                    "reps": card.reps,
                    "lapses": card.lapses,
                    "last_review": (
                        card.last_review.isoformat() if card.last_review else None
                    ),
                    "next_review": (
                        card.next_review.isoformat() if card.next_review else None
                    ),
                }
            )
        return due_list

    async def get_next_review_date(
        self, db: AsyncSession, student_id: str, knowledge_id: int
    ) -> Optional[str]:
        result = await db.execute(
            select(ReviewCard).where(
                and_(
                    ReviewCard.student_id == student_id,
                    ReviewCard.knowledge_id == knowledge_id,
                )
            )
        )
        card = result.scalar_one_or_none()
        if card is None:
            return None
        return card.next_review.isoformat() if card.next_review else None

    async def get_memory_stats(
        self, db: AsyncSession, student_id: str
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)

        total_result = await db.execute(
            select(func.count(ReviewCard.id)).where(
                ReviewCard.student_id == student_id
            )
        )
        total_cards = total_result.scalar() or 0

        due_result = await db.execute(
            select(func.count(ReviewCard.id)).where(
                and_(
                    ReviewCard.student_id == student_id,
                    ReviewCard.next_review <= now,
                )
            )
        )
        due_count = due_result.scalar() or 0

        avg_stability_result = await db.execute(
            select(func.avg(ReviewCard.stability)).where(
                ReviewCard.student_id == student_id
            )
        )
        avg_stability = avg_stability_result.scalar() or 0

        avg_difficulty_result = await db.execute(
            select(func.avg(ReviewCard.difficulty)).where(
                ReviewCard.student_id == student_id
            )
        )
        avg_difficulty = avg_difficulty_result.scalar() or 0

        total_reps_result = await db.execute(
            select(func.sum(ReviewCard.reps)).where(
                ReviewCard.student_id == student_id
            )
        )
        total_reps = total_reps_result.scalar() or 0

        total_lapses_result = await db.execute(
            select(func.sum(ReviewCard.lapses)).where(
                ReviewCard.student_id == student_id
            )
        )
        total_lapses = total_lapses_result.scalar() or 0

        course_result = await db.execute(
            select(
                ReviewCard.course_name,
                func.count(ReviewCard.id).label("count"),
                func.avg(ReviewCard.stability).label("avg_stability"),
            )
            .where(ReviewCard.student_id == student_id)
            .group_by(ReviewCard.course_name)
        )
        by_course = [
            {
                "course_name": row.course_name,
                "count": row.count,
                "avg_stability": round(row.avg_stability, 2) if row.avg_stability else 0,
            }
            for row in course_result.all()
        ]

        all_cards_result = await db.execute(
            select(ReviewCard).where(ReviewCard.student_id == student_id)
        )
        all_cards = all_cards_result.scalars().all()

        retrievabilities = []
        for card in all_cards:
            elapsed_days = (
                (now - card.last_review).total_seconds() / 86400
                if card.last_review
                else 0
            )
            r = self._retrievability(elapsed_days, card.stability)
            retrievabilities.append(r)

        avg_retrievability = (
            sum(retrievabilities) / len(retrievabilities) if retrievabilities else 0
        )

        mastered = sum(1 for r in retrievabilities if r >= self.request_retention)
        learning = sum(
            1 for r in retrievabilities if 0.6 <= r < self.request_retention
        )
        weak = sum(1 for r in retrievabilities if r < 0.6)

        return {
            "total_cards": total_cards,
            "due_count": due_count,
            "avg_stability": round(avg_stability, 2),
            "avg_difficulty": round(avg_difficulty, 2),
            "avg_retrievability": round(avg_retrievability, 4),
            "total_reps": total_reps,
            "total_lapses": total_lapses,
            "mastered": mastered,
            "learning": learning,
            "weak": weak,
            "by_course": by_course,
        }


srs_service = SRSService()
