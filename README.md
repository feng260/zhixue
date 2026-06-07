# 智学平台 - 通用智能知识辅导系统

## 项目简介

智学平台是一个面向全体学生群体的综合性知识辅导系统，不局限于特定学科或年级段。系统基于多智能体架构构建，结合 RAG（检索增强生成）技术，支持用户上传各类知识库资源，通过智能分析处理后，针对上传内容相关问题提供准确、详细的辅导解答。平台对不同教育阶段、不同知识背景的学生群体均具有普适性和实用性。

## 核心功能

### 1. 知识库上传与管理
- 支持上传 TXT、MD、PDF、DOCX、CSV、JSON 等多种格式文件
- 智能解析与分块处理，自动将文档内容拆分为知识条目
- 自动向量化索引，支持语义检索
- 自定义课程名称、章节和来源信息
- 支持多课程、多学科知识库并行管理

### 2. 智能辅导
- 基于上传知识库内容提供精准辅导解答
- 支持多种提示模式（概念解释、示例演示、类比说明等）
- 实时流式响应，提升交互体验
- RAG 检索增强，确保回答基于知识库事实

### 3. 智能对话
- 与 AI 进行自然语言交互
- 支持上下文记忆和多轮对话
- 自动路由到合适的智能体处理请求

### 4. 学习画像
- 自动构建学生个人学习画像
- 分析认知风格、学习节奏、知识水平
- 可视化展示学习偏好和知识掌握度
- 动态跟踪学习行为，持续更新画像

### 5. 学习路径规划
- 根据学生画像生成个性化学习路径
- 可视化展示知识点依赖关系
- 支持路径调整和进度追踪

### 6. 知识评估
- 自动生成测验题目
- 实时评估答题结果
- 记录学习行为，更新画像数据

### 7. 知识图谱
- 展示课程知识体系结构
- 支持知识点关联浏览
- 动态展示已上传课程的知识体系

### 8. 学习资源
- 自动生成学习资源（文档、思维导图、练习题等）
- 支持资源浏览和下载
- 基于知识库内容生成

## 技术架构

### 后端架构

```
backend/
├── app/
│   ├── agents/           # 多智能体模块
│   │   ├── orchestrator.py      # 智能体协调器
│   │   ├── profile_agent.py     # 学习画像智能体
│   │   ├── content_agent.py     # 内容生成智能体
│   │   ├── path_agent.py        # 路径规划智能体
│   │   ├── tutoring_agent.py    # 智能辅导智能体
│   │   └── evaluation_agent.py  # 知识评估智能体
│   ├── api/              # API 路由
│   │   ├── auth.py              # 用户认证
│   │   ├── chat.py              # 对话接口
│   │   ├── profile.py           # 学习画像
│   │   ├── tutoring.py          # 智能辅导
│   │   ├── learning_path.py     # 学习路径
│   │   ├── evaluation.py        # 知识评估
│   │   ├── knowledge.py         # 知识库管理（含上传）
│   │   ├── resources.py         # 学习资源
│   │   └── behavior.py          # 行为追踪
│   ├── core/             # 核心模块
│   │   ├── config.py            # 配置管理
│   │   ├── database.py          # 数据库连接
│   │   ├── auth.py              # 认证逻辑
│   │   └── security.py          # 安全模块
│   ├── services/         # 服务层
│   │   ├── rag_service.py       # RAG 检索服务
│   │   ├── vector_service.py    # 向量存储服务
│   │   ├── behavior_service.py  # 行为分析服务
│   │   ├── generation_service.py # 内容生成服务
│   │   ├── knowledge_service.py # 知识库服务
│   │   ├── cache_service.py     # 缓存服务
│   │   └── safety_service.py    # 安全检测服务
│   ├── models/           # 数据模型
│   │   ├── user.py              # 用户模型
│   │   ├── student.py           # 学生模型
│   │   ├── chat.py              # 对话模型
│   │   ├── knowledge.py         # 知识模型
│   │   ├── learning_path.py     # 学习路径模型
│   │   └── resource.py          # 资源模型
│   └── knowledge/        # 知识库数据
│       └── course_data.py       # 课程数据
├── data/                 # 数据存储
│   ├── zhixue.db         # SQLite 数据库
│   ├── chroma/           # ChromaDB 向量存储
│   └── uploads/          # 用户上传文件
└── scripts/              # 导入脚本
    ├── import_408.py            # CS408 知识库导入
    └── import_knowledge.py      # 通用知识库导入
```

### 前端架构

