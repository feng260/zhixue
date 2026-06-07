"""
CS408知识库导入脚本
将 e:/Zhixue/408 目录下的4门课程知识库导入到数据库和向量索引中
"""

import os
import re
import sys
import asyncio
import logging
from typing import List, Dict, Any

from sqlalchemy import select, delete, func

from app.core.database import async_session_maker, init_db
from app.models.knowledge import KnowledgeEntry

logger = logging.getLogger(__name__)

# ─── 课程目录映射 ────────────────────────────────────────────────────────────────

COURSE_DIRS = {
    "数据结构": "数据结构",
    "计算机组成原理": "计算机组成原理",
    "操作系统": "操作系统",
    "计算机网络": "计算机网络",
}

BASE_DIR = r"e:\Zhixue\408"

# ─── 各课程关键词表 ──────────────────────────────────────────────────────────────

COURSE_KEYWORDS = {
    "数据结构": [
        "线性表", "链表", "栈", "队列", "树", "二叉树", "图", "排序", "查找",
        "数组", "顺序表", "单链表", "双向链表", "循环链表", "哈希表", "散列表",
        "二叉搜索树", "AVL树", "红黑树", "B树", "B+树", "堆", "优先队列",
        "深度优先", "广度优先", "DFS", "BFS", "最短路径", "最小生成树",
        "拓扑排序", "关键路径", "折半查找", "冒泡排序", "快速排序", "归并排序",
        "插入排序", "选择排序", "希尔排序", "基数排序", "计数排序",
        "时间复杂度", "空间复杂度", "稳定性", "完全二叉树", "满二叉树",
        "前序遍历", "中序遍历", "后序遍历", "层序遍历", "线索二叉树",
        "邻接矩阵", "邻接表", "最短路径", "Dijkstra", "Floyd", "Prim", "Kruskal",
        "哈夫曼树", "并查集", "跳表", "字典树", "Trie",
    ],
    "计算机组成原理": [
        "CPU", "ALU", "寄存器", "指令系统", "流水线", "Cache", "缓存",
        "总线", "寻址", "中断", "DMA", "RISC", "CISC", "浮点数", "补码",
        "原码", "反码", "移码", "溢出", "存储器", "主存", "辅存",
        "虚拟存储器", "段页式", "TLB", "页表", "内存映射",
        "指令流水线", "数据通路", "控制器", "微程序", "硬布线",
        "指令周期", "机器周期", "时钟周期", "吞吐率", "加速比",
        "数据冒险", "控制冒险", "结构冒险", "转发", "旁路",
        "IO方式", "程序查询", "程序中断", "通道", "SPOOLing",
        "SRAM", "DRAM", "ROM", "EPROM", "Flash",
        "字长", "寻址方式", "立即寻址", "直接寻址", "间接寻址",
        "MAR", "MDR", "IR", "PC", "PSW", "CU",
    ],
    "操作系统": [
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
        "PCB", "FCB", "TCB",
    ],
    "计算机网络": [
        "OSI", "TCP", "UDP", "IP", "HTTP", "DNS", "FTP", "SMTP",
        "路由", "交换", "三次握手", "四次挥手", "拥塞控制", "流量控制",
        "子网掩码", "MAC地址", "ARP", "ICMP", "DHCP", "NAT",
        "数据链路层", "网络层", "传输层", "应用层", "物理层",
        "以太网", "CSMA/CD", "令牌环", "VLAN", "STP",
        "IP地址", "子网划分", "CIDR", "VLSM", "路由聚合",
        "RIP", "OSPF", "BGP", "自治系统", "路由协议",
        "可靠传输", "滑动窗口", "序号", "确认", "重传",
        "慢开始", "拥塞避免", "快重传", "快恢复",
        "分组交换", "电路交换", "报文交换", "数据报", "虚电路",
        "曼彻斯特编码", "NRZ", "差分曼彻斯特", "奈奎斯特", "香农",
        "CRC", "海明码", "奇偶校验", "帧", "MTU",
        "套接字", "端口", "Socket", "URL", "MIME",
    ],
}

