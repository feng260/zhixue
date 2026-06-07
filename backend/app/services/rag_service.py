import os
import json
import hashlib
import math
import logging
import re
from collections import Counter
from typing import List, Dict, Optional, Any, Tuple

import chromadb
from chromadb.utils import embedding_functions
from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter

from app.core.config import settings

logger = logging.getLogger(__name__)


class BM25:
    def __init__(self, corpus: List[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = len(corpus)
        self.avgdl = 0.0
        self.doc_freqs: List[Counter] = []
        self.idf: Dict[str, float] = {}
        self.doc_len: List[int] = []

        nd: Dict[str, int] = {}
        for doc in corpus:
            tokens = self._tokenize(doc)
            self.doc_len.append(len(tokens))
            self.doc_freqs.append(Counter(tokens))
            for token in set(tokens):
                nd[token] = nd.get(token, 0) + 1

        self.avgdl = sum(self.doc_len) / self.corpus_size if self.corpus_size else 0

        for token, freq in nd.items():
            self.idf[token] = math.log((self.corpus_size - freq + 0.5) / (freq + 0.5) + 1.0)

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        text = text.lower()
        tokens = re.findall(r'[\u4e00-\u9fff]|[a-zA-Z0-9]+', text)
        return tokens

    def get_scores(self, query: str) -> List[float]:
        query_tokens = self._tokenize(query)
        scores = []
        for i in range(self.corpus_size):
            score = 0.0
            doc_freq = self.doc_freqs[i]
            dl = self.doc_len[i]
            for token in query_tokens:
                if token not in doc_freq:
                    continue
                idf = self.idf.get(token, 0)
                tf = doc_freq[token]
                numerator = tf * (self.k1 + 1)
                denominator = tf + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1))
                score += idf * numerator / denominator
            scores.append(score)
        return scores


