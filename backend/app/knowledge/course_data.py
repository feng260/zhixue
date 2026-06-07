COURSE_KNOWLEDGE = {
    "数据库": {
        "course_name": "数据库",
        "description": "数据库系统是计算机科学的核心课程，涵盖数据模型、关系代数、SQL语言、数据库设计、事务管理、查询优化等核心内容",
        "chapters": [
            {
                "title": "第一章 数据库系统概论",
                "description": "介绍数据库基本概念、数据模型、数据库系统结构和组成",
                "key_concepts": ["数据与信息", "数据库管理系统(DBMS)", "数据模型", "三层模式结构", "数据独立性"],
                "difficulty": 1,
            },
            {
                "title": "第二章 关系模型与关系代数",
                "description": "讲解关系数据模型的基本概念、关系代数和关系演算",
                "key_concepts": ["关系模式", "码与超码", "关系代数运算", "选择、投影、连接", "除运算"],
                "difficulty": 2,
            },
            {
                "title": "第三章 SQL语言",
                "description": "深入学习结构化查询语言，包括数据定义、数据查询、数据更新和视图",
                "key_concepts": ["DDL与DML", "SELECT查询", "连接查询", "嵌套子查询", "聚合函数与分组", "视图"],
                "difficulty": 2,
            },
            {
                "title": "第四章 数据库设计与规范化",
                "description": "学习数据库设计方法和关系数据库规范化理论",
                "key_concepts": ["ER模型", "函数依赖", "1NF/2NF/3NF/BCNF", "模式分解", "无损连接"],
                "difficulty": 3,
            },
            {
                "title": "第五章 事务管理与并发控制",
                "description": "理解事务的ACID特性、并发控制机制和故障恢复技术",
                "key_concepts": ["ACID特性", "封锁协议", "两段锁协议", "死锁检测与预防", "时间戳协议"],
                "difficulty": 4,
            },
            {
                "title": "第六章 索引与查询优化",
                "description": "学习索引结构、查询处理和查询优化技术",
                "key_concepts": ["B+树索引", "哈希索引", "查询执行计划", "代价估算", "查询重写"],
                "difficulty": 4,
            },
            {
                "title": "第七章 NoSQL与新型数据库",
                "description": "了解非关系型数据库的特点和应用场景",
                "key_concepts": ["键值存储", "文档数据库", "列族数据库", "图数据库", "CAP理论"],
                "difficulty": 3,
            },
            {
                "title": "第八章 数据库安全与完整性",
                "description": "学习数据库的安全性控制和完整性约束",
                "key_concepts": ["访问控制", "授权与回收", "审计", "实体完整性", "参照完整性"],
                "difficulty": 3,
            },
        ],
        "learning_objectives": [
            "掌握关系数据库的基本理论和设计方法",
            "熟练使用SQL语言进行数据操作",
            "理解事务管理和并发控制的核心原理",
            "能够进行数据库系统的性能优化",
        ],
        "prerequisite_knowledge": ["数据结构基础", "操作系统基础", "离散数学"],
    },
    "计算机组成原理": {
        "course_name": "计算机组成原理",
        "description": "计算机组成原理是理解计算机硬件系统工作原理的基础课程，涵盖数据表示、运算器、存储器、控制器、输入输出系统等核心内容",
        "chapters": [
            {
                "title": "第一章 计算机系统概论",
                "description": "介绍计算机系统的基本组成、层次结构和性能指标",
                "key_concepts": ["冯·诺依曼结构", "哈佛结构", "计算机性能指标", "CPI与MIPS", "Amdahl定律"],
                "difficulty": 1,
            },
            {
                "title": "第二章 数据的表示与运算",
                "description": "学习计算机中数值和非数值数据的表示方法和基本运算",
                "key_concepts": ["原码、反码、补码", "IEEE 754浮点数", "定点运算", "ALU设计", "移位运算"],
                "difficulty": 2,
            },
            {
                "title": "第三章 指令系统",
                "description": "理解指令格式、寻址方式和指令集设计原理",
                "key_concepts": ["指令格式", "寻址方式", "CISC与RISC", "RISC-V基础", "MIPS指令集"],
                "difficulty": 3,
            },
            {
                "title": "第四章 中央处理器(CPU)",
                "description": "深入学习CPU的数据通路、控制器设计和流水线技术",
                "key_concepts": ["数据通路", "硬布线控制器", "微程序控制器", "流水线技术", "数据冒险与控制冒险"],
                "difficulty": 4,
            },
            {
                "title": "第五章 存储系统",
                "description": "学习存储器的层次结构、Cache和虚拟存储器",
                "key_concepts": ["存储层次", "Cache映射方式", "替换算法", "虚拟存储器", "页表与TLB"],
                "difficulty": 4,
            },
            {
                "title": "第六章 总线与I/O系统",
                "description": "理解总线结构、I/O接口和中断系统",
                "key_concepts": ["总线仲裁", "PCIe总线", "程序查询方式", "中断机制", "DMA方式"],
                "difficulty": 3,
            },
            {
                "title": "第七章 并行处理与多核技术",
                "description": "了解并行处理的基本概念和多核处理器架构",
                "key_concepts": ["SIMD与MIMD", "多核架构", "缓存一致性", "线程级并行", "超线程技术"],
                "difficulty": 4,
            },
        ],
        "learning_objectives": [
            "理解计算机硬件系统的工作原理和层次结构",
            "掌握数据在计算机中的表示和运算方法",
            "能够分析CPU的数据通路和流水线性能",
            "理解存储系统的层次化设计",
        ],
        "prerequisite_knowledge": ["数字逻辑电路", "汇编语言基础", "C语言编程"],
    },
    "操作系统": {
        "course_name": "操作系统",
        "description": "操作系统是管理计算机硬件与软件资源的核心系统软件，本课程涵盖进程管理、内存管理、文件系统和I/O管理等核心内容",
        "chapters": [
            {
                "title": "第一章 操作系统概述",
                "description": "介绍操作系统的定义、功能、分类和发展历史",
                "key_concepts": ["操作系统定义", "内核态与用户态", "系统调用", "微内核与宏内核", "虚拟机"],
                "difficulty": 1,
            },
            {
                "title": "第二章 进程管理",
                "description": "学习进程的概念、状态转换、进程调度和进程通信",
                "key_concepts": ["进程控制块(PCB)", "进程状态转换", "上下文切换", "进程调度算法", "fork与exec"],
                "difficulty": 3,
            },
            {
                "title": "第三章 线程与并发",
                "description": "理解线程模型、多线程编程和并发控制",
                "key_concepts": ["用户级线程与内核级线程", "线程池", "竞态条件", "临界区", "锁与信号量"],
                "difficulty": 4,
            },
            {
                "title": "第四章 进程同步与死锁",
                "description": "深入学习进程同步机制和死锁的预防与处理",
                "key_concepts": ["信号量机制", "管程", "生产者消费者问题", "死锁必要条件", "银行家算法"],
                "difficulty": 5,
            },
            {
                "title": "第五章 内存管理",
                "description": "学习内存分配、分页、分段和虚拟内存管理",
                "key_concepts": ["连续分配", "分页管理", "分段管理", "页面置换算法", "工作集模型"],
                "difficulty": 4,
            },
            {
                "title": "第六章 文件系统",
                "description": "理解文件系统的组织结构、实现原理和保护机制",
                "key_concepts": ["文件目录结构", "i节点", "文件分配方式", "空闲空间管理", "日志文件系统"],
                "difficulty": 3,
            },
            {
                "title": "第七章 I/O系统与磁盘管理",
                "description": "学习I/O硬件原理、软件层次和磁盘调度算法",
                "key_concepts": ["I/O控制方式", "设备驱动程序", "缓冲技术", "磁盘调度算法", "RAID技术"],
                "difficulty": 3,
            },
            {
                "title": "第八章 操作系统安全",
                "description": "了解操作系统的安全机制和防护技术",
                "key_concepts": ["访问控制列表", "能力表", "认证机制", "沙箱隔离", "安全内核"],
                "difficulty": 3,
            },
        ],
        "learning_objectives": [
            "深入理解操作系统的核心概念和设计原理",
            "掌握进程调度和内存管理的关键算法",
            "能够分析并发程序的正确性和性能",
            "理解文件系统的实现机制",
        ],
        "prerequisite_knowledge": ["计算机组成原理", "数据结构", "C语言编程"],
    },
    "计算机网络基础": {
        "course_name": "计算机网络基础",
        "description": "计算机网络是计算机科学的重要分支，本课程按照TCP/IP五层模型，系统讲解计算机网络的基本原理和协议",
        "chapters": [
            {
                "title": "第一章 计算机网络概述",
                "description": "介绍计算机网络的基本概念、分类和性能指标",
                "key_concepts": ["计算机网络定义", "电路交换与分组交换", "OSI参考模型", "TCP/IP模型", "时延与吞吐量"],
                "difficulty": 1,
            },
            {
                "title": "第二章 应用层",
                "description": "学习应用层协议的原理和实现",
                "key_concepts": ["HTTP/HTTPS协议", "DNS域名系统", "FTP文件传输", "SMTP/电子邮件", "WebSocket"],
                "difficulty": 2,
            },
            {
                "title": "第三章 运输层",
                "description": "深入理解TCP和UDP协议的原理和机制",
                "key_concepts": ["UDP协议", "TCP可靠传输", "流量控制", "拥塞控制", "三次握手与四次挥手"],
                "difficulty": 4,
            },
            {
                "title": "第四章 网络层",
                "description": "学习IP协议、路由算法和网络互联技术",
                "key_concepts": ["IPv4与IPv6", "子网划分", "路由算法", "RIP与OSPF", "BGP协议"],
                "difficulty": 4,
            },
            {
                "title": "第五章 数据链路层",
                "description": "理解数据链路层的功能、差错控制和介质访问控制",
                "key_concepts": ["帧定界", "CRC校验", "CSMA/CD", "MAC地址", "交换机原理"],
                "difficulty": 3,
            },
            {
                "title": "第六章 物理层",
                "description": "了解物理层的基本概念和传输介质",
                "key_concepts": ["信道容量", "奈奎斯特定理", "香农定理", "编码与调制", "传输介质"],
                "difficulty": 2,
            },
            {
                "title": "第七章 网络安全",
                "description": "学习网络安全的基本原理和常用技术",
                "key_concepts": ["对称加密与非对称加密", "数字签名", "防火墙", "入侵检测", "SSL/TLS"],
                "difficulty": 3,
            },
            {
                "title": "第八章 无线网络与移动网络",
                "description": "了解无线网络的原理和移动通信技术",
                "key_concepts": ["WiFi(IEEE 802.11)", "CSMA/CA", "移动IP", "蓝牙技术", "5G网络"],
                "difficulty": 3,
            },
        ],
        "learning_objectives": [
            "掌握计算机网络的分层体系结构和各层协议",
            "理解TCP/IP协议族的核心工作原理",
            "能够分析网络通信过程中的各种问题",
            "了解网络安全的基本防护技术",
        ],
        "prerequisite_knowledge": ["计算机组成原理", "操作系统基础", "C语言编程"],
    },
}