# ─── 难度推断关键词 ──────────────────────────────────────────────────────────────

DIFFICULTY_KEYWORDS = {
    5: ["真题", "考研", "综合", "设计", "优化", "对比分析"],
    4: ["比较", "分析", "区别", "联系", "算法实现", "机制", "策略"],
    3: ["实现", "调度", "置换", "分配", "同步", "互斥", "转换", "映射"],
    2: ["概念", "定义", "分类", "特点", "组成", "基本"],
    1: ["概述", "简介", "入门", "基础"],
}


def infer_difficulty(text: str, section_title: str) -> int:
    combined = section_title + text[:200]
    for diff, keywords in sorted(DIFFICULTY_KEYWORDS.items(), reverse=True):
        if any(kw in combined for kw in keywords):
            return diff
    return 3


def extract_keywords(text: str, course_name: str) -> List[str]:
    keywords = COURSE_KEYWORDS.get(course_name, [])
    found = []
    for kw in keywords:
        if kw in text and kw not in found:
            found.append(kw)
        if len(found) >= 8:
            break
    return found


# ─── 解析单个知识库文件 ──────────────────────────────────────────────────────────

def parse_knowledge_file(filepath: str, course_name: str) -> List[Dict[str, Any]]:
    """解析一个408知识库Markdown文件，返回知识条目列表"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # 从文件名提取章节名: 数据结构-线性表.md → 线性表
    filename = os.path.basename(filepath)
    chapter_from_file = filename.replace(".md", "").split("-", 1)[-1] if "-" in filename else filename

    lines = content.split("\n")
    entries = []

    current_chapter = chapter_from_file
    current_section = ""
    content_buffer: List[str] = []
    in_exercises = False
    in_exams = False

    def flush_entry():
        nonlocal content_buffer, current_section

        text = "\n".join(content_buffer).strip()
        content_buffer = []

        if not text or len(text) < 20:
            return

        content_type = "theory"
        if in_exams:
            content_type = "exam"
        elif in_exercises:
            content_type = "exercise"

        difficulty = infer_difficulty(text, current_section)
        if in_exams:
            difficulty = max(difficulty, 4)
        elif in_exercises:
            difficulty = max(difficulty, 3)

        keywords = extract_keywords(text, course_name)

        title = current_section
        if not title:
            first_line = text.split("\n")[0].strip()
            # 去掉Markdown标记
            first_line = re.sub(r'^#+\s*', '', first_line)
            if first_line and len(first_line) < 80:
                title = first_line

        entries.append({
            "course_name": course_name,
            "chapter": current_chapter,
            "section": current_section,
            "page_number": 0,
            "title": title,
            "content": text,
            "content_type": content_type,
            "keywords": ",".join(keywords),
            "difficulty": difficulty,
            "source": "CS408考研知识库",
        })

    # 标题匹配模式
    h1_pattern = re.compile(r'^#\s+(.+)$')
    h2_pattern = re.compile(r'^##\s+(.+)$')
    h3_pattern = re.compile(r'^###\s+(.+)$')

    for line in lines:
        stripped = line.strip()

        # 跳过分割线
        if stripped == "---":
            continue

        # 一级标题 - 更新章节名
        h1_match = h1_pattern.match(stripped)
        if h1_match:
            flush_entry()
            h1_text = h1_match.group(1)
            # 格式: "科目 - 章节名" 或 "科目-章节名"
            if " - " in h1_text:
                parts = h1_text.split(" - ", 1)
                current_chapter = parts[1].strip()
            elif "-" in h1_text:
                parts = h1_text.split("-", 1)
                current_chapter = parts[1].strip()
            else:
                current_chapter = h1_text
            current_section = ""
            in_exercises = False
            in_exams = False
            continue

        # 二级标题 - 大知识点
        h2_match = h2_pattern.match(stripped)
        if h2_match:
            flush_entry()
            sec_title = h2_match.group(1)
            if "习题" in sec_title or "练习" in sec_title:
                in_exercises = True
                in_exams = False
            elif "真题" in sec_title or "考研" in sec_title or "考点" in sec_title:
                in_exercises = False
                in_exams = True
            else:
                in_exercises = False
                in_exams = False
            current_section = sec_title
            continue

        # 三级标题 - 子知识点
        h3_match = h3_pattern.match(stripped)
        if h3_match:
            flush_entry()
            current_section = h3_match.group(1)
            continue

        content_buffer.append(stripped)

    flush_entry()
    return entries


# ─── 导入所有课程 ─────────────────────────────────────────────────────────────────

async def import_408_knowledge(base_dir: str = BASE_DIR):
    await init_db()

    all_entries: List[Dict[str, Any]] = []
    course_stats: Dict[str, int] = {}

    for course_name, dir_name in COURSE_DIRS.items():
        course_dir = os.path.join(base_dir, dir_name)
        if not os.path.isdir(course_dir):
            logger.warning(f"课程目录不存在: {course_dir}")
            continue

        logger.info(f"📂 解析课程: {course_name}")
        course_entries = []

        # 遍历目录下所有.md文件
        md_files = sorted([
            f for f in os.listdir(course_dir)
            if f.endswith(".md") and not f.startswith("CS408")
        ])

        for md_file in md_files:
            filepath = os.path.join(course_dir, md_file)
            logger.info(f"  📄 解析文件: {md_file}")
            entries = parse_knowledge_file(filepath, course_name)
            course_entries.extend(entries)
            logger.info(f"     → {len(entries)} 条知识条目")

        all_entries.extend(course_entries)
        course_stats[course_name] = len(course_entries)
        logger.info(f"  ✅ {course_name}: 共 {len(course_entries)} 条")

    logger.info(f"\n📊 解析汇总: 共 {len(all_entries)} 条知识条目")
    for name, count in course_stats.items():
        logger.info(f"  {name}: {count} 条")

    if not all_entries:
        logger.error("未解析到任何知识条目，退出")
        return

    # 写入数据库
    async with async_session_maker() as db:
        for course_name in COURSE_DIRS:
            # 清除旧数据
            result = await db.execute(
                select(func.count()).where(KnowledgeEntry.course_name == course_name)
            )
            old_count = result.scalar() or 0
            if old_count > 0:
                logger.info(f"🗑️  清除 {course_name} 旧数据: {old_count} 条")
                await db.execute(delete(KnowledgeEntry).where(KnowledgeEntry.course_name == course_name))
                await db.commit()

        # 批量写入
        batch_size = 50
        course_entries = [e for e in all_entries]
        for i in range(0, len(course_entries), batch_size):
            batch = course_entries[i:i + batch_size]
            for entry_data in batch:
                entry = KnowledgeEntry(**entry_data)
                db.add(entry)
            await db.commit()
            done = min(i + batch_size, len(course_entries))
            logger.info(f"💾 已导入 {done}/{len(course_entries)} 条")

    logger.info("✅ 数据库导入完成！")

    # 构建向量索引
    try:
        from app.services.vector_service import get_vector_service
        vs = get_vector_service()

        # 清除旧向量数据
        for course_name in COURSE_DIRS:
            try:
                vs.collection.delete(where={"course_name": course_name})
                logger.info(f"🗑️  清除 {course_name} 旧向量数据")
            except Exception:
                pass

        await vs.index_knowledge_entries(all_entries)
        logger.info("✅ 向量索引构建完成！")
    except Exception as e:
        logger.warning(f"⚠️  向量索引构建失败（不影响基本功能）: {e}")

    # 验证
    async with async_session_maker() as db:
        for course_name in COURSE_DIRS:
            result = await db.execute(
                select(func.count()).where(KnowledgeEntry.course_name == course_name)
            )
            count = result.scalar() or 0
            logger.info(f"✅ 验证 {course_name}: {count} 条")

    logger.info("\n🎉 CS408知识库导入全部完成！")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    base = sys.argv[1] if len(sys.argv) > 1 else BASE_DIR
    asyncio.run(import_408_knowledge(base))
