# 智学平台 - AI工具使用说明

## 1 AI Coding工具使用说明

### 1.1 Claude Code

**工具概述**：Claude Code是Anthropic推出的AI编程助手，支持代码生成、重构、调试、测试等多种软件工程任务。

**使用场景**：

| 场景 | 使用方式 | 项目中的实际应用 |
|------|----------|------------------|
| 代码生成 | 描述需求，生成完整功能代码 | 生成智能体类、服务类、API路由等核心代码 |
| 代码重构 | 提供现有代码，要求优化 | 优化RAG检索逻辑、协作链流程 |
| Bug调试 | 提供错误信息和上下文 | 排查LLM调用失败、ChromaDB连接异常等问题 |
| 测试编写 | 描述测试需求，生成测试用例 | 为BKT知识追踪、CAT自适应测试等算法编写单元测试 |
| 文档生成 | 基于代码生成文档 | 生成API文档、系统开发说明书 |

**使用方式**：

1. 在项目根目录启动Claude Code终端
2. 通过自然语言描述任务需求
3. Claude Code自动分析项目上下文，生成或修改代码
4. 开发者审查并确认变更

**在项目中的具体使用记录**：

- 使用Claude Code生成5个智能体的基础框架代码（ProfileAgent、ContentGenerationAgent、PathPlanningAgent、TutoringAgent、EvaluationAgent）
- 使用Claude Code实现MultiAgentOrchestrator协调器的LangGraph状态图编排
- 使用Claude Code编写CollaborationChain协作链的4种协作模式
- 使用Claude Code实现RAGService的混合检索（向量+BM25+LLM重排序）
- 使用Claude Code实现ContentSafetyService的三层防幻觉机制
- 使用Claude Code实现FSRS间隔复习算法
- 使用Claude Code实现BKT知识追踪和CAT自适应测试算法
- 使用Claude Code生成前端页面组件和交互逻辑

---

## 2 科大讯飞工具使用说明

### 2.1 讯飞语音合成（TTS）

**工具概述**：科大讯飞语音合成（Text-to-Speech）服务，将文本内容转换为自然流畅的语音输出。本系统集成讯飞TTS为听觉型学习者提供语音辅导功能。

**使用场景**：

| 场景 | 说明 |
|------|------|
| 辅导回答语音化 | 将辅导智能体的文字回答转为语音，供听觉型学习者使用 |
| 概念讲解语音 | 将概念解释转为语音，支持离线收听 |
| 学习提醒语音 | 将学习提醒、复习通知转为语音推送 |

**集成方式**：WebSocket API

**技术实现**：

1. **鉴权方式**：HMAC-SHA256签名

```python
# 鉴权流程
def _create_auth_url(self):
    url = "wss://tts-api.xfyun.cn/v2/tts"
    timestamp = str(int(time.time()))
    signature_origin = f"host: ws-api.xfyun.cn\ndate: {timestamp}\nGET /v2/tts HTTP/1.1"
    signature = hmac_sha256(self.api_secret, signature_origin)
    authorization = base64.b64encode(f"api_key=\"{self.api_key}\", algorithm=\"hmac-sha256\", headers=\"host date request-line\", signature=\"{signature}\"")
    return f"{url}?authorization={authorization}&date={timestamp}&host=ws-api.xfyun.cn"
```

2. **WebSocket通信流程**：

```
客户端                          讯飞TTS服务器
  │                                │
  ├── 建立WebSocket连接 ──────────→│
  │                                │
  ├── 发送JSON请求帧 ─────────────→│
  │   {                            │
  │     "header": {...},           │
  │     "parameter": {             │
  │       "auf": "audio/L16;rate=16000",
  │       "aue": "raw",           │
  │       "voice_name": "xiaoyan", │
  │       "speed": 50,             │
  │       "volume": 50,            │
  │       "pitch": 50              │
  │     },                         │
  │     "payload": {               │
  │       "text": base64(text)     │
  │     }                          │
  │   }                            │
  │                                │
  │←── 返回PCM音频帧（多帧）───────│
  │                                │
  │←── 返回结束标志 ───────────────│
  │                                │
  ├── 关闭连接 ──────────────────→│
```

