# 智学平台 — 软件杯赛题全面评审与改进计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 基于软件杯赛题评分标准，对智学平台项目进行全面深度评审，识别所有扣分点和改进空间，制定可执行的改进计划

**Architecture:** 多智能体 + RAG + 知识追踪的教育个性化学习系统，后端 FastAPI/LangGraph，前端 Next.js/Tailwind

**Tech Stack:** Python 3.11+ / FastAPI / LangGraph / LangChain / ChromaDB / SQLite / Next.js 14 / Tailwind CSS / ReactFlow

---

# 第一部分：全面评分分析

## 一、创新价值与实用性（35%）— 当前得分：28/35

### 1.1 创新性分析（12/15）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 对话式画像构建 | 4 | 3.5 | 摒弃表单、LLM自动抽取特征，体验流畅；但画像更新逻辑偏模板化，缺乏基于学习行为的自适应演化 |
| 多智能体协作模式 | 4 | 3 | 有5个专业智能体+协调器，但并行执行后简单拼接，缺少智能体间信息传递和迭代优化闭环 |
| RAG+知识追踪融合 | 4 | 3 | RAG检索+BM25混合搜索+LLM重排序扎实，BKT知识追踪专业；但两者未深度联动（如知识追踪结果未反馈到RAG检索策略） |
| 防幻觉三层机制 | 4 | 2.5 | 语义相似度+字符串相似度+LLM自评思路先进，但仅"检测后警告"未"生成时约束"，实用性打折 |

### 1.2 实用性分析（10/12）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 痛点匹配度 | 4 | 3.5 | 资源繁杂无序→RAG检索精准匹配；集体讲授无法兼顾→个性化画像+路径规划，痛点抓得准 |
| 功能闭环度 | 4 | 3 | 画像→资源→路径→评估→辅导的闭环存在，但评估结果→自动调整路径→再生资源的自动化链路未完全打通 |
| 真实场景可用性 | 4 | 3.5 | CS408知识库覆盖4门核心课，功能可运行；但缺少真实学生使用数据和效果验证 |

### 1.3 技术融合创新（6/8）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 大模型技术融合 | 3 | 2.5 | LLM用于画像/资源/路径/辅导/评估全链路，但未融合赛题强调的多模态生成大模型（SeeDance等）和AI辅助编程工具 |
| 前沿AI工具应用 | 3 | 2 | 未集成SeeDance等多模态视频生成模型，视频仅生成脚本；未体现Claude Code等AI辅助编程工具的应用 |
| 技术组合创新 | 2 | 1.5 | LangGraph+RAG+BKT+SRS+CAT的组合有亮点，但各技术间联动不够深入 |

### 扣分关键原因：
1. **缺少真正的多模态视频/动画生成**（赛题核心要求）
2. **智能体间协作深度不足**（并行≠协作）
3. **未使用赛题指定的科大讯飞工具**

---

## 二、功能实现及技术要求（45%）— 当前得分：34/45

### 2.1 对话式学习画像自主构建（8/10）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 维度数量（≥6） | 2 | 2 | 9个维度，超过要求 |
| 自然语言对话构建 | 3 | 2.5 | LLM分析+启发式规则双路径，交互自然；但对话引导策略较固定 |
| 画像动态更新 | 3 | 2 | 支持update_profile，但"随学随新"的自动化程度不足，主要依赖显式调用 |
| 易错点偏好维度 | 2 | 1.5 | error_prone_areas仅在prompt中提及，未作为核心维度独立维护和可视化 |

**代码问题：**
- `_calculate_completeness` 将默认值视为"未填写"（如 cognitive_style="reading" 算未填），可能误判
- `_find_missing_dimensions` 同样将默认值排除，导致画像永远"不完整"
- 画像可视化雷达图维度（知识基础/学习能力/学习投入/目标清晰度/资源偏好匹配）与实际9维度不一致

### 2.2 多智能体协同的资源生成（9/12）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 多智能体架构设计 | 3 | 2.5 | LangGraph StateGraph + 意图路由，架构清晰；但工作流条件边有bug |
| 资源类型数量（≥5） | 2 | 2 | 7种资源类型，超过要求 |
| 智能体协作深度 | 4 | 2.5 | 并行执行+结果拼接，缺少信息传递和迭代优化 |
| 多模态资源质量 | 3 | 2 | 视频仅脚本、PPT仅大纲、思维导图仅Markdown文本，缺少真正的多模态输出 |

**代码问题：**
- `orchestrator.py` 中 `_should_stop` 方法：返回 `"profile_building"` 或 `END`，但条件边映射为 `{"profile_building": "content_generation", END: END}`，导致 `profile_building → content_generation` 的边永远不可达
- `_route_parallel` 中硬编码了智能体组合逻辑（如 tutoring_agent 总是附加 evaluation_agent），不够灵活
- `_fuse_results` 融合策略简单，各智能体输出截断到200字符

