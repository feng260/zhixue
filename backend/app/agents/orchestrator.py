import asyncio
import json
import logging
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage

from app.core.config import settings
from app.agents.profile_agent import ProfileAgent
from app.agents.content_agent import ContentGenerationAgent
from app.agents.path_agent import PathPlanningAgent
from app.agents.tutoring_agent import TutoringAgent
from app.agents.evaluation_agent import EvaluationAgent
from app.agents.collaboration import CollaborationContext, collaboration_chain

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    messages: List[BaseMessage]
    student_profile: Dict[str, Any]
    current_task: str
    generated_resources: List[Dict[str, Any]]
    learning_path: Dict[str, Any]
    evaluation_results: Dict[str, Any]
    agent_outputs: Dict[str, Any]
    stream_output: str
    safety_check_passed: bool


ROUTE_KEYWORDS: Dict[str, Dict[str, int]] = {
    "profile_agent": {
        "画像": 3, "学生画像": 5, "了解我": 3, "我的情况": 3,
        "我的专业": 4, "我的年级": 4, "更新画像": 5, "个人信息": 3,
    },
    "content_agent": {
        "生成资源": 5, "生成资料": 5, "生成课件": 5, "生成文档": 5,
        "生成思维导图": 5, "生成练习题": 5, "生成视频": 5, "生成代码": 5,
        "生成PPT": 5, "帮我生成": 4, "请生成": 4, "制作": 2,
    },
    "path_agent": {
        "学习路径": 5, "学习计划": 5, "课程规划": 5, "规划学习": 5,
        "制定计划": 5, "学习路线": 5, "怎么学": 3, "学习顺序": 4,
    },
    "tutoring_agent": {
        "什么是": 2, "怎么理解": 3, "如何理解": 3, "解释一下": 3,
        "讲解一下": 3, "帮我理解": 3, "为什么": 2, "怎么做": 2,
        "怎么解决": 2, "如何解决": 2, "帮我解答": 3, "请解释": 3,
        "请讲解": 3, "请回答": 3, "帮我分析": 3, "帮我看看": 2,
    },
    "evaluation_agent": {
        "评估我": 5, "测试我": 5, "考试": 2, "检测我": 5, "掌握程度": 4,
        "学习报告": 4, "学习进度": 3, "生成测验": 5, "生成测试": 5,
        "出题": 4, "测验": 4, "测试一下": 4, "考考我": 4,
    },
}

ROUTE_PRIORITY = ["evaluation_agent", "content_agent", "path_agent", "profile_agent", "tutoring_agent"]

INTENT_TO_AGENT: Dict[str, str] = {
    "profile_agent": "profile_agent",
    "tutoring_agent": "tutoring_agent",
    "evaluation_agent": "evaluation_agent",
    "path_agent": "path_agent",
    "resource_agent": "content_agent",
}

VALID_INTENTS = set(INTENT_TO_AGENT.keys())

CLASSIFIER_SYSTEM_PROMPT = """你是一个意图分类器。根据用户的消息，判断用户的意图属于以下哪些类别，可以多选：

- profile_agent：学生画像相关（了解学生情况、更新个人信息、查看学习画像、专业年级等）
- tutoring_agent：辅导答疑相关（解释概念、回答问题、讲解知识点、分析问题、理解内容）
- evaluation_agent：评估测验相关（测试掌握程度、生成测验、出题、考试、学习报告、学习进度）
- path_agent：学习路径相关（规划学习路线、制定学习计划、课程规划、怎么学）
- resource_agent：资源生成相关（生成课件、文档、思维导图、练习题、视频脚本、代码、PPT等资源）

请严格按以下 JSON 格式返回，不要返回任何其他内容：
{"intents": ["类别1"], "confidence": 0.9}

intents 为数组，可包含一个或多个类别。confidence 为 0 到 1 之间的置信度。"""

FALLBACK_DEFAULT_MESSAGES = {
    "profile_agent": "让我们先了解一下你的学习情况。请告诉我你的专业、年级，以及你想学习什么课程？",
    "content_agent": "我暂时无法生成对应内容，请稍后重试或更换资源类型。",
    "path_agent": "学习路径规划暂时不可用，请稍后重试。",
    "tutoring_agent": "很抱歉，辅导功能暂时不可用，请稍后重试。",
    "evaluation_agent": "评估功能暂时不可用，请稍后重试。",
}