3. **音频处理**：

```python
# PCM → WAV 转换
def _pcm_to_wav(pcm_data, sample_rate=16000):
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)
    return wav_buffer.getvalue()
```

4. **降级策略**：

- TTS未启用（XFYUN_TTS_ENABLED=False）→ 不调用TTS，仅返回文字
- 凭证未配置 → 日志警告，返回文字
- WebSocket连接失败 → 捕获异常，返回文字
- 合成超时 → 5秒超时限制，超时返回文字

**配置项**：

| 配置项 | 说明 | 示例值 |
|--------|------|--------|
| XFYUN_TTS_ENABLED | 是否启用TTS | True/False |
| XFYUN_APP_ID | 讯飞应用ID | 从讯飞开放平台获取 |
| XFYUN_API_KEY | 讯飞API Key | 从讯飞开放平台获取 |
| XFYUN_API_SECRET | 讯飞API Secret | 从讯飞开放平台获取 |

**获取凭证**：

1. 访问[科大讯飞开放平台](https://www.xfyun.cn/)注册账号
2. 创建应用，选择"语音合成"服务
3. 获取APPID、API Key、API Secret
4. 每日免费额度：500次调用

---

## 3 火山引擎工具使用说明

### 3.1 Seedance视频生成

**工具概述**：火山引擎Seedance是字节跳动推出的AI视频生成服务，支持根据文本提示词生成高质量视频。本系统集成Seedance将教学视频脚本转换为实际教学视频。

**使用场景**：

| 场景 | 说明 |
|------|------|
| 教学视频生成 | 将内容生成智能体产出的教学视频脚本转为视频 |
| 概念动画生成 | 将抽象概念（如进程调度、内存分配）转为可视化动画 |
| 知识点讲解视频 | 根据知识点描述生成讲解视频 |

**集成方式**：HTTP API（火山引擎AIGC服务）

**技术实现**：

1. **API鉴权**：火山引擎AK/SK签名

```python
# 请求签名
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {self.access_key}",
}
```

2. **视频生成流程**：

```
教学视频脚本（JSON）
  │
  ▼
_script_to_prompt(): 提取场景描述、画面内容、旁白
  │
  ▼
提交生成任务:
  POST https://visual.volcengineapi.com/2024-12-01/v1/aigc/video_generation/submit
  Request Body:
  {
    "req_key": "high_aes",
    "prompt": "教育动画：展示进程调度的过程...",
    "model_version": "seedance-01",
    "duration": 5,
    "aspect_ratio": "16:9"
  }
  Response:
  {
    "code": 10000,
    "data": {
      "task_id": "xxx"
    }
  }
  │
  ▼
轮询任务结果（最多3次，间隔5秒）:
  POST https://visual.volcengineapi.com/2024-12-01/v1/aigc/video_generation/query
  Request Body:
  {
    "req_key": "high_aes",
    "task_id": "xxx"
  }
  Response:
  {
    "code": 10000,
    "data": {
      "status": "succeeded",
      "video_url": "https://...",
      "duration": 5.0
    }
  }
```

3. **脚本转提示词逻辑**：

```python
def _script_to_prompt(self, script_data):
    """将教学视频脚本转换为Seedance视频生成提示词"""
    scenes = script_data.get("scenes", [])
    prompt_parts = []
    for scene in scenes:
        visual = scene.get("visual_description", "")
        narration = scene.get("narration", "")
        if visual:
            prompt_parts.append(f"画面：{visual}")
        if narration:
            prompt_parts.append(f"旁白：{narration}")
    return f"教育动画：{'；'.join(prompt_parts)}"
```

4. **降级策略**：

| 条件 | 处理方式 |
|------|----------|
| VIDEO_GENERATION_ENABLED=False | 返回脚本本身，附带提示"视频生成功能未启用" |
| AK/SK未配置 | 返回脚本本身，日志警告 |
| API提交失败 | 返回脚本 + 错误原因 |
| 轮询超时（3次未完成） | 返回task_id + "视频生成中，请稍后查询" |
| 生成失败 | 返回脚本 + 失败原因 |

**配置项**：

| 配置项 | 说明 | 示例值 |
|--------|------|--------|
| VIDEO_GENERATION_ENABLED | 是否启用视频生成 | True/False |
| VOLCENGINE_ACCESS_KEY | 火山引擎AK | 从火山引擎控制台获取 |
| VOLCENGINE_SECRET_KEY | 火山引擎SK | 从火山引擎控制台获取 |

**获取凭证**：

1. 访问[火山引擎控制台](https://console.volcengine.com/)注册账号
2. 开通"视觉智能"服务
3. 创建API访问密钥（AK/SK）
4. 按量计费，具体价格参考火山引擎官网

---

## 4 开源组件清单

### 4.1 后端开源组件

| 组件名称 | 版本 | 来源 | 协议 | 用途 |
|----------|------|------|------|------|
| FastAPI | ≥0.110.0 | https://github.com/fastapi/fastapi | MIT License | Web框架，提供异步API服务 |
| Uvicorn | ≥0.29.0 | https://github.com/encode/uvicorn | BSD-3-Clause | ASGI服务器，运行FastAPI应用 |
| Pydantic | ≥2.7.0 | https://github.com/pydantic/pydantic | MIT License | 数据验证与序列化 |
| pydantic-settings | ≥2.2.0 | https://github.com/pydantic/pydantic-settings | MIT License | 环境变量与配置管理 |
| LangGraph | ≥0.1.0 | https://github.com/langchain-ai/langgraph | MIT License | 多智能体状态图编排框架 |
| LangChain | ≥0.1.16 | https://github.com/langchain-ai/langchain | MIT License | LLM应用开发框架 |
| langchain-openai | ≥0.1.7 | https://github.com/langchain-ai/langchain | MIT License | OpenAI/兼容API集成 |
| langchain-community | ≥0.2.0 | https://github.com/langchain-ai/langchain | MIT License | 社区集成（文档加载器等） |
| ChromaDB | ≥0.5.0 | https://github.com/chroma-core/chroma | Apache-2.0 | 向量数据库，存储与检索Embedding |
| SQLAlchemy | ≥2.0.30 | https://github.com/sqlalchemy/sqlalchemy | MIT License | ORM框架，关系数据库操作 |
| aiosqlite | ≥0.20.0 | https://github.com/omnilib/aiosqlite | MIT License | SQLite异步驱动 |
| httpx | ≥0.27.0 | https://github.com/encode/httpx | BSD-3-Clause | 异步HTTP客户端 |
| sse-starlette | ≥1.8.0 | https://github.com/sysid/sse-starlette | BSD-3-Clause | SSE流式响应支持 |
| python-multipart | ≥0.0.9 | https://github.com/andrew-d/python-multipart | Apache-2.0 | 文件上传处理 |
| Markdown | ≥3.6 | https://github.com/Python-Markdown/markdown | BSD-3-Clause | Markdown解析与转换 |
| Pillow | ≥10.3.0 | https://github.com/python-pillow/Pillow | HPND | 图像处理 |
| ReportLab | ≥4.1.0 | https://www.reportlab.com/ | BSD-3-Clause | PDF生成 |
| python-pptx | ≥0.6.23 | https://github.com/scanny/python-pptx | MIT License | PPT文件生成 |
| MoviePy | ≥1.0.3 | https://github.com/Zulko/moviepy | MIT License | 视频编辑处理 |
| python-jose | ≥3.3.0 | https://github.com/mpdavis/python-jose | MIT License | JWT Token生成与验证 |
| Passlib | ≥1.7.4 | https://github.com/passlib/passlib | BSD-3-Clause | 密码哈希（bcrypt） |
| email-validator | ≥2.1.0 | https://github.com/JoshData/python-email-validator | Unlicense | 邮箱格式验证 |
| websockets | ≥12.0 | https://github.com/python-websockets/websockets | BSD-3-Clause | WebSocket客户端（讯飞TTS） |
| rank-bm25 | ≥0.2.2 | https://github.com/dorianbrown/rank_bm25 | MIT License | BM25文本检索算法 |

### 4.2 前端开源组件

| 组件名称 | 版本 | 来源 | 协议 | 用途 |
|----------|------|------|------|------|
| Next.js | ^14.2.3 | https://github.com/vercel/next.js | MIT License | React全栈框架 |
| React | ^18.3.1 | https://github.com/facebook/react | MIT License | UI构建库 |
| React DOM | ^18.3.1 | https://github.com/facebook/react | MIT License | React DOM渲染 |
| ReactFlow | ^11.11.4 | https://github.com/xyflow/xyflow | MIT License | 图可视化（知识图谱/学习路径） |
| react-markdown | ^9.0.1 | https://github.com/remarkjs/react-markdown | MIT License | Markdown渲染 |
| remark-gfm | ^4.0.0 | https://github.com/remarkjs/remark-gfm | MIT License | GitHub风格Markdown支持 |
| rehype-highlight | ^7.0.0 | https://github.com/rehypejs/rehype-highlight | MIT License | 代码语法高亮 |
| Zustand | ^4.5.2 | https://github.com/pmndrs/zustand | MIT License | 轻量级状态管理 |
| Radix UI (Avatar) | ^1.0.4 | https://github.com/radix-ui/primitives | MIT License | 头像组件 |
| Radix UI (Dialog) | ^1.0.5 | https://github.com/radix-ui/primitives | MIT License | 对话框组件 |
| Radix UI (Dropdown) | ^2.0.6 | https://github.com/radix-ui/primitives | MIT License | 下拉菜单组件 |
| Radix UI (Progress) | ^1.0.3 | https://github.com/radix-ui/primitives | MIT License | 进度条组件 |
| Radix UI (Tabs) | ^1.0.4 | https://github.com/radix-ui/primitives | MIT License | 标签页组件 |
| Lucide React | ^0.378.0 | https://github.com/lucide-icons/lucide | ISC License | 图标库 |
| Tailwind CSS | ^3.4.3 | https://github.com/tailwindlabs/tailwindcss | MIT License | 原子化CSS框架 |
| tailwindcss-animate | ^1.0.7 | https://github.com/jamiebuilds/tailwindcss-animate | MIT License | Tailwind动画插件 |
| class-variance-authority | ^0.7.0 | https://github.com/joe-bell/cva | Apache-2.0 | 组件变体样式管理 |
| clsx | ^2.1.1 | https://github.com/lukeed/clsx | MIT License | 条件类名工具 |
| tailwind-merge | ^2.3.0 | https://github.com/dcastil/tailwind-merge | MIT License | Tailwind类名合并 |
| framer-motion | ^11.0.0 | https://github.com/motiondivision/motion | MIT License | React动画库 |
| TypeScript | ^5.4.5 | https://github.com/microsoft/TypeScript | Apache-2.0 | 类型安全的JavaScript超集 |
| PostCSS | ^8.4.38 | https://github.com/postcss/postcss | MIT License | CSS处理工具 |
| Autoprefixer | ^10.4.19 | https://github.com/postcss/autoprefixer | MIT License | CSS自动添加浏览器前缀 |

### 4.3 AI模型与API服务

| 服务 | 提供方 | 用途 | 协议/条款 |
|------|--------|------|-----------|
| OpenAI API / DeepSeek API | OpenAI / 深度求索 | LLM推理（对话、生成、分类） | 商业API服务条款 |
| BAAI/bge-large-zh-v1 | 北京智源人工智能研究院 | 中文语义向量Embedding | MIT |
| 科大讯飞TTS | 科大讯飞 | 语音合成 | 商业API服务条款 |
| 火山引擎Seedance | 字节跳动 | AI视频生成 | 商业API服务条款 |

### 4.4 知识库数据

| 数据 | 来源 | 协议 | 用途 |
|------|------|------|------|
| CS408知识库 | 自行整理 | 项目自有 | 数据结构、计算机组成原理、操作系统、计算机网络四门课程知识点 |