### 2.3 个性化学习路径规划和资源推送（7/10）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 路径规划个性化 | 3 | 2.5 | 基于画像+章节信息生成路径，有间隔复习节点；但路径调整主要依赖LLM |
| 资源精准推送 | 3 | 2 | 有推送列表生成，但推送策略简单，未与实时学习行为深度联动 |
| 动态调整能力 | 2 | 1.5 | 有auto_adjust_path_after_evaluation，但评估→调整→资源再生的自动化链路不完整 |
| 路径可视化 | 2 | 1 | 前端LearningPathView有时间线展示，但缺少依赖关系图和进度追踪的深度交互 |

### 2.4 智能辅导（加分项）（5/7）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 多模态答疑 | 3 | 2 | 文字解答完善，有图解描述和代码示例；但缺少真正的图解/短视频讲解 |
| 风格适配 | 2 | 1.5 | 根据认知风格调整prompt，但输出仍是文字为主 |
| 渐进式提示 | 2 | 1.5 | generate_hint实现了5级渐进提示，设计合理 |

### 2.5 学习效果评估（加分项）（5/6）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 多维度评估 | 2 | 1.5 | 5个评估维度（知识掌握/技能应用/学习效率/薄弱领域/进步趋势） |
| 动态调整 | 2 | 1.5 | 有recommend_adjustments，但与路径规划的联动不够自动化 |
| 知识追踪 | 2 | 2 | BKT模型实现专业，有热力图和预测功能；CAT自适应测试是加分项 |

---

## 三、配套文档的丰富度（10%）— 当前得分：6/10

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 系统开发说明书 | 3 | 1.5 | README结构完整但非正式开发文档，缺少详细的设计决策、技术选型论证 |
| 测试说明书 | 2 | 0.5 | TEST_REPORT.md存在但内容有限，缺少系统测试方案和测试用例 |
| 需求分析文档 | 2 | 1.5 | README中简要提及，但缺少独立的需求分析文档 |
| 开源标注/协议 | 1 | 1 | README有技术栈说明，但缺少开源组件的详细标注和协议说明 |
| AI Coding工具说明 | 1 | 0.5 | 赛题要求说明AI Coding工具使用情况，当前文档未提及 |
| 科大讯飞工具说明 | 1 | 0 | 赛题要求使用科大讯飞相关工具，当前未使用且未说明 |

---

## 四、演示视频、PPT效果（10%）— 当前得分：6/10（预估）

| 子项 | 满分 | 得分 | 评价 |
|------|------|------|------|
| 智能体应用价值展示 | 3 | 2 | 功能完整可演示，但多智能体协作效果展示可能不够直观 |
| AI技术融合展示 | 3 | 2 | RAG/知识追踪等技术有体现，但多模态生成效果缺失 |
| 创新价值展示 | 2 | 1 | 需要更突出对话式画像、BKT追踪等创新点 |
| 逻辑清晰度 | 2 | 1 | 需要精心设计演示流程 |

---

## 五、综合评分汇总

| 评分项 | 占比 | 当前得分 | 满分 | 加权得分 |
|--------|------|----------|------|----------|
| 创新价值与实用性 | 35% | 28 | 35 | 28.0% |
| 功能实现及技术要求 | 45% | 34 | 45 | 34.0% |
| 配套文档的丰富度 | 10% | 6 | 10 | 6.0% |
| 演示视频、PPT效果 | 10% | 6 | 10 | 6.0% |
| **合计** | **100%** | **74** | **100** | **74.0%** |

---

# 第二部分：改进计划

## 改进优先级矩阵

| 优先级 | 改进项 | 影响评分项 | 预期提分 |
|--------|--------|-----------|----------|
| P0 | 多模态视频/动画生成集成 | 创新价值+3, 功能实现+3 | +6 |
| P0 | 智能体深度协作闭环 | 创新价值+2, 功能实现+2 | +4 |
| P0 | 科大讯飞工具集成与说明 | 文档+1, 创新价值+1 | +2 |
| P1 | LangGraph工作流修复 | 功能实现+1 | +1 |
| P1 | 画像易错点维度独立建模 | 功能实现+1 | +1 |
| P1 | 评估→路径→资源自动化闭环 | 功能实现+2 | +2 |
| P1 | 配套文档补全 | 文档+3 | +3 |
| P2 | 幻觉检测与生成深度集成 | 创新价值+1 | +1 |
| P2 | 资源推送与行为联动 | 功能实现+1 | +1 |
| P2 | 演示视频/PPT优化 | 演示+3 | +3 |

