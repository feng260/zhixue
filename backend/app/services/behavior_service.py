import asyncio
import logging
import threading
from collections import defaultdict
from datetime import datetime, timedelta, timezone, date
from typing import Dict, List, Optional

from pydantic import BaseModel

logger = logging.getLogger(__name__)

MAX_EVENTS_PER_STUDENT = 10000
PERSIST_INTERVAL_SECONDS = 30
SESSION_GAP_MINUTES = 15

EVENT_ACTIVITY_WEIGHTS: Dict[str, float] = {
    "CHAT_SEND": 1.0,
    "TUTORING_ASK": 1.0,
    "QUIZ_START": 1.0,
    "QUIZ_COMPLETE": 1.0,
    "RESOURCE_VIEW": 0.8,
    "PAGE_VIEW": 0.7,
    "HEARTBEAT": 0.5,
}

STUDY_EVENT_TYPES = frozenset({
    "CHAT_SEND", "QUIZ_START", "QUIZ_COMPLETE",
    "RESOURCE_VIEW", "TUTORING_ASK", "PAGE_VIEW", "HEARTBEAT",
})


class BehaviorEvent(BaseModel):
    event_type: str
    student_id: str
    data: dict = {}
    timestamp: datetime


class BehaviorTracker:
    def __init__(self, max_events_per_student: int = MAX_EVENTS_PER_STUDENT):
        self._events: Dict[str, List[BehaviorEvent]] = defaultdict(list)
        self._max_events = max_events_per_student
        self._lock = threading.Lock()
        self._pending_persist: List[BehaviorEvent] = []
        self._persist_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._persist_thread = threading.Thread(
            target=self._persist_worker,
            name="behavior-persist-worker",
            daemon=True,
        )
        self._persist_thread.start()
        logger.info("BehaviorTracker 初始化完成，后台刷盘线程已启动")

    def _persist_worker(self):
        while not self._stop_event.is_set():
            self._stop_event.wait(timeout=PERSIST_INTERVAL_SECONDS)
            if self._stop_event.is_set():
                break
            try:
                self._do_persist()
            except Exception as e:
                logger.error("后台刷盘异常: %s", e)

    def _do_persist(self):
        pending = self.drain_pending()
        if not pending:
            return
        try:
            asyncio.run(self._async_persist(pending))
        except RuntimeError as e:
            if "asyncio.run() cannot be called from a running event loop" in str(e):
                logger.warning("无法在已有事件循环中调用 asyncio.run()，跳过本次刷盘")
            else:
                logger.error("后台刷盘 asyncio.run 异常: %s", e)
        except Exception as e:
            logger.error("后台刷盘持久化异常: %s", e)

    async def _async_persist(self, pending: List[BehaviorEvent]):
        from app.core.database import async_session_maker
        from app.models.behavior import BehaviorEventModel

        async with async_session_maker() as session:
            count = 0
            for event in pending:
                db_event = BehaviorEventModel(
                    student_id=event.student_id,
                    event_type=event.event_type,
                    data=event.data,
                )
                session.add(db_event)
                count += 1
            try:
                await session.commit()
                logger.info("后台刷盘持久化 %d 条行为事件到数据库", count)
            except Exception as e:
                logger.error("后台刷盘提交失败: %s", e)
                await session.rollback()

    def shutdown(self):
        logger.info("BehaviorTracker 正在关闭...")
        self._stop_event.set()
        try:
            self._do_persist()
        except Exception as e:
            logger.error("关闭时最终刷盘异常: %s", e)
        self._persist_thread.join(timeout=10)
        logger.info("BehaviorTracker 已关闭")

    def track_event(self, student_id: str, event_type: str, data: dict = None) -> BehaviorEvent:
        event = BehaviorEvent(
            event_type=event_type,
            student_id=student_id,
            data=data or {},
            timestamp=datetime.now(timezone.utc),
        )
        with self._lock:
            self._events[student_id].append(event)
            if len(self._events[student_id]) > self._max_events:
                self._events[student_id] = self._events[student_id][-self._max_events:]
        with self._persist_lock:
            self._pending_persist.append(event)

        # 检查学习行为模式，必要时触发推荐更新
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._check_and_trigger_recommendation(student_id, event_type))
        except RuntimeError:
            # 没有运行中的事件循环，无法触发异步推荐检查
            pass

        return event

    async def get_learning_stats(self, student_id: str) -> dict:
        """获取学生学习统计数据，包含近期正确率、知识点统计和最近学习主题"""
        with self._lock:
            events = list(self._events.get(student_id, []))

        if not events:
            return {
                "recent_accuracy": 1.0,
                "topic_stats": [],
                "recent_topics": [],
            }

        # 计算各知识点的正确率统计
        topic_scores: Dict[str, List[float]] = defaultdict(list)
        recent_topics_set: list = []
        seen_topics = set()

        quiz_events = [e for e in events if e.event_type == "QUIZ_COMPLETE"]
        for e in quiz_events:
            topic = e.data.get("topic") or e.data.get("course_name") or "综合"
            score = e.data.get("score")
            if score is not None:
                try:
                    topic_scores[topic].append(float(score))
                except (ValueError, TypeError):
                    pass

        # 构建知识点统计列表
        topic_stats = []
        total_score = 0.0
        total_count = 0
        for topic, scores in topic_scores.items():
            avg = sum(scores) / len(scores) if scores else 0.0
            # 将百分制分数归一化为 0~1 的正确率
            accuracy = min(avg / 100.0, 1.0) if avg > 1 else min(avg, 1.0)
            topic_stats.append({
                "topic": topic,
                "accuracy": accuracy,
                "quiz_count": len(scores),
            })
            total_score += sum(s for s in scores)
            total_count += len(scores)

        # 计算近期整体正确率
        recent_accuracy = 1.0
        if total_count > 0:
            avg_score = total_score / total_count
            recent_accuracy = min(avg_score / 100.0, 1.0) if avg_score > 1 else min(avg_score, 1.0)

        # 获取最近学习的知识点（按事件时间倒序）
        sorted_events = sorted(events, key=lambda e: e.timestamp, reverse=True)
        for e in sorted_events:
            topic = e.data.get("topic") or e.data.get("course_name")
            if topic and topic not in seen_topics:
                recent_topics_set.append(topic)
                seen_topics.add(topic)

        return {
            "recent_accuracy": recent_accuracy,
            "topic_stats": topic_stats,
            "recent_topics": recent_topics_set,
        }

    async def _check_and_trigger_recommendation(self, student_id: str, event_type: str):
        """检查学习行为模式，必要时触发推荐更新"""
        if event_type in ("QUIZ_COMPLETE", "RESOURCE_VIEW", "TUTORING_ASK"):
            stats = await self.get_learning_stats(student_id)
            recent_accuracy = stats.get("recent_accuracy", 1.0)
            if recent_accuracy < 0.6:
                logger.info(f"学生 {student_id} 近期正确率偏低({recent_accuracy:.0%})，触发推荐更新")
                # 标记需要更新推荐
                await self._mark_recommendation_stale(student_id, reason="low_accuracy")

    async def _mark_recommendation_stale(self, student_id: str, reason: str = ""):
        """标记学生推荐需要更新"""
        # 使用缓存标记，下次请求推荐时会重新生成
        cache_key = f"recommendation_stale:{student_id}"
        try:
            from app.services.cache_service import cache_service
            cache_service.set_cached_response(cache_key, {"reason": reason, "timestamp": datetime.now().isoformat()})
        except Exception as e:
            logger.warning(f"标记推荐过期失败: {e}")

    async def get_low_accuracy_topics(self, student_id: str, threshold: float = 0.6) -> List[str]:
        """获取学生正确率偏低的知识点"""
        stats = await self.get_learning_stats(student_id)
        low_accuracy = []
        for topic_stat in stats.get("topic_stats", []):
            if topic_stat.get("accuracy", 1.0) < threshold:
                low_accuracy.append(topic_stat.get("topic", ""))
        return [t for t in low_accuracy if t]

    async def get_recent_topics(self, student_id: str, limit: int = 10) -> List[str]:
        """获取学生最近学习的知识点"""
        stats = await self.get_learning_stats(student_id)
        return stats.get("recent_topics", [])[:limit]

    def track_heartbeat(self, student_id: str, data: dict = None) -> BehaviorEvent:
        heartbeat_data = data or {}
        heartbeat_data.setdefault("source", "frontend")
        return self.track_event(student_id, "HEARTBEAT", heartbeat_data)

    def get_student_events(
        self,
        student_id: str,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[BehaviorEvent]:
        with self._lock:
            events = list(self._events.get(student_id, []))
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        events.sort(key=lambda e: e.timestamp, reverse=True)
        return events[:limit]

    def get_student_stats(self, student_id: str) -> dict:
        with self._lock:
            events = list(self._events.get(student_id, []))

        if not events:
            return {
                "total_study_time": 0,
                "questions_asked": 0,
                "quizzes_taken": 0,
                "resources_viewed": 0,
                "learning_streak": 0,
                "last_active": None,
                "activity_by_hour": {},
                "activity_by_day": {},
            }

        events.sort(key=lambda e: e.timestamp)

        questions_asked = sum(1 for e in events if e.event_type == "TUTORING_ASK")
        quizzes_taken = sum(1 for e in events if e.event_type == "QUIZ_COMPLETE")
        resources_viewed = sum(1 for e in events if e.event_type == "RESOURCE_VIEW")

        study_events = [
            e for e in events
            if e.event_type in STUDY_EVENT_TYPES
        ]
        total_study_minutes = self._calculate_study_time(study_events)

        active_dates = set()
        for e in events:
            active_dates.add(e.timestamp.date())
        learning_streak = 0
        if active_dates:
            today = date.today()
            check_date = today
            while check_date in active_dates:
                learning_streak += 1
                check_date -= timedelta(days=1)

        last_active = events[-1].timestamp

        activity_by_hour: Dict[str, int] = {}
        for e in events:
            hour = e.timestamp.hour
            activity_by_hour[str(hour)] = activity_by_hour.get(str(hour), 0) + 1

        activity_by_day: Dict[str, int] = {}
        today = date.today()
        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            activity_by_day[d.isoformat()] = 0
        for e in events:
            d = e.timestamp.date()
            key = d.isoformat()
            if key in activity_by_day:
                activity_by_day[key] += 1

        return {
            "total_study_time": round(total_study_minutes),
            "questions_asked": questions_asked,
            "quizzes_taken": quizzes_taken,
            "resources_viewed": resources_viewed,
            "learning_streak": learning_streak,
            "last_active": last_active,
            "activity_by_hour": activity_by_hour,
            "activity_by_day": activity_by_day,
        }

    def _calculate_study_time(self, study_events: List[BehaviorEvent]) -> float:
        if not study_events:
            return 0
        if len(study_events) == 1:
            weight = EVENT_ACTIVITY_WEIGHTS.get(study_events[0].event_type, 0.5)
            return weight

        total_study_minutes = 0.0
        session_start = study_events[0].timestamp
        last_event = study_events[0].timestamp
        session_events = [study_events[0]]

        for e in study_events[1:]:
            gap = (e.timestamp - last_event).total_seconds()
            if gap < SESSION_GAP_MINUTES * 60:
                last_event = e.timestamp
                session_events.append(e)
            else:
                session_minutes = self._calc_session_minutes(
                    session_start, last_event, session_events
                )
                total_study_minutes += max(session_minutes, 1)
                session_start = e.timestamp
                last_event = e.timestamp
                session_events = [e]

        session_minutes = self._calc_session_minutes(
            session_start, last_event, session_events
        )
        total_study_minutes += max(session_minutes, 1)
        return total_study_minutes

    def _calc_session_minutes(
        self,
        session_start: datetime,
        session_end: datetime,
        session_events: List[BehaviorEvent],
    ) -> float:
        raw_minutes = (session_end - session_start).total_seconds() / 60
        if raw_minutes < 1:
            raw_minutes = 1
        if not session_events:
            return raw_minutes
        avg_weight = sum(
            EVENT_ACTIVITY_WEIGHTS.get(e.event_type, 0.5)
            for e in session_events
        ) / len(session_events)
        return raw_minutes * avg_weight

    def drain_pending(self) -> List[BehaviorEvent]:
        with self._persist_lock:
            pending = list(self._pending_persist)
            self._pending_persist.clear()
            return pending

    def load_from_db_events(self, student_id: str, db_events: List[dict]) -> None:
        with self._lock:
            for evt_dict in db_events:
                ts = evt_dict.get("timestamp") or evt_dict.get("created_at")
                if isinstance(ts, str):
                    try:
                        ts = datetime.fromisoformat(ts)
                    except (ValueError, TypeError):
                        ts = datetime.now(timezone.utc)
                elif not isinstance(ts, datetime):
                    ts = datetime.now(timezone.utc)

                event = BehaviorEvent(
                    event_type=evt_dict.get("event_type", ""),
                    student_id=student_id,
                    data=evt_dict.get("data", {}),
                    timestamp=ts,
                )
                self._events[student_id].append(event)
            if len(self._events[student_id]) > self._max_events:
                self._events[student_id] = self._events[student_id][-self._max_events:]

    async def init_from_db(self, student_id: str, limit: int = 1000) -> int:
        db_events = await load_events_from_db(None, student_id, limit)
        if db_events:
            self.load_from_db_events(student_id, db_events)
        return len(db_events)


async def persist_pending_events(db_session) -> int:
    from app.models.behavior import BehaviorEventModel

    tracker = get_behavior_tracker()
    pending = tracker.drain_pending()
    if not pending:
        return 0

    count = 0
    for event in pending:
        db_event = BehaviorEventModel(
            student_id=event.student_id,
            event_type=event.event_type,
            data=event.data,
        )
        db_session.add(db_event)
        count += 1

    try:
        await db_session.commit()
        logger.info(f"持久化 {count} 条行为事件到数据库")
    except Exception as e:
        logger.error(f"持久化行为事件失败: {e}")
        await db_session.rollback()
        raise

    return count


async def load_events_from_db(db_session, student_id: str, limit: int = 1000) -> List[dict]:
    from sqlalchemy import select
    from app.models.behavior import BehaviorEventModel
    from app.core.database import async_session_maker

    if db_session is None:
        async with async_session_maker() as session:
            return await _query_events(session, student_id, limit)
    return await _query_events(db_session, student_id, limit)


async def _query_events(session, student_id: str, limit: int) -> List[dict]:
    from sqlalchemy import select
    from app.models.behavior import BehaviorEventModel

    result = await session.execute(
        select(BehaviorEventModel)
        .where(BehaviorEventModel.student_id == student_id)
        .order_by(BehaviorEventModel.created_at.desc())
        .limit(limit)
    )
    events = result.scalars().all()
    return [e.to_dict() for e in events]


def update_profile_from_behavior(
    student_id: str,
    profile: dict,
    db_session=None,
) -> dict:
    tracker = get_behavior_tracker()

    events = tracker.get_student_events(student_id, limit=MAX_EVENTS_PER_STUDENT)

    quiz_events = [e for e in events if e.event_type == "QUIZ_COMPLETE"]
    tutoring_events = [e for e in events if e.event_type == "TUTORING_ASK"]
    resource_events = [e for e in events if e.event_type == "RESOURCE_VIEW"]

    quizzes_taken = len(quiz_events)
    tutoring_questions = len(tutoring_events)
    resources_viewed = len(resource_events)

    quiz_scores = []
    for e in quiz_events:
        score = e.data.get("score")
        if score is not None:
            try:
                quiz_scores.append(float(score))
            except (ValueError, TypeError):
                pass
    avg_quiz_score = sum(quiz_scores) / len(quiz_scores) if quiz_scores else 0.0

    total_interactions = len(events)
    profile["total_interactions"] = total_interactions

    if quizzes_taken > 0:
        knowledge_level = dict(profile.get("knowledge_level", {}))

        for e in quiz_events:
            topic = e.data.get("topic") or e.data.get("course_name") or "综合"
            score = e.data.get("score")
            if score is not None:
                try:
                    score_val = float(score)
                except (ValueError, TypeError):
                    continue
                existing = knowledge_level.get(topic, 0)
                updated = round(existing * 0.4 + score_val * 0.6, 1)
                knowledge_level[topic] = min(updated, 100)

        if not knowledge_level and avg_quiz_score > 0:
            knowledge_level["综合"] = round(min(avg_quiz_score, 100), 1)

        profile["knowledge_level"] = knowledge_level

    profile["_behavior_stats"] = {
        "quizzes_taken": quizzes_taken,
        "quiz_avg_score": round(avg_quiz_score, 1),
        "tutoring_questions": tutoring_questions,
        "resources_viewed": resources_viewed,
    }

    logger.info(
        "Profile updated from behavior for student %s: "
        "quizzes=%d, avg_score=%.1f, tutoring=%d, resources=%d, total=%d",
        student_id, quizzes_taken, avg_quiz_score, tutoring_events,
        resources_viewed, total_interactions,
    )

    return profile


_tracker: Optional[BehaviorTracker] = None


def get_behavior_tracker() -> BehaviorTracker:
    global _tracker
    if _tracker is None:
        _tracker = BehaviorTracker()
    return _tracker


def shutdown_behavior_tracker():
    global _tracker
    if _tracker is not None:
        _tracker.shutdown()
        _tracker = None
