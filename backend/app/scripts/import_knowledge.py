import re
import sys
import asyncio
import logging
from typing import List, Dict, Any

from sqlalchemy import select, delete

from app.core.database import async_session_maker, init_db
from app.models.knowledge import KnowledgeEntry

logger = logging.getLogger(__name__)

CHAPTER_MAP = {
    "第一章": "操作系统引论",
    "第二章": "处理器管理",
    "第三章": "存储器管理",
    "第四章": "设备管理",
    "第五章": "文件管理",
}


def parse_knowledge_base(filepath: str) -> List[Dict[str, Any]]:
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.split("\n")
    entries = []

    current_chapter = ""
    current_chapter_num = ""
    current_section = ""
    content_buffer: List[str] = []
    in_exercises = False
    in_exams = False

    def flush_entry():
        nonlocal content_buffer, current_chapter, current_section

        text = "\n".join(content_buffer).strip()
        content_buffer = []

        if not text or len(text) < 10:
            return

        poem_pattern = re.compile(r"尘劳迥脱事非常.*?怎得梅花扑鼻香。", re.DOTALL)
        text = poem_pattern.sub("", text).strip()

        if not text or len(text) < 10:
            return

        content_type = "theory"
        if in_exams:
            content_type = "exam"
        elif in_exercises:
            content_type = "exercise"

        difficulty = 2
        if in_exams:
            difficulty = 4
        elif in_exercises:
            difficulty = 3
        elif any(kw in text for kw in ["算法", "实现", "机制", "策略", "调度", "置换", "分配", "同步", "互斥"]):
            difficulty = 3
        elif any(kw in text for kw in ["比较", "分析", "设计", "优化", "区别"]):
            difficulty = 4

        keywords = extract_keywords(text)

        title = current_section
        if not title:
            first_line = text.split("\n")[0].strip()
            if first_line and len(first_line) < 80:
                title = first_line

        entries.append({
            "course_name": "操作系统",
            "chapter": current_chapter,
            "section": current_section,
            "page_number": 0,
            "title": title,
            "content": text,
            "content_type": content_type,
            "keywords": ",".join(keywords),
            "difficulty": difficulty,
            "source": "计算机操作系统(慕课版)",
        })

    chapter_pattern = re.compile(r"^#\s*第([一二三四五六七八九十]+)章\s+(.+)$")
    section_pattern = re.compile(r"^##\s+(.+)$")
    subsection_pattern = re.compile(r"^###\s+(.+)$")
    numbered_section = re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s+(.+)$")

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("---"):
            continue

        ch_match = chapter_pattern.match(stripped)
        if ch_match:
            flush_entry()
            ch_num = f"第{ch_match.group(1)}章"
            current_chapter_num = ch_match.group(1)
            current_chapter = CHAPTER_MAP.get(ch_num, ch_match.group(2))
            current_section = ""
            in_exercises = False
            in_exams = False
            continue

        sec_match = section_pattern.match(stripped)
        if sec_match:
            flush_entry()
            sec_title = sec_match.group(1)
            if "习题" in sec_title:
                in_exercises = True
                in_exams = False
                current_section = sec_title
            elif "真题" in sec_title or "考研" in sec_title:
                in_exercises = False
                in_exams = True
                current_section = sec_title
            else:
                current_section = sec_title
            continue

        subsec_match = subsection_pattern.match(stripped)
        if subsec_match:
            flush_entry()
            current_section = subsec_match.group(1)
            continue

        num_match = numbered_section.match(stripped)
        if num_match:
            flush_entry()
            current_section = stripped
            continue

        content_buffer.append(stripped)

    flush_entry()
    return entries


def extract_keywords(text: str) -> List[str]:
    os_keywords = [
        "操作系统", "进程", "线程", "调度", "死锁", "同步", "互斥",
        "内存", "虚拟内存", "分页", "分段", "页面置换", "缓冲",
        "文件系统", "索引", "目录", "磁盘", "I/O", "中断",
        "系统调用", "内核态", "用户态", "上下文切换", "进程控制块",
        "信号量", "管程", "生产者消费者", "读者写者", "银行家算法",
        "LRU", "FIFO", "OPT", "SJF", "轮转", "优先级",
        "设备管理", "SPOOLing", "DMA", "通道", "总线",
        "作业调度", "进程调度", "中级调度", "就绪队列", "阻塞",
        "分时系统", "实时系统", "批处理", "多道程序",
        "逻辑地址", "物理地址", "地址转换", "快表", "TLB",
        "抖动", "工作集", "缺页中断", "写时复制",
        "inode", "FAT", "NTFS", "EXT", "硬链接", "软链接",
        "RAID", "磁盘调度", "SCAN", "C-SCAN",
        "管道", "消息队列", "共享内存", "套接字",
        "并发", "并行", "异步", "原子操作", "临界区",
        "PV操作", "前趋图", "进程图", "资源分配图",
        "覆盖", "交换", "紧缩", "伙伴系统", "slab",
        "虚拟文件系统", "VFS", "文件控制块", "FCB",
        "位示图", "空闲链表", "成组链接",
        "处理器", "寄存器", "高速缓存", "主存", "辅存",
        "特权指令", "非特权指令", "程序状态字", "PSW",
        "PCB", "FCB", "TCB",
    ]
    found = []
    for kw in os_keywords:
        if kw in text and kw not in found:
            found.append(kw)
        if len(found) >= 8:
            break
    return found


async def import_knowledge(filepath: str):
    await init_db()

    logger.info("开始解析知识库文件...")
    entries = parse_knowledge_base(filepath)
    logger.info(f"解析完成，共 {len(entries)} 条知识条目")

    async with async_session_maker() as db:
        result = await db.execute(
            select(KnowledgeEntry).where(KnowledgeEntry.course_name == "操作系统").limit(1)
        )
        existing = result.scalar_one_or_none()
        if existing:
            logger.info("知识库已存在，先清除旧数据...")
            await db.execute(delete(KnowledgeEntry).where(KnowledgeEntry.course_name == "操作系统"))
            await db.commit()

        batch_size = 50
        for i in range(0, len(entries), batch_size):
            batch = entries[i:i + batch_size]
            for entry_data in batch:
                entry = KnowledgeEntry(**entry_data)
                db.add(entry)
            await db.commit()
            logger.info(f"已导入 {min(i + batch_size, len(entries))}/{len(entries)} 条")

    logger.info("知识库导入完成！")

    try:
        from app.services.vector_service import get_vector_service
        vs = get_vector_service()
        await vs.index_knowledge_entries(entries)
        logger.info("向量索引构建完成！")
    except Exception as e:
        logger.warning(f"向量索引构建失败（不影响基本功能）: {e}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    filepath = sys.argv[1] if len(sys.argv) > 1 else r"e:\Zhixue\操作系统课程知识库_精简版.md"
    asyncio.run(import_knowledge(filepath))