**预期改进后总分：74 → 94（+20分）**

---

## Task 1: 集成多模态视频/动画生成能力

**Files:**
- Create: `backend/app/services/video_generation_service.py`
- Modify: `backend/app/agents/content_agent.py`
- Modify: `backend/app/api/resources.py`
- Modify: `frontend/src/components/ResourceView.tsx`

- [ ] **Step 1: 创建视频生成服务**

创建 `backend/app/services/video_generation_service.py`，集成 Seedance/类似多模态视频生成API：

```python
import logging
from typing import Any, Dict, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

class VideoGenerationService:
    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import volcengine_python_sdk
            self._client = volcengine_python_sdk.VideoService(
                ak=settings.VOLCENGINE_AK,
                sk=settings.VOLCENGINE_SK,
            )
        except Exception as e:
            logger.warning(f"视频生成服务初始化失败: {e}")
            self._client = None
        return self._client

    async def generate_video_from_script(
        self,
        script: Dict[str, Any],
        style: str = "educational",
    ) -> Dict[str, Any]:
        client = self._get_client()
        if client is None:
            return {
                "status": "fallback",
                "message": "视频生成服务不可用，返回脚本",
                "script": script,
            }
        scenes = script.get("scenes", [])
        video_segments = []
        for scene in scenes:
            narration = scene.get("narration", "")
            visual_desc = scene.get("visual", "")
            try:
                result = await client.generate(
                    prompt=f"教育动画：{visual_desc}。旁白：{narration}",
                    style=style,
                    duration=int(scene.get("duration", 30)),
                )
                video_segments.append({
                    "scene_number": scene.get("scene_number"),
                    "video_url": result.get("url"),
                    "duration": result.get("duration"),
                })
            except Exception as e:
                logger.warning(f"场景视频生成失败: {e}")
                video_segments.append({
                    "scene_number": scene.get("scene_number"),
                    "error": str(e),
                })
        return {
            "status": "success",
            "video_segments": video_segments,
            "script": script,
        }

    async def generate_animation_for_concept(
        self,
        concept: str,
        explanation: str,
        duration: int = 30,
    ) -> Dict[str, Any]:
        client = self._get_client()
        if client is None:
            return {"status": "fallback", "concept": concept}
        try:
            result = await client.generate(
                prompt=f"概念动画：{concept}。说明：{explanation}",
                style="educational_animation",
                duration=duration,
            )
            return {
                "status": "success",
                "video_url": result.get("url"),
                "duration": result.get("duration"),
                "concept": concept,
            }
        except Exception as e:
            logger.warning(f"概念动画生成失败: {e}")
            return {"status": "error", "error": str(e)}

video_generation_service = VideoGenerationService()
```

- [ ] **Step 2: 修改 content_agent.py 添加视频生成调用**

在 `ContentGenerationAgent.generate_resource` 方法中，当 `resource_type == "teaching_video_script"` 时，生成脚本后调用视频生成服务：

在 `content_agent.py` 的 `generate_resource` 方法末尾、return 之前添加：

```python
if resource_type == "teaching_video_script" and isinstance(result, dict) and "scenes" in result:
    try:
        from app.services.video_generation_service import video_generation_service
        video_result = await video_generation_service.generate_video_from_script(result)
        result["video_generation"] = video_result
    except Exception as e:
        logger.warning(f"视频生成附加失败: {e}")
```

- [ ] **Step 3: 添加视频生成API端点**

在 `backend/app/api/resources.py` 中添加视频生成端点：

```python
@router.post("/generate-video")
async def generate_video(
    request: VideoGenerationRequest,
    current_user: User = Depends(get_current_user),
):
    from app.services.video_generation_service import video_generation_service
    result = await video_generation_service.generate_animation_for_concept(
        concept=request.concept,
        explanation=request.explanation,
        duration=request.duration,
    )
    return result
```

- [ ] **Step 4: 前端ResourceView添加视频播放器**

在 `ResourceView.tsx` 中，当资源类型为 `teaching_video_script` 且包含 `video_generation` 数据时，渲染视频播放器组件：

```tsx
{resource.type === "teaching_video_script" && resource.video_generation?.status === "success" && (
  <div className="mt-4 rounded-lg overflow-hidden">
    <video controls className="w-full rounded-lg">
      {resource.video_generation.video_segments?.map((seg, i) => (
        <source key={i} src={seg.video_url} type="video/mp4" />
      ))}
    </video>
  </div>
)}
```

- [ ] **Step 5: 在config.py中添加视频生成配置**