class RAGService:
    def __init__(self):
        os.makedirs(settings.CHROMA_PERSIST_DIR, exist_ok=True)
        self.client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)

        embedding_api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
        embedding_base_url = settings.EMBEDDING_BASE_URL or settings.OPENAI_BASE_URL
        embedding_model = settings.EMBEDDING_MODEL or "BAAI/bge-large-zh-v1"

        self.embedding_function = embedding_functions.OpenAIEmbeddingFunction(
            api_key=embedding_api_key,
            api_base=embedding_base_url,
            model_name=embedding_model,
        )

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=150,
            separators=["\n\n", "\n", "。", ".", "；", ";", "，", ",", " ", ""],
        )

        self.md_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
            ],
            strip_headers=False,
        )

        self._bm25_cache: Dict[str, Tuple[BM25, List[str]]] = {}

    def _get_collection_name(self, course_name: str) -> str:
        course_hash = hashlib.md5(course_name.encode("utf-8")).hexdigest()[:12]
        return f"course_knowledge_{course_hash}"

    def _get_or_create_collection(self, course_name: str):
        collection_name = self._get_collection_name(course_name)
        try:
            collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.embedding_function,
            )
        except Exception:
            collection = self.client.create_collection(
                name=collection_name,
                embedding_function=self.embedding_function,
                metadata={"course_name": course_name},
            )
        return collection

    def _smart_chunk(self, content: str, title: str = "") -> List[Dict[str, Any]]:
        chunks = []

        has_md_headers = bool(re.search(r'^#{1,3}\s+', content, re.MULTILINE))

        if has_md_headers:
            try:
                md_chunks = self.md_splitter.split_text(content)
                for md_chunk in md_chunks:
                    sub_text = md_chunk.page_content
                    header_meta = md_chunk.metadata or {}
                    if len(sub_text) > 800:
                        sub_splits = self.text_splitter.split_text(sub_text)
                        for si, sub in enumerate(sub_splits):
                            chunks.append({
                                "content": sub,
                                "metadata": {
                                    "source_title": title,
                                    "section": header_meta.get("h1", "") or header_meta.get("h2", "") or "",
                                    "subsection": header_meta.get("h2", "") or header_meta.get("h3", "") or "",
                                    "chunk_index": si,
                                },
                            })
                    else:
                        chunks.append({
                            "content": sub_text,
                            "metadata": {
                                "source_title": title,
                                "section": header_meta.get("h1", "") or header_meta.get("h2", "") or "",
                                "subsection": header_meta.get("h2", "") or header_meta.get("h3", "") or "",
                                "chunk_index": 0,
                            },
                        })
            except Exception:
                text_chunks = self.text_splitter.split_text(content)
                for ci, chunk in enumerate(text_chunks):
                    chunks.append({"content": chunk, "metadata": {"source_title": title, "chunk_index": ci}})
        else:
            text_chunks = self.text_splitter.split_text(content)
            for ci, chunk in enumerate(text_chunks):
                chunks.append({"content": chunk, "metadata": {"source_title": title, "chunk_index": ci}})

        return chunks

    def index_course_knowledge(
        self,
        course_name: str,
        knowledge_items: List[Dict[str, Any]],
    ) -> int:
        collection = self._get_or_create_collection(course_name)

        all_chunks = []
        all_metadatas = []
        all_ids = []

        for item_idx, item in enumerate(knowledge_items):
            title = item.get("title", "")
            content = item.get("content", "")
            item_type = item.get("type", "knowledge_point")

            chunk_results = self._smart_chunk(content, title)

            for chunk_data in chunk_results:
                chunk_id = f"kp_{item_idx}_{chunk_data['metadata'].get('chunk_index', 0)}"
                metadata = {
                    **chunk_data["metadata"],
                    "item_index": item_idx,
                    "item_type": item_type,
                    "course_name": course_name,
                }
                all_chunks.append(chunk_data["content"])
                all_metadatas.append(metadata)
                all_ids.append(chunk_id)

        if all_chunks:
            batch_size = 100
            for i in range(0, len(all_chunks), batch_size):
                batch_ids = all_ids[i:i + batch_size]
                batch_docs = all_chunks[i:i + batch_size]
                batch_metas = all_metadatas[i:i + batch_size]
                try:
                    collection.upsert(
                        documents=batch_docs,
                        metadatas=batch_metas,
                        ids=batch_ids,
                    )
                except Exception as e:
                    logger.warning(f"向量索引批次 {i} 失败: {e}")

        self._bm25_cache.pop(course_name, None)

        logger.info(f"向量索引完成，共处理 {len(all_chunks)} 个分块（课程: {course_name}）")
        return len(all_chunks)

    def _get_bm25(self, course_name: str) -> Tuple[BM25, List[str]]:
        if course_name in self._bm25_cache:
            return self._bm25_cache[course_name]

        collection = self._get_or_create_collection(course_name)
        count = collection.count()
        if count == 0:
            bm25 = BM25([])
            self._bm25_cache[course_name] = (bm25, [])
            return bm25, []

        all_docs = collection.get(include=["documents"])
        documents = all_docs.get("documents", [])

        bm25 = BM25(documents)
        self._bm25_cache[course_name] = (bm25, documents)
        return bm25, documents

    def _hybrid_search(
        self,
        query: str,
        course_name: str,
        k: int = 10,
        vector_weight: float = 0.6,
        bm25_weight: float = 0.4,
    ) -> List[Dict[str, Any]]:
        collection = self._get_or_create_collection(course_name)
        fetch_k = min(k * 3, 30)

        try:
            vec_results = collection.query(query_texts=[query], n_results=fetch_k)
        except Exception as e:
            logger.warning(f"向量搜索失败: {e}")
            vec_results = {"documents": [[]], "metadatas": [[]], "distances": [[]]}

        vec_docs = vec_results.get("documents", [[]])[0]
        vec_metas = vec_results.get("metadatas", [[]])[0]
        vec_dists = vec_results.get("distances", [[]])[0]

        vec_scores: Dict[str, float] = {}
        results_map: Dict[str, Dict[str, Any]] = {}

        for i, (doc, meta, dist) in enumerate(zip(vec_docs, vec_metas, vec_dists)):
            doc_key = f"vec_{i}"
            cosine_sim = max(0, 1 - dist) if dist is not None else 0
            vec_scores[doc_key] = cosine_sim
            results_map[doc_key] = {"document": doc, "metadata": meta, "source": "vector"}

        bm25_scores: Dict[str, float] = {}
        try:
            bm25, documents = self._get_bm25(course_name)
            if documents:
                raw_scores = bm25.get_scores(query)
                top_indices = sorted(range(len(raw_scores)), key=lambda x: raw_scores[x], reverse=True)[:fetch_k]
                max_bm25 = max(raw_scores) if max(raw_scores) > 0 else 1
                for idx in top_indices:
                    if raw_scores[idx] <= 0:
                        continue
                    doc_key = f"bm25_{idx}"
                    bm25_scores[doc_key] = raw_scores[idx] / max_bm25
                    if doc_key not in results_map:
                        collection_for_doc = self._get_or_create_collection(course_name)
                        doc_data = collection_for_doc.get(
                            where={"$and": []} if False else None,
                            include=["documents", "metadatas"],
                            limit=1,
                        )
        except Exception as e:
            logger.warning(f"BM25搜索失败: {e}")

        all_keys = set(vec_scores.keys()) | set(bm25_scores.keys())
        fused: List[Tuple[str, float]] = []
        for key in all_keys:
            v_score = vec_scores.get(key, 0)
            b_score = bm25_scores.get(key, 0)
            fused_score = vector_weight * v_score + bm25_weight * b_score
            fused.append((key, fused_score))

        fused.sort(key=lambda x: x[1], reverse=True)

        final_results = []
        for key, score in fused[:k]:
            if key in results_map:
                result = results_map[key]
                result["score"] = round(score, 4)
                final_results.append(result)

        return final_results

    def _rerank(self, query: str, results: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        if len(results) <= top_k:
            return results

        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=settings.OPENAI_MODEL,
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                temperature=0,
                max_tokens=256,
            )

            docs_text = []
            for i, r in enumerate(results[:15]):
                snippet = r["document"][:200]
                docs_text.append(f"[{i}] {snippet}")

            prompt = f"""请对以下检索结果按与查询的相关性进行排序，只返回最相关的{top_k}个结果的编号，用逗号分隔。

查询: {query}

检索结果:
{chr(10).join(docs_text)}

请只返回编号，如: 0,3,5"""

            from langchain_core.messages import HumanMessage, SystemMessage
            response = llm.invoke([
                SystemMessage(content="你是一个文档相关性排序助手。只返回编号，用逗号分隔。"),
                HumanMessage(content=prompt),
            ])

            indices_str = response.content.strip()
            indices = []
            for part in indices_str.split(","):
                part = part.strip()
                if part.isdigit():
                    idx = int(part)
                    if 0 <= idx < len(results):
                        indices.append(idx)

            if indices:
                reranked = [results[i] for i in indices[:top_k]]
                for r in reranked:
                    r["reranked"] = True
                remaining = [r for i, r in enumerate(results) if i not in indices[:top_k]]
                return reranked + remaining[:max(0, top_k - len(reranked))]

        except Exception as e:
            logger.warning(f"LLM重排序失败，使用原始排序: {e}")

        return results[:top_k]

    def search_similar(
        self,
        query: str,
        course_name: str,
        k: int = 5,
        use_hybrid: bool = True,
        use_rerank: bool = True,
    ) -> List[Dict[str, Any]]:
        if use_hybrid:
            results = self._hybrid_search(query, course_name, k=k * 2)
        else:
            collection = self._get_or_create_collection(course_name)
            raw = collection.query(query_texts=[query], n_results=k * 2)
            documents = raw.get("documents", [[]])[0]
            metadatas = raw.get("metadatas", [[]])[0]
            distances = raw.get("distances", [[]])[0]
            results = []
            for doc, meta, dist in zip(documents, metadatas, distances):
                results.append({
                    "document": doc,
                    "metadata": meta,
                    "score": round(max(0, 1 - dist), 4) if dist else 0,
                })

        if use_rerank and len(results) > k:
            results = self._rerank(query, results, top_k=k)

        return results[:k]

    def get_relevant_context(self, query: str, course_name: str, k: int = 5) -> str:
        results = self.search_similar(query, course_name, k=k)

        if not results:
            return ""

        context_parts = []
        seen_titles = set()

        for result in results:
            title = result["metadata"].get("source_title", "")
            section = result["metadata"].get("section", "")
            doc = result["document"]

            header = title
            if section and section != title:
                header = f"{title} > {section}"

            if header not in seen_titles:
                context_parts.append(f"### {header}\n\n{doc}")
                seen_titles.add(header)
            else:
                context_parts.append(doc)

        return "\n\n---\n\n".join(context_parts)

    def delete_course_knowledge(self, course_name: str) -> bool:
        collection_name = self._get_collection_name(course_name)
        self._bm25_cache.pop(course_name, None)
        try:
            self.client.delete_collection(name=collection_name)
            return True
        except Exception:
            return False

    def get_collection_stats(self, course_name: str) -> Dict[str, Any]:
        collection = self._get_or_create_collection(course_name)
        return {
            "course_name": course_name,
            "document_count": collection.count(),
        }


rag_service = RAGService()