class MultiAgentOrchestrator:
    def __init__(self) -> None:
        self._llm = None
        self._classifier_llm = None
        self.profile_agent: Optional[ProfileAgent] = None
        self.content_agent: Optional[ContentGenerationAgent] = None
        self.path_agent: Optional[PathPlanningAgent] = None
        self.tutoring_agent: Optional[TutoringAgent] = None
        self.evaluation_agent: Optional[EvaluationAgent] = None

        # 尝试初始化讯飞星火LLM作为备选
        self._xfyun_llm = None
        try:
            from app.services.xfyun_llm_service import get_xfyun_llm
            self._xfyun_llm = get_xfyun_llm()
            if self._xfyun_llm:
                logger.info("讯飞星火大模型已启用，可作为备选LLM")
        except Exception as e:
            logger.debug(f"讯飞星火大模型未启用: {e}")

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.3,
            )
        return self._llm

    @property
    def classifier_llm(self) -> ChatOpenAI:
        if self._classifier_llm is None:
            self._classifier_llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0,
                max_tokens=100,
            )
        return self._classifier_llm

    def _init_agents(self) -> None:
        if self.profile_agent is None:
            self.profile_agent = ProfileAgent(self.llm)
            self.content_agent = ContentGenerationAgent(self.llm)
            self.path_agent = PathPlanningAgent(self.llm)
            self.tutoring_agent = TutoringAgent(self.llm)
            self.evaluation_agent = EvaluationAgent(self.llm)

    def _classify_intent_llm(self, message: str) -> Tuple[List[str], float]:
        try:
            response = self.classifier_llm.invoke([
                {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ])
            raw = response.content.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            parsed = json.loads(raw)
            intents = parsed.get("intents", [])
            confidence = float(parsed.get("confidence", 0.0))
            valid_intents = [i for i in intents if i in VALID_INTENTS]
            if not valid_intents:
                logger.warning(f"LLM 分类结果无有效意图: {intents}, 降级到关键词匹配")
                return self._route_by_keywords(message)
            mapped = [INTENT_TO_AGENT[i] for i in valid_intents]
            seen = set()
            unique = []
            for a in mapped:
                if a not in seen:
                    seen.add(a)
                    unique.append(a)
            logger.info(f"LLM 意图分类: {valid_intents} -> {unique}, confidence={confidence}")
            return unique, confidence
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"LLM 分类结果解析失败: {e}, 降级到关键词匹配")
            # 尝试使用讯飞星火作为备选
            if self._xfyun_llm:
                try:
                    response = self._xfyun_llm.invoke([
                        {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
                        {"role": "user", "content": message},
                    ])
                    raw = response.content.strip()
                    if raw.startswith("```"):
                        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
                    parsed = json.loads(raw)
                    intents = parsed.get("intents", [])
                    confidence = float(parsed.get("confidence", 0.0))
                    valid_intents = [i for i in intents if i in VALID_INTENTS]
                    if valid_intents:
                        mapped = [INTENT_TO_AGENT[i] for i in valid_intents]
                        seen = set()
                        unique = []
                        for a in mapped:
                            if a not in seen:
                                seen.add(a)
                                unique.append(a)
                        logger.info(f"讯飞星火意图分类: {valid_intents} -> {unique}, confidence={confidence}")
                        return unique, confidence
                except Exception as e2:
                    logger.warning(f"讯飞星火意图分类也失败: {e2}")
            return self._route_by_keywords(message)
        except Exception as e:
            logger.error(f"LLM 意图分类异常: {e}, 降级到关键词匹配")
            # 尝试使用讯飞星火作为备选
            if self._xfyun_llm:
                try:
                    response = self._xfyun_llm.invoke([
                        {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
                        {"role": "user", "content": message},
                    ])
                    raw = response.content.strip()
                    if raw.startswith("```"):
                        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
                    parsed = json.loads(raw)
                    intents = parsed.get("intents", [])
                    confidence = float(parsed.get("confidence", 0.0))
                    valid_intents = [i for i in intents if i in VALID_INTENTS]
                    if valid_intents:
                        mapped = [INTENT_TO_AGENT[i] for i in valid_intents]
                        seen = set()
                        unique = []
                        for a in mapped:
                            if a not in seen:
                                seen.add(a)
                                unique.append(a)
                        logger.info(f"讯飞星火意图分类: {valid_intents} -> {unique}, confidence={confidence}")
                        return unique, confidence
                except Exception as e2:
                    logger.warning(f"讯飞星火意图分类也失败: {e2}")
            return self._route_by_keywords(message)

    def _route_by_keywords(self, message: str) -> Tuple[List[str], float]:
        task_lower = message.lower()
        agent_scores: Dict[str, int] = {}
        for agent_name, keyword_weights in ROUTE_KEYWORDS.items():
            score = sum(weight for kw, weight in keyword_weights.items() if kw.lower() in task_lower)
            agent_scores[agent_name] = score

        max_score = max(agent_scores.values()) if agent_scores else 0
        if max_score == 0:
            return ["tutoring_agent"], 0.3

        tied_agents = [name for name, score in agent_scores.items() if score == max_score]
        if len(tied_agents) == 1:
            return tied_agents, min(max_score / 10.0, 1.0)

        for priority_agent in ROUTE_PRIORITY:
            if priority_agent in tied_agents:
                return [priority_agent], min(max_score / 10.0, 1.0)
        return [tied_agents[0]], min(max_score / 10.0, 1.0)

    def _node_profile_building(self, state: AgentState) -> AgentState:
        logger.info("执行节点: profile_building")
        try:
            profile = state.get("student_profile", {})
            user_message = self._get_last_user_message(state.get("messages", []))
            if user_message:
                updated_profile = self.profile_agent.update_profile(profile, user_message)
                state["student_profile"] = updated_profile
            state["agent_outputs"]["profile_agent"] = state.get("student_profile", {})
        except Exception as e:
            logger.error(f"profile_building 节点异常: {e}")
            state["agent_outputs"]["profile_agent"] = {"error": str(e)}
        return state

    def _node_content_generation(self, state: AgentState) -> AgentState:
        logger.info("执行节点: content_generation")
        try:
            profile = state.get("student_profile", {})
            task = state.get("current_task", "")
            resource_type = self._infer_resource_type(task)
            topic = self._extract_topic(task)
            resource = self.content_agent.generate_resource(
                student_profile=profile,
                resource_type=resource_type,
                topic=topic,
                difficulty=profile.get("knowledge_level", 3),
            )
            state["generated_resources"].append(resource)
            state["agent_outputs"]["content_agent"] = resource
        except Exception as e:
            logger.error(f"content_generation 节点异常: {e}")
            state["agent_outputs"]["content_agent"] = {"error": str(e), "fallback": FALLBACK_DEFAULT_MESSAGES["content_agent"]}
        return state

    def _node_path_planning(self, state: AgentState) -> AgentState:
        logger.info("执行节点: path_planning")
        try:
            profile = state.get("student_profile", {})
            task = state.get("current_task", "")
            course_name = self._extract_course(task, profile)
            path = self.path_agent.generate_learning_path(profile, course_name)
            state["learning_path"] = path
            state["agent_outputs"]["path_agent"] = path
        except Exception as e:
            logger.error(f"path_planning 节点异常: {e}")
            state["agent_outputs"]["path_agent"] = {"error": str(e), "fallback": FALLBACK_DEFAULT_MESSAGES["path_agent"]}
        return state

    def _node_tutoring(self, state: AgentState) -> AgentState:
        logger.info("执行节点: tutoring")
        try:
            profile = state.get("student_profile", {})
            messages = state.get("messages", [])
            user_message = self._get_last_user_message(messages)
            response = self.tutoring_agent.answer_question(
                profile=profile,
                question=user_message or "",
                context=self._build_tutoring_context(state),
            )
            state["agent_outputs"]["tutoring_agent"] = response
        except Exception as e:
            logger.error(f"tutoring 节点异常: {e}")
            state["agent_outputs"]["tutoring_agent"] = {"error": str(e), "fallback": FALLBACK_DEFAULT_MESSAGES["tutoring_agent"]}
        return state

    def _node_evaluation(self, state: AgentState) -> AgentState:
        logger.info("执行节点: evaluation")
        try:
            profile = state.get("student_profile", {})
            task = state.get("current_task", "")
            topic = self._extract_topic(task)
            result = self.evaluation_agent.generate_quiz(
                profile=profile,
                topic=topic,
                question_count=5,
                difficulty=profile.get("knowledge_level", 3),
            )
            state["evaluation_results"] = result
            state["agent_outputs"]["evaluation_agent"] = result
        except Exception as e:
            logger.error(f"evaluation 节点异常: {e}")
            state["agent_outputs"]["evaluation_agent"] = {"error": str(e), "fallback": FALLBACK_DEFAULT_MESSAGES["evaluation_agent"]}
        return state

    def _route_by_task(self, state: AgentState) -> str:
        task = state.get("current_task", "")
        messages = state.get("messages", [])
        combined = task
        if messages:
            combined += " " + self._get_last_user_message(messages)

        agents, confidence = self._classify_intent_llm(combined)
        primary_agent = agents[0]

        routing_map = {
            "profile_agent": "profile_building",
            "content_agent": "content_generation",
            "path_agent": "path_planning",
            "tutoring_agent": "tutoring",
            "evaluation_agent": "evaluation",
        }
        logger.info(f"路由决策: agents={agents}, confidence={confidence} -> {routing_map[primary_agent]}")
        return routing_map[primary_agent]

    def _should_continue_after_profile(self, state: AgentState) -> str:
        """根据当前任务意图决定是否路由到 content_generation

        修复原有 bug：_should_stop 只返回 END 或 "profile_building"，
        但条件边映射为 {"profile_building": "content_generation", END: END}，
        导致 profile_building → content_generation 的边永远不可达。
        现在根据意图分类决定是否需要继续到内容生成节点。
        """
        task = state.get("current_task", "")
        messages = state.get("messages", [])
        combined = task
        if messages:
            combined += " " + self._get_last_user_message(messages)
        agents, _ = self._classify_intent_llm(combined)
        if "content_agent" in agents:
            return "content_generation"
        return END

    def build_graph(self) -> CompiledStateGraph:
        workflow = StateGraph(AgentState)

        workflow.add_node("profile_building", self._node_profile_building)
        workflow.add_node("content_generation", self._node_content_generation)
        workflow.add_node("path_planning", self._node_path_planning)
        workflow.add_node("tutoring", self._node_tutoring)
        workflow.add_node("evaluation", self._node_evaluation)

        workflow.set_conditional_entry_point(
            self._route_by_task,
            {
                "profile_building": "profile_building",
                "content_generation": "content_generation",
                "path_planning": "path_planning",
                "tutoring": "tutoring",
                "evaluation": "evaluation",
            },
        )

        workflow.add_conditional_edges(
            "profile_building",
            self._should_continue_after_profile,
            {"content_generation": "content_generation", END: END},
        )
        workflow.add_edge("content_generation", END)
        workflow.add_edge("path_planning", END)
        workflow.add_edge("tutoring", END)
        workflow.add_edge("evaluation", END)

        return workflow.compile()

    async def process(
        self,
        message: str,
        student_profile: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[BaseMessage]] = None,
    ) -> Dict[str, Any]:
        initial_state: AgentState = {
            "messages": (conversation_history or []) + [HumanMessage(content=message)],
            "student_profile": student_profile or {},
            "current_task": message,
            "generated_resources": [],
            "learning_path": {},
            "evaluation_results": {},
            "agent_outputs": {},
            "stream_output": "",
            "safety_check_passed": True,
        }

        self._init_agents()
        try:
            graph = self.build_graph()
            result = await graph.ainvoke(initial_state)
            return result
        except Exception as e:
            logger.error(f"编排流程异常: {e}")
            return self._build_fallback_response(message, student_profile, str(e))

    async def process_stream(
        self,
        message: str,
        student_profile: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        knowledge_context: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        yield {"type": "status", "content": "正在分析你的问题..."}

        self._init_agents()
        agent_names = self._route_parallel(message)

        agent_labels = {
            "tutoring_agent": "智能辅导智能体",
            "profile_agent": "学习画像智能体",
            "content_agent": "资源生成智能体",
            "path_agent": "路径规划智能体",
            "evaluation_agent": "学习评估智能体",
        }

        # 判断是否需要并行模式（多于一个智能体）
        parallel_mode = len(agent_names) > 1

        if parallel_mode:
            label_list = "、".join(agent_labels.get(a, a) for a in agent_names)
            yield {"type": "collaboration", "content": f"多智能体协作模式：正在并行调用 {label_list}..."}
        else:
            agent_label = agent_labels.get(agent_names[0], "智能体")
            yield {"type": "status", "content": f"正在调用{agent_label}处理..."}

        if knowledge_context:
            yield {"type": "status", "content": "已检索知识库相关内容，正在结合知识库回答..."}

        try:
            if parallel_mode:
                # 并行执行多个智能体
                agent_results = await self._run_agents_parallel(
                    agent_names, message, student_profile, history, knowledge_context
                )

                # 融合结果
                fused_text = self._fuse_results(agent_results, message)
                yield {"type": "text", "content": fused_text}

                # 发送各智能体的结构化数据
                if "profile_agent" in agent_results:
                    profile_data = agent_results["profile_agent"]
                    if isinstance(profile_data, dict) and "error" not in profile_data:
                        yield {"type": "profile_update", "data": profile_data}

                if "path_agent" in agent_results:
                    yield {"type": "path", "data": agent_results["path_agent"]}

                if "evaluation_agent" in agent_results:
                    yield {"type": "quiz", "data": agent_results["evaluation_agent"]}

                if "content_agent" in agent_results:
                    yield {"type": "resource", "data": agent_results["content_agent"]}

            else:
                # 单智能体回退路径
                agent_name = agent_names[0]
                async for chunk in self._run_single_agent(
                    agent_name, message, student_profile, history, knowledge_context
                ):
                    yield chunk

        except Exception as e:
            logger.error(f"流式处理异常: {e}", exc_info=True)
            yield {"type": "error", "content": f"处理时出错: {str(e)}"}

        yield {"type": "done"}

    async def _run_agents_parallel(
        self,
        agent_names: List[str],
        message: str,
        student_profile: Optional[Dict[str, Any]],
        history: Optional[List[Dict[str, Any]]],
        knowledge_context: Optional[str],
    ) -> Dict[str, Any]:
        """并行运行多个智能体，使用 run_in_executor 避免阻塞事件循环。"""
        loop = asyncio.get_running_loop()
        profile = student_profile or {}
        kb_context = {"knowledge_base": knowledge_context} if knowledge_context else {}

        coroutines = []
        for agent_name in agent_names:
            if agent_name == "tutoring_agent":
                coroutines.append(
                    loop.run_in_executor(
                        None,
                        lambda p=profile, m=message, c=kb_context, h=history: self.tutoring_agent.answer_question(
                            profile=p,
                            question=m,
                            context=c,
                            history=h,
                        ),
                    )
                )
            elif agent_name == "evaluation_agent":
                topic = self._extract_topic(message)
                coroutines.append(
                    loop.run_in_executor(
                        None,
                        lambda p=profile, t=topic, c=kb_context: self.evaluation_agent.generate_quiz(
                            profile=p,
                            topic=t,
                            question_count=3,
                            difficulty=p.get("knowledge_level", 3),
                            context=c,
                        ),
                    )
                )
            elif agent_name == "path_agent":
                course_name = self._extract_course(message, profile)
                coroutines.append(
                    loop.run_in_executor(
                        None,
                        lambda p=profile, cn=course_name, c=kb_context: self.path_agent.generate_learning_path(p, cn, c),
                    )
                )
            elif agent_name == "profile_agent":
                coroutines.append(
                    loop.run_in_executor(
                        None,
                        lambda p=profile, m=message, c=kb_context: self.profile_agent.update_profile(p, m, c),
                    )
                )
            elif agent_name == "content_agent":
                resource_type = self._infer_resource_type(message)
                topic = self._extract_topic(message)
                coroutines.append(
                    loop.run_in_executor(
                        None,
                        lambda p=profile, rt=resource_type, t=topic, c=kb_context: self.content_agent.generate_resource(
                            student_profile=p,
                            resource_type=rt,
                            topic=t,
                            difficulty=p.get("knowledge_level", 3),
                            context=c,
                        ),
                    )
                )
            else:
                # 未知智能体，跳过
                async def _noop():
                    return None
                coroutines.append(_noop())

        results = await asyncio.gather(*coroutines, return_exceptions=True)

        agent_results: Dict[str, Any] = {}
        for agent_name, result in zip(agent_names, results):
            if isinstance(result, Exception):
                logger.error(f"并行执行 {agent_name} 异常: {result}")
                agent_results[agent_name] = {"error": str(result)}
            else:
                agent_results[agent_name] = result

        return agent_results

    async def _run_single_agent(
        self,
        agent_name: str,
        message: str,
        student_profile: Optional[Dict[str, Any]],
        history: Optional[List[Dict[str, Any]]],
        knowledge_context: Optional[str],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """单智能体执行路径（回退模式）。"""
        profile = student_profile or {}
        kb_context = {"knowledge_base": knowledge_context} if knowledge_context else {}

        if agent_name == "tutoring_agent":
            response = await asyncio.to_thread(self.tutoring_agent.answer_question,
                profile=profile,
                question=message,
                context=kb_context,
                history=history,
            )
            if isinstance(response, dict) and "answer" in response:
                answer_text = response["answer"]
            elif isinstance(response, str):
                answer_text = response
            else:
                answer_text = str(response)

            yield {"type": "text", "content": answer_text}

        elif agent_name == "profile_agent":
            updated_profile = await asyncio.to_thread(self.profile_agent.update_profile, profile, message, kb_context)
            summary = await asyncio.to_thread(self.profile_agent.get_profile_summary, updated_profile)

            yield {"type": "text", "content": summary}
            yield {"type": "profile_update", "data": updated_profile}

        elif agent_name == "content_agent":
            resource_type = self._infer_resource_type(message)
            topic = self._extract_topic(message)
            resource = await asyncio.to_thread(self.content_agent.generate_resource,
                student_profile=profile,
                resource_type=resource_type,
                topic=topic,
                difficulty=profile.get("knowledge_level", 3),
                context=kb_context,
            )

            if isinstance(resource, dict) and "content" in resource:
                content = resource["content"]
            else:
                content = str(resource)

            yield {"type": "text", "content": content}
            yield {"type": "resource", "data": resource}

        elif agent_name == "path_agent":
            course_name = self._extract_course(message, profile)
            path = await asyncio.to_thread(self.path_agent.generate_learning_path, profile, course_name, kb_context)

            if isinstance(path, dict) and "nodes" in path:
                path_text = f"为你规划了 {course_name} 的学习路径：\n\n"
                for i, node in enumerate(path.get("nodes", []), 1):
                    path_text += f"{i}. {node.get('title', '未知节点')}\n"
                    path_text += f"   预计时间: {node.get('estimated_time_minutes', 30)} 分钟\n\n"

                yield {"type": "text", "content": path_text}

            yield {"type": "path", "data": path}

        elif agent_name == "evaluation_agent":
            topic = self._extract_topic(message)
            quiz = await asyncio.to_thread(self.evaluation_agent.generate_quiz,
                profile=profile,
                topic=topic,
                question_count=3,
                difficulty=profile.get("knowledge_level", 3),
                context=kb_context,
            )

            if isinstance(quiz, dict) and "questions" in quiz:
                quiz_text = f"为你生成了关于「{topic}」的测验：\n\n"
                for i, q in enumerate(quiz.get("questions", []), 1):
                    quiz_text += f"**第{i}题** ({q.get('type', '选择题')})\n"
                    quiz_text += f"{q.get('content', '')}\n\n"

                yield {"type": "text", "content": quiz_text}

            yield {"type": "quiz", "data": quiz}

            if isinstance(quiz, dict) and quiz.get("weak_areas"):
                weak_topics = ", ".join(quiz.get("weak_areas", []))
                yield {"type": "status", "content": f"检测到薄弱点：{weak_topics}，正在触发协作链调整..."}
                tutoring_response = await asyncio.to_thread(self.tutoring_agent.answer_question,
                    profile=profile,
                    question=f"请针对以下薄弱知识点进行详细讲解：{weak_topics}",
                    context=kb_context,
                    history=history,
                )
                if isinstance(tutoring_response, dict) and "answer" in tutoring_response:
                    supplement = f"\n\n针对你的薄弱点，补充讲解：\n{tutoring_response['answer']}"
                    yield {"type": "text", "content": supplement}

                # 触发 evaluate_then_adjust 协作链：评估→调整路径→生成针对性资源
                try:
                    collab_ctx = CollaborationContext(
                        student_profile=profile,
                        evaluation_results=quiz,
                        learning_path={},
                        weak_areas=quiz.get("weak_areas", []),
                        knowledge_gaps=[],
                    )
                    collab_ctx = await collaboration_chain.evaluate_then_adjust(
                        ctx=collab_ctx,
                        topic=topic,
                        context=kb_context,
                    )
                    # 返回调整后的路径
                    if collab_ctx.learning_path:
                        yield {"type": "path", "data": collab_ctx.learning_path}
                    # 返回新生成的针对性资源
                    for resource in collab_ctx.generated_resources:
                        yield {"type": "resource", "data": resource}
                except Exception as e:
                    logger.error(f"协作链 evaluate_then_adjust 执行异常: {e}")

        else:
            response = await asyncio.to_thread(self.tutoring_agent.answer_question,
                profile=profile,
                question=message,
                context=kb_context,
                history=history,
            )
            answer_text = response.get("answer", str(response)) if isinstance(response, dict) else str(response)
            yield {"type": "text", "content": answer_text}

    def _route_by_task_result(self, message: str) -> str:
        agents, _confidence = self._classify_intent_llm(message)
        return agents[0]

    def _route_parallel(self, message: str) -> List[str]:
        agents, confidence = self._classify_intent_llm(message)
        if len(agents) > 1:
            logger.info(f"多意图检测: {agents}, confidence={confidence}")
            return agents

        primary_agent = agents[0]
        result = [primary_agent]

        if primary_agent == "tutoring_agent":
            result.append("evaluation_agent")
        elif primary_agent == "profile_agent":
            result.append("path_agent")
        elif primary_agent == "evaluation_agent":
            result.append("tutoring_agent")
            result.append("path_agent")
        elif primary_agent == "path_agent":
            result.append("evaluation_agent")

        seen = set()
        unique_agents = []
        for a in result:
            if a not in seen:
                seen.add(a)
                unique_agents.append(a)

        return unique_agents

    def _fuse_results(
        self,
        agent_results: Dict[str, Any],
        _message: str,
    ) -> str:
        """融合多智能体结果，返回统一响应文本。

        - tutoring_agent 的回答作为主要文本
        - 其他智能体的结果作为补充信息追加
        """
        # 提取 tutoring_agent 的主要回答
        tutoring_output = agent_results.get("tutoring_agent")
        main_text = ""
        if tutoring_output is not None:
            if isinstance(tutoring_output, dict) and "answer" in tutoring_output:
                main_text = tutoring_output["answer"]
            elif isinstance(tutoring_output, str):
                main_text = tutoring_output
            else:
                main_text = str(tutoring_output)

        supplementary_parts = []

        # 融合 evaluation_agent 结果
        eval_output = agent_results.get("evaluation_agent")
        if eval_output is not None:
            eval_text = ""
            if isinstance(eval_output, dict):
                if "error" in eval_output:
                    pass  # 跳过出错的智能体
                elif "questions" in eval_output:
                    # 测验结果：提取薄弱点或概要
                    weak = eval_output.get("weak_areas", [])
                    if weak:
                        eval_text = "检测到薄弱知识点：" + "、".join(weak)
                    else:
                        eval_text = "已生成测验题目，建议完成以检测掌握程度"
                elif "summary" in eval_output:
                    eval_text = eval_output["summary"]
                else:
                    eval_text = str(eval_output)[:200]
            elif isinstance(eval_output, str):
                eval_text = eval_output[:200]
            if eval_text:
                supplementary_parts.append(f"📊 知识掌握度评估: {eval_text}")

        # 融合 path_agent 结果
        path_output = agent_results.get("path_agent")
        if path_output is not None:
            path_text = ""
            if isinstance(path_output, dict):
                if "error" in path_output:
                    pass  # 跳过出错的智能体
                elif "nodes" in path_output:
                    nodes = path_output.get("nodes", [])
                    if nodes:
                        first_few = nodes[:3]
                        titles = [n.get("title", "未知节点") for n in first_few]
                        path_text = "建议学习顺序：" + " → ".join(titles)
                        if len(nodes) > 3:
                            path_text += " ..."
                    else:
                        path_text = "已生成学习路径规划"
                elif "summary" in path_output:
                    path_text = path_output["summary"]
                else:
                    path_text = str(path_output)[:200]
            elif isinstance(path_output, str):
                path_text = path_output[:200]
            if path_text:
                supplementary_parts.append(f"🗺️ 学习建议: {path_text}")

        # 融合 profile_agent 结果
        profile_output = agent_results.get("profile_agent")
        if profile_output is not None:
            profile_text = ""
            if isinstance(profile_output, dict):
                if "error" in profile_output:
                    pass
                else:
                    # 提取画像关键信息
                    name = profile_output.get("name", "")
                    major = profile_output.get("major", "")
                    level = profile_output.get("knowledge_level", "")
                    parts = []
                    if name:
                        parts.append(f"姓名: {name}")
                    if major:
                        parts.append(f"专业: {major}")
                    if level:
                        parts.append(f"知识水平: {level}")
                    if parts:
                        profile_text = "、".join(parts)
                    else:
                        profile_text = "画像已更新"
            elif isinstance(profile_output, str):
                profile_text = profile_output[:200]
            if profile_text:
                supplementary_parts.append(f"👤 学习画像: {profile_text}")

        # 融合 content_agent 结果
        content_output = agent_results.get("content_agent")
        if content_output is not None:
            content_text = ""
            if isinstance(content_output, dict):
                if "error" in content_output:
                    pass
                elif "content" in content_output:
                    content_text = content_output["content"][:200]
                else:
                    content_text = str(content_output)[:200]
            elif isinstance(content_output, str):
                content_text = content_output[:200]
            if content_text:
                supplementary_parts.append(f"📚 资源生成: {content_text}")

        # 组合最终文本
        if supplementary_parts:
            supplement = "\n\n".join(supplementary_parts)
            return f"{main_text}\n\n---\n{supplement}" if main_text else supplement
        return main_text

    def _build_fallback_response(
        self,
        message: str,
        profile: Optional[Dict[str, Any]],
        error: str,
    ) -> Dict[str, Any]:
        return {
            "messages": [{"role": "assistant", "content": "系统处理时遇到了问题，请稍后再试。"}],
            "student_profile": profile or {},
            "current_task": message,
            "generated_resources": [],
            "learning_path": {},
            "evaluation_results": {},
            "agent_outputs": {"error": error},
            "stream_output": "",
            "safety_check_passed": True,
        }

    @staticmethod
    def _get_last_user_message(messages: List[BaseMessage]) -> str:
        for msg in reversed(messages):
            if isinstance(msg, HumanMessage):
                return msg.content
            if hasattr(msg, "type") and msg.type == "human":
                return msg.content
        return ""

    @staticmethod
    def _infer_resource_type(task: str) -> str:
        task_lower = task.lower()
        type_keywords = {
            "course_doc": ["doc", "文档", "课程文档", "讲解", "课件"],
            "mindmap": ["mindmap", "思维导图", "导图"],
            "exercises": ["exercise", "练习题", "习题", "练习", "题目"],
            "reading_material": ["reading", "阅读", "扩展", "拓展"],
            "teaching_video_script": ["video", "视频", "脚本"],
            "code_practice": ["code", "代码", "编程", "实操"],
            "ppt_outline": ["ppt", "大纲", "演示"],
        }
        for rtype, keywords in type_keywords.items():
            if any(kw in task_lower for kw in keywords):
                return rtype
        return "course_doc"

    @staticmethod
    def _extract_topic(task: str) -> str:
        from app.services.knowledge_service import detect_course
        detected = detect_course(task)
        if detected:
            return detected
        return task[:50] if task else "综合知识"

    @staticmethod
    def _extract_course(task: str, profile: Dict[str, Any]) -> str:
        for kw in settings.SUPPORTED_COURSES:
            if kw in task:
                return kw
        target_courses = profile.get("target_courses", [])
        if target_courses:
            return target_courses[0]
        return ""

    def _build_tutoring_context(self, state: AgentState) -> Dict[str, Any]:
        return {
            "learning_path": state.get("learning_path", {}),
            "evaluation_results": state.get("evaluation_results", {}),
            "generated_resources": state.get("generated_resources", []),
        }