```python
VOLCENGINE_AK: str = ""
VOLCENGINE_SK: str = ""
VIDEO_GENERATION_ENABLED: bool = False
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/video_generation_service.py backend/app/agents/content_agent.py backend/app/api/resources.py frontend/src/components/ResourceView.tsx backend/app/core/config.py
git commit -m "feat: 集成多模态视频/动画生成能力"
```

---

## Task 2: 实现智能体深度协作闭环

**Files:**
- Modify: `backend/app/agents/orchestrator.py`
- Create: `backend/app/agents/collaboration.py`

- [ ] **Step 1: 创建智能体协作链模块**

创建 `backend/app/agents/collaboration.py`，定义智能体间的信息传递协议和协作链：

```python
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class CollaborationContext:
    student_profile: Dict[str, Any] = field(default_factory=dict)
    evaluation_results: Dict[str, Any] = field(default_factory=dict)
    generated_resources: List[Dict[str, Any]] = field(default_factory=list)
    learning_path: Dict[str, Any] = field(default_factory=dict)
    weak_areas: List[str] = field(default_factory=list)
    knowledge_gaps: List[str] = field(default_factory=list)
    iteration_count: int = 0
    max_iterations: int = 3

class CollaborationChain:
    def __init__(self):
        self._chains = {
            "evaluate_then_adjust": self._evaluate_then_adjust,
            "profile_then_path": self._profile_then_path,
            "tutor_then_evaluate": self._tutor_then_evaluate,
            "full_learning_cycle": self._full_learning_cycle,
        }

    async def execute_chain(
        self, chain_name: str, context: CollaborationContext
    ) -> CollaborationContext:
        chain_fn = self._chains.get(chain_name)
        if chain_fn is None:
            logger.warning(f"未知协作链: {chain_name}")
            return context
        return await chain_fn(context)

    async def _evaluate_then_adjust(
        self, ctx: CollaborationContext
    ) -> CollaborationContext:
        from app.agents.evaluation_agent import EvaluationAgent
        from app.agents.path_agent import PathPlanningAgent
        from app.agents.content_agent import ContentGenerationAgent

        eval_agent = EvaluationAgent()
        path_agent = PathPlanningAgent()
        content_agent = ContentGenerationAgent()

        if ctx.weak_areas:
            quiz = eval_agent.generate_quiz(
                profile=ctx.student_profile,
                topic=", ".join(ctx.weak_areas),
                question_count=3,
                difficulty=3,
            )
            ctx.evaluation_results = quiz

        if ctx.evaluation_results:
            adjusted_path = await path_agent.auto_adjust_path_after_evaluation(
                path=ctx.learning_path,
                evaluation_results=ctx.evaluation_results,
                profile=ctx.student_profile,
            )
            ctx.learning_path = adjusted_path

            weak_topics = ctx.evaluation_results.get("weak_areas", [])
            for topic in weak_topics[:2]:
                resource = content_agent.generate_resource(
                    student_profile=ctx.student_profile,
                    resource_type="exercises",
                    topic=topic,
                    difficulty=3,
                )
                ctx.generated_resources.append(resource)

        ctx.iteration_count += 1
        return ctx

    async def _profile_then_path(
        self, ctx: CollaborationContext
    ) -> CollaborationContext:
        from app.agents.path_agent import PathPlanningAgent
        from app.agents.evaluation_agent import EvaluationAgent

        path_agent = PathPlanningAgent()
        eval_agent = EvaluationAgent()

        target_courses = ctx.student_profile.get("target_courses", [])
        course_name = target_courses[0] if target_courses else ""
        path = await path_agent.generate_learning_path(
            profile=ctx.student_profile, course_name=course_name
        )
        ctx.learning_path = path

        push_list = path_agent.get_resource_push_list(
            profile=ctx.student_profile, path=path
        )
        ctx.learning_path["resource_push_list"] = push_list

        ctx.iteration_count += 1
        return ctx

    async def _tutor_then_evaluate(
        self, ctx: CollaborationContext
    ) -> CollaborationContext:
        from app.agents.tutoring_agent import TutoringAgent
        from app.agents.evaluation_agent import EvaluationAgent

        tutoring_agent = TutoringAgent()
        eval_agent = EvaluationAgent()

        if ctx.knowledge_gaps:
            for gap in ctx.knowledge_gaps[:2]:
                explanation = tutoring_agent.explain_concept(
                    concept_name=gap, profile=ctx.student_profile
                )
                ctx.generated_resources.append({
                    "type": "concept_explanation",
                    "concept": gap,
                    "data": explanation,
                })

        ctx.iteration_count += 1
        return ctx

    async def _full_learning_cycle(
        self, ctx: CollaborationContext
    ) -> CollaborationContext:
        ctx = await self._profile_then_path(ctx)
        ctx = await self._evaluate_then_adjust(ctx)
        ctx = await self._tutor_then_evaluate(ctx)
        return ctx

collaboration_chain = CollaborationChain()
```

