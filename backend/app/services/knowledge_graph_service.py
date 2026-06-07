import asyncio
import json
import logging
from collections import defaultdict, deque
from typing import Any, Dict, List, Optional, Set, Tuple

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.models.student import KnowledgeNodeModel, KnowledgeEdgeModel, KnowledgeState

logger = logging.getLogger(__name__)

KG_EXTRACTION_PROMPT = """你是一位知识图谱构建专家。请从以下课程内容中提取知识实体和它们之间的关系。

课程名称：{course_name}
章节：{chapter}
小节：{section}

内容：
{content}

请以JSON格式返回提取结果：
{{
    "nodes": [
        {{
            "node_id": "唯一标识符（使用英文和下划线，如 relational_model）",
            "title": "知识实体名称（中文）",
            "description": "简要描述",
            "node_type": "类型（concept/principle/process/technology/application）"
        }}
    ],
    "edges": [
        {{
            "source_node_id": "源节点ID",
            "target_node_id": "目标节点ID",
            "relation_type": "关系类型（prerequisite/contains/contrasts/similar_to/enables/applies）",
            "weight": 关系强度(0.1-1.0)
        }}
    ]
}}

关系类型说明：
- prerequisite: 前置依赖（学习B之前需要先掌握A）
- contains: 包含关系（A包含B）
- contrasts: 对比关系（A和B是对比/对立的概念）
- similar_to: 相似关系（A和B概念相似）
- enables: 使能关系（掌握A使得能够理解B）
- applies: 应用关系（A是B的应用实例）

要求：
1. 提取所有重要的知识实体，不要遗漏
2. 关系要准确，特别是前置依赖关系
3. 每个节点ID要唯一且有意义
4. 权重反映关系的重要程度
"""


