import asyncio
import logging
from typing import Dict, Any, List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_vector_service: Optional["VectorService"] = None


class VectorService:
    def __init__(self):
        self._collection = None
        self._client = None
        self._initialized = False
        self._init_failed = False

    def _ensure_init(self):
        if self._initialized:
            return True
        if self._init_failed:
            return False
        try:
            import chromadb
            self._client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
            self._collection = self._client.get_or_create_collection(
                name="knowledge_base",
                metadata={"hnsw:space": "cosine"},
            )
            self._initialized = True
            logger.info("向量服务初始化成功")
            return True
        except Exception as e:
            logger.warning(f"向量服务初始化失败: {e}")
            self._init_failed = True
            return False

    async def index_knowledge_entries(self, entries: List[Dict[str, Any]]):
        if not self._ensure_init() or not self._collection:
            return

        batch_size = 100
        for i in range(0, len(entries), batch_size):
            batch = entries[i:i + batch_size]
            ids = []
            documents = []
            metadatas = []

            for j, entry in enumerate(batch):
                entry_id = f"kb_{entry.get('course_name', 'unknown')}_{i + j}"
                content = entry.get("content", "")
                if not content or len(content) < 10:
                    continue

                ids.append(entry_id)
                doc = content[:2000]
                documents.append(doc)
                metadatas.append({
                    "course_name": entry.get("course_name", ""),
                    "chapter": entry.get("chapter", ""),
                    "section": entry.get("section", ""),
                    "content_type": entry.get("content_type", "theory"),
                    "difficulty": str(entry.get("difficulty", 3)),
                })

            if ids:
                try:
                    await asyncio.to_thread(
                        self._collection.upsert,
                        ids=ids,
                        documents=documents,
                        metadatas=metadatas,
                    )
                except Exception as e:
                    logger.warning(f"向量索引批次 {i} 失败: {e}")

        logger.info(f"向量索引完成，共处理 {len(entries)} 条")

    async def search(
        self,
        query: str,
        course_name: Optional[str] = None,
        chapter: Optional[str] = None,
        content_type: Optional[str] = None,
        n_results: int = 5,
    ) -> List[Dict[str, Any]]:
        if not self._ensure_init() or not self._collection:
            return []

        n_results = min(max(1, n_results), 50)
        query = query[:500]

        where_filter = {}
        conditions = []
        if course_name:
            conditions.append({"course_name": course_name})
        if chapter:
            conditions.append({"chapter": chapter})
        if content_type:
            conditions.append({"content_type": content_type})

        if len(conditions) > 1:
            where_filter = {"$and": conditions}
        elif len(conditions) == 1:
            where_filter = conditions[0]

        try:
            results = await asyncio.to_thread(
                self._collection.query,
                query_texts=[query],
                n_results=n_results,
                where=where_filter if where_filter else None,
            )

            search_results = []
            if results and results.get("documents") and results["documents"]:
                docs = results["documents"][0]
                metas = results.get("metadatas", [[]])[0] if results.get("metadatas") else []
                dists = results.get("distances", [[]])[0] if results.get("distances") else []
                for i, doc in enumerate(docs):
                    metadata = metas[i] if i < len(metas) else {}
                    distance = dists[i] if i < len(dists) else 0
                    search_results.append({
                        "content": doc,
                        "metadata": metadata,
                        "relevance": round(1 - distance, 4) if distance else 0,
                    })

            return search_results
        except Exception as e:
            logger.warning(f"向量搜索失败: {e}")
            return []


def get_vector_service() -> VectorService:
    global _vector_service
    if _vector_service is None:
        _vector_service = VectorService()
    return _vector_service