- [ ] **Step 2: 修改 orchestrator.py 集成协作链**

在 `MultiAgentOrchestrator.process_stream` 方法中，在单智能体执行路径后添加协作链调用：

在 `_run_single_agent` 方法的 `evaluation_agent` 分支末尾，添加协作链触发逻辑：

```python
if isinstance(quiz, dict) and quiz.get("weak_areas"):
    from app.agents.collaboration import CollaborationChain, CollaborationContext
    chain = CollaborationChain()
    collab_ctx = CollaborationContext(
        student_profile=profile,
        evaluation_results=quiz,
        learning_path={},
        weak_areas=quiz.get("weak_areas", []),
    )
    collab_ctx = await chain.execute_chain("evaluate_then_adjust", collab_ctx)
    if collab_ctx.generated_resources:
        for res in collab_ctx.generated_resources:
            yield {"type": "resource", "data": res}
    if collab_ctx.learning_path:
        yield {"type": "path", "data": collab_ctx.learning_path}
```

- [ ] **Step 3: 修复LangGraph工作流条件边**

修改 `orchestrator.py` 中 `build_graph` 方法的条件边逻辑：

```python
def _should_continue_after_profile(self, state: AgentState) -> str:
    task = state.get("current_task", "")
    agents, _ = self._classify_intent_llm(task)
    if "content_agent" in agents:
        return "content_generation"
    return END

# 在 build_graph 中替换：
workflow.add_conditional_edges(
    "profile_building",
    self._should_continue_after_profile,
    {"content_generation": "content_generation", END: END},
)
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/agents/collaboration.py backend/app/agents/orchestrator.py
git commit -m "feat: 实现智能体深度协作闭环，修复工作流条件边"
```

---

## Task 3: 画像易错点维度独立建模

**Files:**
- Modify: `backend/app/agents/profile_agent.py`
- Modify: `frontend/src/components/ProfileView.tsx`

- [ ] **Step 1: 在 profile_agent.py 中添加易错点维度**

修改 `PROFILE_DIMENSIONS` 字典，添加 `error_prone_areas`：

```python
PROFILE_DIMENSIONS = {
    "knowledge_base": "知识基础",
    "cognitive_style": "认知风格",
    "learning_pace": "学习节奏",
    "preferred_resource_types": "资源类型偏好",
    "learning_goals": "学习目标",
    "major": "专业",
    "grade_level": "学历水平",
    "target_courses": "目标课程",
    "learning_time_per_week": "每周学习时间",
    "error_prone_areas": "易错点偏好",
}
```

修改 `DEFAULT_PROFILE`，添加 `error_prone_areas`：

```python
DEFAULT_PROFILE: Dict[str, Any] = {
    "knowledge_base": {"level": "中等", "known_concepts": [], "weak_concepts": []},
    "cognitive_style": "reading",
    "learning_pace": "moderate",
    "preferred_resource_types": ["doc", "exercise"],
    "learning_goals": [],
    "major": "",
    "grade_level": "",
    "target_courses": [],
    "learning_time_per_week": "3-5小时",
    "error_prone_areas": [],
    "completeness": 0.0,
    "asked_dimensions": [],
}
```

修改 `CORE_DIMENSIONS_ORDER`，添加 `error_prone_areas`：

```python
CORE_DIMENSIONS_ORDER = [
    "grade_level",
    "major",
    "target_courses",
    "learning_goals",
    "learning_time_per_week",
    "cognitive_style",
    "preferred_resource_types",
    "learning_pace",
    "knowledge_base",
    "error_prone_areas",
]
```

- [ ] **Step 2: 添加易错点问题模板**

在 `FALLBACK_QUESTIONS_MAP` 中添加：

```python
"error_prone_areas": {
    "dimension": "error_prone_areas",
    "dimension_name": "易错点偏好",
    "question": "你在学习过程中，哪些类型的题目或知识点最容易出错？",
    "options": ["概念辨析题", "计算推导题", "综合应用题", "代码实现题", "记忆类题目"],
},
```

- [ ] **Step 3: 在启发式更新中添加易错点提取**

在 `_heuristic_update` 方法中添加：

```python
if dimension == "error_prone_areas" or not dimension:
    error_keywords = ["容易错", "老错", "总是错", "搞混", "分不清", "容易混淆"]
    if any(kw in answer for kw in error_keywords):
        areas = [a.strip() for a in answer.replace("、", ",").replace("，", ",").split(",") if a.strip()]
        existing = updated.get("error_prone_areas", [])
        for a in areas:
            if a and a not in existing:
                existing.append(a)
        updated["error_prone_areas"] = existing
```