class KnowledgeGraphService:
    def __init__(self, llm: Optional[ChatOpenAI] = None) -> None:
        self._llm = llm

    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.1,
            )
        return self._llm

    async def build_graph_from_kb(self, course_name: str, student_id: str = "") -> Dict[str, Any]:
        try:
            documents = []
            metadatas = []

            try:
                from app.services.rag_service import rag_service
                collection = rag_service._get_or_create_collection(course_name)
                count = collection.count()
                if count > 0:
                    results = await asyncio.to_thread(
                        collection.get,
                        include=["documents", "metadatas"],
                    )
                    documents = results.get("documents", [])
                    metadatas = results.get("metadatas", [])
            except Exception:
                pass

            if not documents:
                try:
                    from app.services.vector_service import get_vector_service
                    vs = get_vector_service()
                    if vs._ensure_init() and vs._collection:
                        results = await asyncio.to_thread(
                            vs._collection.get,
                            where={"course_name": course_name},
                            include=["documents", "metadatas"],
                        )
                        documents = results.get("documents", [])
                        metadatas = results.get("metadatas", [])
                except Exception:
                    pass

            if not documents:
                return {"status": "error", "message": f"课程 {course_name} 无知识库数据，请先上传知识库"}

            all_extracted_nodes: Dict[str, Dict[str, Any]] = {}
            all_extracted_edges: List[Dict[str, Any]] = []

            batch_size = 3
            for i in range(0, len(documents), batch_size):
                batch_docs = documents[i:i + batch_size]
                batch_metas = metadatas[i:i + batch_size]

                for doc, meta in zip(batch_docs, batch_metas):
                    try:
                        extracted = await self._extract_from_chunk(
                            course_name, doc, meta
                        )
                        if extracted:
                            for node in extracted.get("nodes", []):
                                nid = node.get("node_id", "")
                                if nid and nid not in all_extracted_nodes:
                                    all_extracted_nodes[nid] = node
                            all_extracted_edges.extend(extracted.get("edges", []))
                    except Exception as e:
                        logger.warning(f"提取知识图谱片段失败: {e}")
                        continue

            if not all_extracted_nodes:
                return {"status": "error", "message": "未能提取到任何知识实体"}

            await self._save_graph_to_db(course_name, all_extracted_nodes, all_extracted_edges)

            return {
                "status": "success",
                "course_name": course_name,
                "node_count": len(all_extracted_nodes),
                "edge_count": len(all_extracted_edges),
            }
        except Exception as e:
            logger.error(f"构建知识图谱失败 [{course_name}]: {e}")
            return {"status": "error", "message": str(e)}

    async def _extract_from_chunk(
        self,
        course_name: str,
        document: str,
        metadata: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        chapter = metadata.get("chapter", "")
        section = metadata.get("section", "")
        content = document[:1500]

        prompt = KG_EXTRACTION_PROMPT.format(
            course_name=course_name,
            chapter=chapter,
            section=section,
            content=content,
        )

        try:
            response = await asyncio.to_thread(
                self.llm.invoke,
                [
                    SystemMessage(content="你是知识图谱构建专家。请严格按照JSON格式返回提取结果。"),
                    HumanMessage(content=prompt),
                ],
            )
            return self._parse_json_response(response.content)
        except Exception as e:
            logger.warning(f"LLM提取失败: {e}")
            return None

    async def _save_graph_to_db(
        self,
        course_name: str,
        nodes: Dict[str, Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> None:
        async with async_session_maker() as session:
            await session.execute(
                delete(KnowledgeEdgeModel).where(
                    KnowledgeEdgeModel.source_id.in_(
                        select(KnowledgeNodeModel.id).where(
                            KnowledgeNodeModel.course_name == course_name
                        )
                    )
                )
            )
            await session.execute(
                delete(KnowledgeNodeModel).where(
                    KnowledgeNodeModel.course_name == course_name
                )
            )
            await session.flush()

            node_db_map: Dict[str, int] = {}
            for node_id, node_data in nodes.items():
                db_node = KnowledgeNodeModel(
                    course_name=course_name,
                    node_id=node_id,
                    title=node_data.get("title", node_id),
                    description=node_data.get("description", ""),
                    node_type=node_data.get("node_type", "concept"),
                )
                session.add(db_node)
                await session.flush()
                node_db_map[node_id] = db_node.id

            for edge_data in edges:
                source_nid = edge_data.get("source_node_id", "")
                target_nid = edge_data.get("target_node_id", "")
                if source_nid in node_db_map and target_nid in node_db_map:
                    db_edge = KnowledgeEdgeModel(
                        source_id=node_db_map[source_nid],
                        target_id=node_db_map[target_nid],
                        relation_type=edge_data.get("relation_type", "prerequisite"),
                        weight=edge_data.get("weight", 1.0),
                    )
                    session.add(db_edge)

            await session.commit()

    async def get_graph(self, course_name: str) -> Dict[str, Any]:
        async with async_session_maker() as session:
            nodes_result = await session.execute(
                select(KnowledgeNodeModel).where(
                    KnowledgeNodeModel.course_name == course_name
                )
            )
            db_nodes = nodes_result.scalars().all()

            if not db_nodes:
                return {"course_name": course_name, "nodes": [], "edges": []}

            node_ids = [n.id for n in db_nodes]
            edges_result = await session.execute(
                select(KnowledgeEdgeModel).where(
                    KnowledgeEdgeModel.source_id.in_(node_ids)
                )
            )
            db_edges = edges_result.scalars().all()

            id_to_node_id = {n.id: n.node_id for n in db_nodes}
            node_id_to_title = {n.node_id: n.title for n in db_nodes}

            nodes_list = [n.to_dict() for n in db_nodes]
            edges_list = []
            for e in db_edges:
                edge_dict = e.to_dict()
                edge_dict["source_node_id"] = id_to_node_id.get(e.source_id, "")
                edge_dict["target_node_id"] = id_to_node_id.get(e.target_id, "")
                edge_dict["source_title"] = node_id_to_title.get(edge_dict["source_node_id"], "")
                edge_dict["target_title"] = node_id_to_title.get(edge_dict["target_node_id"], "")
                edges_list.append(edge_dict)

            return {
                "course_name": course_name,
                "nodes": nodes_list,
                "edges": edges_list,
            }

    async def find_knowledge_gaps(
        self, student_id: str, course_name: str
    ) -> Dict[str, Any]:
        graph_data = await self.get_graph(course_name)
        nodes = graph_data.get("nodes", [])
        edges = graph_data.get("edges", [])

        if not nodes:
            return {
                "student_id": student_id,
                "course_name": course_name,
                "gaps": [],
                "gap_paths": [],
            }

        mastered_node_ids: Set[str] = set()
        async with async_session_maker() as session:
            result = await session.execute(
                select(KnowledgeState).where(
                    KnowledgeState.student_id == student_id,
                    KnowledgeState.course_name == course_name,
                    KnowledgeState.p_known >= 0.7,
                )
            )
            mastered_states = result.scalars().all()
            mastered_node_ids = {s.knowledge_id for s in mastered_states}

        all_node_ids = {n["node_id"] for n in nodes}
        unmastered_node_ids = all_node_ids - mastered_node_ids

        adj: Dict[str, List[Tuple[str, str, float]]] = defaultdict(list)
        for edge in edges:
            source = edge.get("source_node_id", "")
            target = edge.get("target_node_id", "")
            rel_type = edge.get("relation_type", "")
            weight = edge.get("weight", 1.0)
            if source and target:
                adj[source].append((target, rel_type, weight))
                adj[target].append((source, rel_type, weight))

        gap_paths: List[Dict[str, Any]] = []
        for target_id in unmastered_node_ids:
            path = self._bfs_shortest_path(adj, mastered_node_ids, target_id)
            if path:
                gap_paths.append({
                    "target_node_id": target_id,
                    "target_title": next(
                        (n["title"] for n in nodes if n["node_id"] == target_id),
                        target_id,
                    ),
                    "path": path,
                    "gap_length": len(path) - 1,
                })

        gap_paths.sort(key=lambda x: x["gap_length"])

        gap_nodes = []
        for n in nodes:
            if n["node_id"] in unmastered_node_ids:
                gap_nodes.append({
                    "node_id": n["node_id"],
                    "title": n["title"],
                    "description": n.get("description", ""),
                    "node_type": n.get("node_type", "concept"),
                    "mastery_status": "not_started",
                })

        return {
            "student_id": student_id,
            "course_name": course_name,
            "total_nodes": len(nodes),
            "mastered_count": len(mastered_node_ids),
            "gap_count": len(unmastered_node_ids),
            "gaps": gap_nodes,
            "gap_paths": gap_paths[:20],
        }

    @staticmethod
    def _bfs_shortest_path(
        adj: Dict[str, List[Tuple[str, str, float]]],
        start_nodes: Set[str],
        target: str,
    ) -> Optional[List[str]]:
        if target in start_nodes:
            return [target]

        visited: Set[str] = set(start_nodes)
        queue: deque = deque()

        for start in start_nodes:
            if start in adj:
                for neighbor, _, _ in adj[start]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, [start, neighbor]))

        while queue:
            current, path = queue.popleft()
            if current == target:
                return path

            for neighbor, _, _ in adj.get(current, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))

        return None

    @staticmethod
    def _parse_json_response(content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None
        try:
            content = content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                sections = content.split("```")
                for s in sections:
                    s = s.strip()
                    if s.startswith("{") and s.endswith("}"):
                        content = s
                        break
            return json.loads(content)
        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"解析知识图谱JSON失败: {e}")
            return None


_kg_service: Optional[KnowledgeGraphService] = None


def get_kg_service() -> KnowledgeGraphService:
    global _kg_service
    if _kg_service is None:
        _kg_service = KnowledgeGraphService()
    return _kg_service