```
frontend/
├── src/
│   ├── app/              # Next.js 页面
│   │   ├── layout.tsx          # 全局布局
│   │   ├── page.tsx            # 主页面
│   │   └── globals.css         # 全局样式
│   ├── components/       # React 组件
│   │   ├── AuthPage.tsx        # 登录/注册页面
│   │   ├── ChatView.tsx        # 对话视图
│   │   ├── ProfileView.tsx     # 学习画像视图
│   │   ├── TutoringView.tsx    # 智能辅导视图
│   │   ├── LearningPathView.tsx # 学习路径视图
│   │   ├── EvaluationView.tsx  # 知识评估视图
│   │   ├── KnowledgeView.tsx   # 知识库管理视图（含上传）
│   │   ├── KnowledgeGraphView.tsx # 知识图谱可视化
│   │   ├── ResourceView.tsx    # 资源视图
│   │   ├── DashboardView.tsx   # 仪表盘视图
│   │   ├── Sidebar.tsx         # 侧边栏导航
│   │   └── ui/                 # UI 基础组件
│   ├── lib/              # 工具库
│   │   ├── api.ts               # API 调用（含上传接口）
│   │   ├── auth.ts              # 认证工具
│   │   ├── behavior.ts          # 行为追踪
│   │   ├── constants.ts         # 常量定义
│   │   ├── store.ts             # Zustand 状态管理
│   │   └── utils.ts             # 工具函数
│   └── types/            # 类型定义
│       └── index.ts             # 全局类型
└── next.config.js        # Next.js 配置
```

## 技术栈

### 后端
- **框架**: FastAPI
- **多智能体**: LangGraph + LangChain
- **LLM**: OpenAI API (兼容 DeepSeek 等)
- **向量数据库**: ChromaDB
- **关系数据库**: SQLite + SQLAlchemy
- **认证**: JWT + python-jose
- **流式响应**: SSE (Server-Sent Events)
- **文件处理**: PyMuPDF (PDF)、python-docx (DOCX)

### 前端
- **框架**: Next.js 14
- **UI 库**: React 18
- **样式**: Tailwind CSS
- **状态管理**: Zustand
- **UI 组件**: Radix UI
- **图表**: ReactFlow
- **Markdown**: react-markdown + remark-gfm

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 18+
- npm 或 yarn

### 后端启动

```bash
cd backend

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，配置 OPENAI_API_KEY 等

# 启动服务
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 前端启动

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

### 访问应用

打开浏览器访问 `http://localhost:3000`

## 使用流程

1. **注册/登录** — 创建个人账号
2. **上传知识库** — 在"知识库"页面上传学习资料（支持多种格式）
3. **智能辅导** — 选择课程，针对知识点提问，获得基于知识库的精准解答
4. **知识评估** — 自动生成测验，检测掌握程度
5. **学习路径** — 生成个性化学习计划
6. **查看画像** — 了解自身学习状态和偏好

## API 文档

后端启动后，可访问以下地址查看 API 文档：

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 多智能体架构

系统采用 LangGraph 构建多智能体协作框架，包含以下智能体：

| 智能体 | 功能 |
|--------|------|
| Orchestrator | 协调器，负责路由用户请求到合适的智能体 |
| Profile Agent | 学习画像智能体，构建和更新学生画像 |
| Content Agent | 内容生成智能体，生成学习资源 |
| Path Agent | 路径规划智能体，规划个性化学习路径 |
| Tutoring Agent | 智能辅导智能体，提供知识点讲解 |
| Evaluation Agent | 知识评估智能体，生成测验和评估结果 |

## 数据流

1. 用户上传知识库 → 解析、分块、向量化存储
2. 用户发送请求 → Orchestrator 分析意图
3. Orchestrator 路由到对应智能体
4. 智能体调用 RAG 服务检索相关知识库内容
5. 智能体基于检索结果生成响应
6. 流式返回给前端展示
7. 行为追踪服务记录用户行为
8. 更新学生画像数据

## 配置说明

### 后端配置 (.env)

```env
# LLM 配置
OPENAI_API_KEY=your_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o

# 嵌入模型配置
EMBEDDING_API_KEY=your_embedding_key
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL=BAAI/bge-large-zh-v1

# 数据库配置
DATABASE_URL=sqlite+aiosqlite:///./data/zhixue.db
CHROMA_PERSIST_DIR=./data/chroma

# 上传配置
UPLOAD_DIR=./data/uploads
MAX_UPLOAD_SIZE_MB=50
ALLOWED_UPLOAD_EXTENSIONS=.txt,.md,.pdf,.docx,.csv,.json

# 安全配置
SECRET_KEY=your_secret_key
JWT_SECRET_KEY=your_jwt_secret
```

## 许可证

MIT License

## 贡献指南

欢迎提交 Issue 和 Pull Request！

## 联系方式

如有问题或建议，请通过 Issue 联系我们。