- [ ] **Step 4: 修改完整性计算**

在 `_calculate_completeness` 中添加：

```python
"error_prone_areas": lambda v: bool(v and len(v) > 0),
```

- [ ] **Step 5: 修改雷达图可视化数据**

在 `generate_profile_visualization_data` 中更新雷达图维度：

```python
"radar": {
    "labels": ["知识基础", "认知风格", "学习投入", "目标清晰度", "资源偏好", "易错点认知"],
    "values": [
        self._dimension_score(profile, "knowledge_base"),
        self._dimension_score(profile, "cognitive_style"),
        self._time_to_score(profile.get("learning_time_per_week", "")),
        self._goals_to_score(profile.get("learning_goals", [])),
        len(profile.get("preferred_resource_types", [])) / 7 * 100,
        min(len(profile.get("error_prone_areas", [])) / 3 * 100, 100),
    ],
},
```

- [ ] **Step 6: Commit**

```bash
git add backend/app/agents/profile_agent.py frontend/src/components/ProfileView.tsx
git commit -m "feat: 画像易错点维度独立建模，完善10维画像体系"
```

---

## Task 4: 评估→路径→资源自动化闭环

**Files:**
- Modify: `backend/app/api/evaluation.py`
- Modify: `backend/app/api/learning_path.py`
- Create: `backend/app/services/adaptive_loop_service.py`

- [ ] **Step 1: 创建自适应闭环服务**

创建 `backend/app/services/adaptive_loop_service.py`：

```python
import logging
from typing import Any, Dict, Optional
from app.agents.collaboration import CollaborationChain, CollaborationContext

logger = logging.getLogger(__name__)

class AdaptiveLoopService:
    async def run_post_evaluation_loop(
        self,
        student_profile: Dict[str, Any],
        evaluation_results: Dict[str, Any],
        learning_path: Dict[str, Any],
    ) -> Dict[str, Any]:
        weak_areas = []
        for q in evaluation_results.get("question_results", []):
            if not q.get("is_correct", False):
                weak_areas.append(q.get("knowledge_point", ""))

        chain = CollaborationChain()
        ctx = CollaborationContext(
            student_profile=student_profile,
            evaluation_results=evaluation_results,
            learning_path=learning_path,
            weak_areas=[w for w in weak_areas if w],
        )
        ctx = await chain.execute_chain("evaluate_then_adjust", ctx)

        return {
            "adjusted_path": ctx.learning_path,
            "new_resources": ctx.generated_resources,
            "weak_areas": ctx.weak_areas,
            "iterations": ctx.iteration_count,
        }

adaptive_loop_service = AdaptiveLoopService()
```

- [ ] **Step 2: 在评估API中集成闭环**

在 `backend/app/api/evaluation.py` 的提交答案端点中，提交后自动触发闭环：

在 `submit_answer` 或 `score_quiz` 端点返回结果后，添加闭环调用：

```python
if result.get("percentage", 0) < 70:
    from app.services.adaptive_loop_service import adaptive_loop_service
    loop_result = await adaptive_loop_service.run_post_evaluation_loop(
        student_profile=profile,
        evaluation_results=result,
        learning_path=current_path,
    )
    result["adaptive_adjustments"] = loop_result
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/adaptive_loop_service.py backend/app/api/evaluation.py
git commit -m "feat: 评估→路径→资源自动化闭环"
```

---

## Task 5: 配套文档补全

**Files:**
- Create: `docs/系统开发说明书.md`
- Create: `docs/测试说明书.md`
- Create: `docs/AI工具使用说明.md`

- [ ] **Step 1: 创建系统开发说明书**

创建 `docs/系统开发说明书.md`，包含以下章节：

1. 项目概述（背景、目标、价值）
2. 需求分析（用户画像、功能需求、非功能需求、技术与需求结合点）
3. 系统架构设计（整体架构图、多智能体架构、数据流、技术选型论证）
4. 详细设计（各智能体设计、RAG流程、知识追踪、安全机制）
5. 数据库设计（ER图、表结构）
6. 接口设计（API列表、请求/响应格式）
7. 部署方案（环境要求、部署步骤、配置说明）
8. 创新实践（对话式画像、BKT追踪、防幻觉、间隔复习、CAT自适应测试）

- [ ] **Step 2: 创建测试说明书**

创建 `docs/测试说明书.md`，包含以下章节：

1. 测试环境（硬件、软件、网络）
2. 测试策略（单元测试、集成测试、系统测试、性能测试）
3. 功能测试用例（每个核心功能的测试用例表）
4. 非功能测试（安全性、性能、兼容性）
5. 测试结果与缺陷分析
6. 测试结论