RESOURCE_TYPE_META = {
    "course_doc": {"name": "课程讲解文档", "icon": "book-open", "color": "blue"},
    "mindmap": {"name": "思维导图", "icon": "git-branch", "color": "purple"},
    "exercises": {"name": "练习题", "icon": "file-text", "color": "green"},
    "reading_material": {"name": "拓展阅读", "icon": "bookmark", "color": "yellow"},
    "teaching_video_script": {"name": "教学视频脚本", "icon": "video", "color": "red"},
    "code_practice": {"name": "代码实操案例", "icon": "code", "color": "orange"},
    "ppt_outline": {"name": "PPT大纲", "icon": "presentation", "color": "indigo"},
}

COGNITIVE_STYLE_META = {
    "visual": {"name": "视觉型", "description": "偏好图表、图像、视频等视觉化学习材料"},
    "auditory": {"name": "听觉型", "description": "偏好讲座、讨论、音频等听觉化学习方式"},
    "reading": {"name": "阅读型", "description": "偏好文本、笔记、文献等文字阅读学习"},
    "kinesthetic": {"name": "实践型", "description": "偏好动手操作、实验、编程等实践学习"},
}

LEARNING_PACE_META = {
    "slow": {"name": "稳健型", "description": "需要更多时间来理解和巩固知识"},
    "moderate": {"name": "标准型", "description": "按照常规进度进行学习"},
    "fast": {"name": "快速型", "description": "能够快速吸收新知识并推进学习进度"},
}