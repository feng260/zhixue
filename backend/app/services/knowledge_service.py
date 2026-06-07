import logging
from typing import Dict, Any, List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.models.knowledge import KnowledgeEntry

logger = logging.getLogger(__name__)

COURSE_KEYWORDS: Dict[str, List[str]] = {
    "操作系统": ["操作系统", "进程", "线程", "死锁", "内存管理", "分页", "分段", "调度", "同步", "互斥", "信号量", "管程", "虚拟内存", "页面置换", "磁盘调度", "文件系统", "OS"],
    "数据库": ["数据库", "SQL", "关系", "范式", "事务", "ACID", "索引", "查询优化", "ER图", "触发器", "存储过程", "视图", "连接查询", "数据库设计", "DB"],
    "计算机组成原理": ["计算机组成", "CPU", "指令集", "流水线", "缓存", "Cache", "总线", "寻址", "ALU", "寄存器", "中断", "DMA", "RISC", "CISC", "浮点数", "补码"],
    "计算机网络基础": ["计算机网络", "TCP", "UDP", "IP", "HTTP", "DNS", "路由", "交换", "OSI", "三次握手", "四次挥手", "拥塞控制", "子网掩码", "MAC地址", "ARP", "网络层", "传输层", "应用层"],
}


def detect_course(message: str) -> Optional[str]:
    message_lower = message.lower()
    scores: Dict[str, int] = {}
    for course, keywords in COURSE_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw.lower() in message_lower)
        scores[course] = score
    if not scores:
        return None
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


async def search_knowledge_db(
    query: str,
    course_name: Optional[str] = None,
    chapter: Optional[str] = None,
    n_results: int = 5,
) -> List[Dict[str, Any]]:
    results = []

    try:
        from app.services.vector_service import get_vector_service
        vs = get_vector_service()
        vector_results = await vs.search(
            query=query,
            course_name=course_name,
            chapter=chapter,
            n_results=n_results,
        )
        if vector_results:
            return vector_results
    except Exception as e:
        logger.warning(f"向量搜索失败，回退到关键词搜索: {e}")

    try:
        async with async_session_maker() as db:
            q = select(KnowledgeEntry).where(KnowledgeEntry.is_active == True)

            if course_name:
                q = q.where(KnowledgeEntry.course_name == course_name)
            if chapter:
                q = q.where(KnowledgeEntry.chapter == chapter)

            keywords = query.replace("，", " ").replace("？", " ").replace("？", " ").split()
            if keywords:
                conditions = []
                for kw in keywords[:3]:
                    if len(kw) >= 2:
                        conditions.append(KnowledgeEntry.content.contains(kw))
                if conditions:
                    from sqlalchemy import or_
                    q = q.where(or_(*conditions))

            q = q.order_by(KnowledgeEntry.chapter, KnowledgeEntry.id).limit(n_results)
            result = await db.execute(q)
            entries = result.scalars().all()

            for entry in entries:
                results.append({
                    "content": entry.content[:2000],
                    "metadata": {
                        "course_name": entry.course_name,
                        "chapter": entry.chapter,
                        "section": entry.section,
                        "content_type": entry.content_type,
                        "difficulty": str(entry.difficulty),
                    },
                    "relevance": 1.0,
                    "entry_id": entry.id,
                })
    except Exception as e:
        logger.warning(f"知识库搜索失败: {e}")

    return results


def format_knowledge_context(results: List[Dict[str, Any]], max_length: int = 3000) -> str:
    if not results:
        return ""

    context_parts = []
    total_len = 0

    for i, r in enumerate(results):
        content = r.get("content", "")
        meta = r.get("metadata", {})
        chapter = meta.get("chapter", "")
        section = meta.get("section", "")

        header = f"【{chapter}"
        if section:
            header += f" - {section}"
        header += "】"

        part = f"{header}\n{content}\n"
        if total_len + len(part) > max_length:
            break
        context_parts.append(part)
        total_len += len(part)

    if not context_parts:
        return ""

    return "以下是从知识库中检索到的相关内容，请参考这些内容回答学生的问题：\n\n" + "\n---\n".join(context_parts)