- [ ] **Step 3: 创建AI工具使用说明**

创建 `docs/AI工具使用说明.md`，包含：

1. AI Coding工具使用说明（如使用Claude Code等，说明使用场景和方式）
2. 科大讯飞工具使用说明（如使用讯飞星火、讯飞语音等，说明集成方式和功能）
3. 开源组件清单（名称、来源、协议、用途）

- [ ] **Step 4: Commit**

```bash
git add docs/
git commit -m "docs: 补全系统开发说明书、测试说明书、AI工具使用说明"
```

---

## Task 6: 幻觉检测与生成深度集成

**Files:**
- Modify: `backend/app/agents/content_agent.py`
- Modify: `backend/app/agents/tutoring_agent.py`
- Modify: `backend/app/services/safety_service.py`

- [ ] **Step 1: 在内容生成时注入知识库约束**

修改 `content_agent.py` 的 `generate_resource` 方法，在生成后自动进行幻觉检测并标记：

在 `generate_resource` 方法的 return 之前添加：

```python
if settings.HALLUCINATION_CHECK_ENABLED and context and context.get("knowledge_base"):
    from app.services.safety_service import get_safety_service
    safety = get_safety_service()
    content_str = result.get("content", "") if isinstance(result, dict) else str(result)
    hallucination_result = safety.hallucination_check(content_str, context["knowledge_base"])
    result["hallucination_check"] = {
        "likely_hallucination": hallucination_result.get("likely_hallucination", False),
        "confidence": hallucination_result.get("confidence", 0),
        "unsupported_claims_count": len(hallucination_result.get("unsupported_claims", [])),
    }
    if hallucination_result.get("likely_hallucination"):
        logger.warning(f"资源 [{resource_type}] 可能存在幻觉，置信度: {hallucination_result.get('confidence')}")
```

- [ ] **Step 2: 在辅导回答时添加知识库强制引用**

修改 `tutoring_agent.py` 的 `ANSWER_SYSTEM_PROMPT`，添加更强的约束：

在 prompt 末尾添加：

```
10. **强制引用**：每个关键论断必须标注来源，格式为[知识库:章节名]。如果知识库中没有相关内容，必须明确声明"该内容不在知识库范围内，以下为通用解释"。
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/agents/content_agent.py backend/app/agents/tutoring_agent.py
git commit -m "feat: 幻觉检测与生成深度集成，添加知识库强制引用机制"
```

---

## Task 7: 科大讯飞工具集成

**Files:**
- Create: `backend/app/services/xfyun_service.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/agents/tutoring_agent.py`

- [ ] **Step 1: 创建讯飞语音合成服务**

创建 `backend/app/services/xfyun_service.py`：

```python
import logging
from typing import Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

class XfyunTSSService:
    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            from xfyunsdkcore.tts_client import TtsClient
            self._client = TtsClient(
                app_id=settings.XFYUN_APP_ID,
                api_key=settings.XFYUN_API_KEY,
                api_secret=settings.XFYUN_API_SECRET,
            )
        except Exception as e:
            logger.warning(f"讯飞TTS初始化失败: {e}")
            self._client = None
        return self._client

    async def synthesize(
        self, text: str, voice: str = "xiaoyan", speed: int = 50
    ) -> Optional[bytes]:
        client = self._get_client()
        if client is None:
            return None
        try:
            audio = client.synthesize(text=text, voice=voice, speed=speed)
            return audio
        except Exception as e:
            logger.warning(f"讯飞TTS合成失败: {e}")
            return None

xfyun_tts_service = XfyunTSSService()
```

- [ ] **Step 2: 在辅导智能体中集成语音输出**

在 `tutoring_agent.py` 的 `answer_question` 方法返回结果中添加语音合成选项：

```python
result["audio_available"] = False
if settings.XFYUN_TTS_ENABLED:
    try:
        from app.services.xfyun_service import xfyun_tts_service
        audio = await xfyun_tts_service.synthesize(answer_text[:500])
        if audio:
            result["audio_available"] = True
            result["audio_url"] = await self._save_audio(audio)
    except Exception as e:
        logger.warning(f"语音合成失败: {e}")
```

- [ ] **Step 3: 添加配置项**

在 `config.py` 中添加：

```python
XFYUN_APP_ID: str = ""
XFYUN_API_KEY: str = ""
XFYUN_API_SECRET: str = ""
XFYUN_TTS_ENABLED: bool = False
VOLCENGINE_AK: str = ""
VOLCENGINE_SK: str = ""
VIDEO_GENERATION_ENABLED: bool = False
```

- [ ] **Step 4: Commit**

```bash
git add backend/app/services/xfyun_service.py backend/app/agents/tutoring_agent.py backend/app/core/config.py
git commit -m "feat: 集成科大讯飞语音合成服务"
```

---

## Task 8: 资源推送与行为联动优化

**Files:**
- Modify: `backend/app/services/behavior_service.py`
- Modify: `backend/app/agents/path_agent.py`
- Modify: `backend/app/api/learning_path.py`

- [ ] **Step 1: 行为服务添加实时推荐触发**

在 `behavior_service.py` 的 `record_event` 方法中，当检测到学习行为模式变化时触发推荐更新：

```python
async def _check_and_trigger_recommendation(self, student_id: str, event_type: str):
    if event_type in ("quiz_completed", "resource_viewed", "tutoring_session_ended"):
        stats = await self.get_learning_stats(student_id)
        if stats.get("recent_accuracy", 1.0) < 0.6:
            logger.info(f"学生 {student_id} 近期正确率偏低，触发推荐更新")
```

- [ ] **Step 2: 路径规划集成行为数据**

在 `path_agent.py` 的 `get_resource_push_list` 方法中，添加行为数据参数：

```python
def get_resource_push_list(
    self,
    profile: Dict[str, Any],
    path: Dict[str, Any],
    behavior_stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if behavior_stats:
        recent_topics = behavior_stats.get("recent_topics", [])
        low_accuracy_topics = behavior_stats.get("low_accuracy_topics", [])
        for topic in low_accuracy_topics:
            push_list.insert(0, {
                "priority": 1,
                "resource_type": "exercises",
                "topic": topic,
                "reason": f"近期{topic}正确率偏低，建议加强练习",
                "urgency": "high",
                "difficulty": 2,
            })
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/behavior_service.py backend/app/agents/path_agent.py backend/app/api/learning_path.py
git commit -m "feat: 资源推送与学习行为深度联动"
```

---

## Task 9: 演示视频/PPT优化建议

**Files:** 无代码修改，提供内容指导

- [ ] **Step 1: 演示视频脚本设计（7分钟内）**

```
0:00-0:30  开场：项目名称、团队、赛题解读
0:30-1:30  核心创新点展示：对话式画像构建（实时演示）
1:30-3:00  多智能体协作演示：生成资源+路径规划+评估（突出协作过程）
3:00-4:00  多模态资源生成：视频脚本→视频生成、PPT大纲→PPT生成
4:00-5:00  知识追踪+自适应测试：BKT热力图、CAT自适应出题
5:00-5:45  防幻觉机制：展示幻觉检测过程和结果
5:45-6:30  技术架构讲解：LangGraph工作流、RAG混合检索
6:30-7:00  总结：创新价值、实用价值、未来展望
```

- [ ] **Step 2: PPT内容结构**

```
1. 封面：项目名+团队
2. 赛题解读与痛点分析
3. 系统架构图（多智能体架构+RAG+知识追踪）
4. 核心创新1：对话式画像构建（9→10维度）
5. 核心创新2：多智能体深度协作闭环
6. 核心创新3：多模态资源生成（7种类型+视频生成）
7. 核心创新4：BKT知识追踪+CAT自适应测试
8. 核心创新5：三层防幻觉机制
9. 技术亮点：RAG混合检索+LLM重排序
10. 前沿AI技术融合：SeeDance视频生成+科大讯飞TTS
11. 系统演示截图
12. 总结与展望
```

---

## 改进后预期评分

| 评分项 | 占比 | 当前得分 | 改进后得分 | 提升 |
|--------|------|----------|-----------|------|
| 创新价值与实用性 | 35% | 28 | 33 | +5 |
| 功能实现及技术要求 | 45% | 34 | 41 | +7 |
| 配套文档的丰富度 | 10% | 6 | 9 | +3 |
| 演示视频、PPT效果 | 10% | 6 | 9 | +3 |
| **合计** | **100%** | **74** | **92** | **+18** |

---

## 执行优先级建议

**第一优先级（必须完成，影响最大）：**
1. Task 1: 多模态视频/动画生成（+6分）
2. Task 2: 智能体深度协作闭环（+4分）
3. Task 5: 配套文档补全（+3分）

**第二优先级（重要，显著提升）：**
4. Task 3: 画像易错点维度（+1分）
5. Task 4: 评估→路径→资源闭环（+2分）
6. Task 7: 科大讯飞工具集成（+2分）

**第三优先级（锦上添花）：**
7. Task 6: 幻觉检测深度集成（+1分）
8. Task 8: 资源推送行为联动（+1分）
9. Task 9: 演示视频/PPT优化（+3分）
