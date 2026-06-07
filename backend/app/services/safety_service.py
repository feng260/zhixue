"""内容安全服务 - 敏感词过滤与幻觉检测（语义相似度增强版）"""

import json
import logging
import math
import re
import threading
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger(__name__)


class ContentSafetyService:
    """内容安全服务，提供敏感词过滤和幻觉检测功能。线程安全单例模式。"""

    _instance = None
    _lock = threading.Lock()

    POLITICAL_WORDS = [
        "颠覆政权", "分裂国家", "推翻政府", "反党反社", "政治颠覆",
        "暴动", "叛国", "煽动颠覆", "极端主义", "恐怖组织",
        "邪教组织", "反华势力", "境外敌对", "政治迫害", "颜色革命",
    ]

    VIOLENCE_WORDS = [
        "杀人方法", "制造炸弹", "自制武器", "爆炸装置", "投毒方式",
        "绑架技巧", "恐怖袭击", "校园枪击", "自残方法", "自杀方式",
        "暴力血腥", "虐杀", "肢解", "纵火方法", "毁容",
    ]

    PORNOGRAPHIC_WORDS = [
        "色情视频", "裸体照片", "性交姿势", "淫秽内容", "成人影片",
        "卖淫嫖娼", "性骚扰方式", "偷拍裙底", "强奸", "猥亵儿童",
        "色情直播", "招嫖", "约炮", "情色交易", "迷奸",
    ]

    SEMANTIC_WEIGHT = 0.7
    STRING_WEIGHT = 0.3

    HIGH_CONFIDENCE_THRESHOLD = 0.8
    MEDIUM_CONFIDENCE_THRESHOLD = 0.5

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._initialized = False
                    cls._instance = instance
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._sensitive_words: List[str] = (
            self.POLITICAL_WORDS + self.VIOLENCE_WORDS + self.PORNOGRAPHIC_WORDS
        )
        self._word_pattern = self._build_pattern(self._sensitive_words)
        self._hallucination_threshold = 0.5
        self._embedding_function = None
        self._embedding_init_failed = False
        self._llm = None
        self._llm_init_failed = False

    def _get_embedding_function(self):
        if self._embedding_function is not None:
            return self._embedding_function
        if self._embedding_init_failed:
            return None
        try:
            from chromadb.utils import embedding_functions

            embedding_api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
            embedding_base_url = settings.EMBEDDING_BASE_URL or settings.OPENAI_BASE_URL
            embedding_model = settings.EMBEDDING_MODEL or "BAAI/bge-large-zh-v1"

            if not embedding_api_key:
                logger.warning("未配置 EMBEDDING_API_KEY 或 OPENAI_API_KEY，语义相似度检测不可用")
                self._embedding_init_failed = True
                return None

            self._embedding_function = embedding_functions.OpenAIEmbeddingFunction(
                api_key=embedding_api_key,
                api_base=embedding_base_url,
                model_name=embedding_model,
            )
            logger.info("Embedding function 初始化成功，语义相似度检测已启用")
            return self._embedding_function
        except Exception as e:
            logger.warning(f"Embedding function 初始化失败: {e}，将降级为字符串相似度检测")
            self._embedding_init_failed = True
            return None

    def _get_llm(self):
        if self._llm is not None:
            return self._llm
        if self._llm_init_failed:
            return None
        try:
            from langchain_openai import ChatOpenAI

            if not settings.OPENAI_API_KEY:
                logger.warning("未配置 OPENAI_API_KEY，LLM 自我评估不可用")
                self._llm_init_failed = True
                return None

            self._llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model=settings.OPENAI_MODEL,
                temperature=0.1,
            )
            logger.info("LLM 初始化成功，自我评估功能已启用")
            return self._llm
        except Exception as e:
            logger.warning(f"LLM 初始化失败: {e}，自我评估不可用")
            self._llm_init_failed = True
            return None

    @staticmethod
    def _build_pattern(words: List[str]) -> re.Pattern:
        sorted_words = sorted(words, key=len, reverse=True)
        escaped = [re.escape(w) for w in sorted_words]
        return re.compile("|".join(escaped))

    def _filter_text(self, text: str) -> tuple:
        flagged: List[str] = []
        if not text:
            return text, flagged

        for match in self._word_pattern.finditer(text):
            flagged.append(match.group())

        filtered = self._word_pattern.sub(lambda m: "*" * len(m.group()), text)
        return filtered, flagged

    def check_input(self, text: str) -> Dict:
        filtered_text, flagged_words = self._filter_text(text)
        return {
            "safe": len(flagged_words) == 0,
            "filtered_text": filtered_text,
            "flagged_words": flagged_words,
        }

    def check_output(self, text: str) -> Dict:
        filtered_text, flagged_words = self._filter_text(text)
        return {
            "safe": len(flagged_words) == 0,
            "filtered_text": filtered_text,
            "flagged_words": flagged_words,
        }

    @staticmethod
    def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    def _semantic_similarity(self, text_a: str, text_b: str) -> float:
        embed_fn = self._get_embedding_function()
        if embed_fn is None:
            return -1.0
        try:
            embeddings = embed_fn([text_a, text_b])
            if len(embeddings) < 2:
                return -1.0
            return self._cosine_similarity(embeddings[0], embeddings[1])
        except Exception as e:
            logger.warning(f"语义相似度计算失败: {e}")
            return -1.0

    def _batch_semantic_similarity(self, query: str, candidates: List[str]) -> List[float]:
        embed_fn = self._get_embedding_function()
        if embed_fn is None or not candidates:
            return [-1.0] * len(candidates)
        try:
            all_texts = [query] + candidates
            embeddings = embed_fn(all_texts)
            if len(embeddings) < len(all_texts):
                return [-1.0] * len(candidates)
            query_emb = embeddings[0]
            results = []
            for i in range(1, len(all_texts)):
                results.append(self._cosine_similarity(query_emb, embeddings[i]))
            return results
        except Exception as e:
            logger.warning(f"批量语义相似度计算失败: {e}")
            return [-1.0] * len(candidates)

    def _hybrid_similarity(
        self, sentence: str, context_sentences: List[str]
    ) -> Tuple[float, Optional[str]]:
        if not context_sentences:
            return 0.0, None

        semantic_scores = self._batch_semantic_similarity(sentence, context_sentences)

        best_hybrid = 0.0
        best_source_idx = -1

        for i, ctx_sent in enumerate(context_sentences):
            string_sim = SequenceMatcher(None, sentence, ctx_sent).ratio()
            semantic_sim = semantic_scores[i] if i < len(semantic_scores) else -1.0

            if semantic_sim < 0:
                hybrid = string_sim
            else:
                hybrid = self.SEMANTIC_WEIGHT * semantic_sim + self.STRING_WEIGHT * string_sim

            if hybrid > best_hybrid:
                best_hybrid = hybrid
                best_source_idx = i

        source = context_sentences[best_source_idx] if best_source_idx >= 0 else None
        return best_hybrid, source

    @staticmethod
    def _classify_confidence(confidence: float) -> str:
        if confidence > 0.8:
            return "high"
        elif confidence >= 0.5:
            return "medium"
        else:
            return "low"

    def _extract_sources(self, knowledge_context: str) -> List[Dict[str, str]]:
        sources = []
        if not knowledge_context:
            return sources

        parts = re.split(r"\n---\n", knowledge_context)
        for part in parts:
            source_match = re.search(r"【(.+?)】", part)
            source_info = source_match.group(1) if source_match else "未知来源"
            content = re.sub(r"^【.+?】\n?", "", part).strip()
            if content:
                sources.append({"source": source_info, "content": content})

        return sources

    def _llm_self_evaluate(self, response: str) -> Dict:
        llm = self._get_llm()
        if llm is None:
            return {
                "likely_hallucination": False,
                "confidence": 0.0,
                "confidence_level": "low",
                "unsupported_claims": [],
                "claim_sources": [],
                "method": "no_llm_fallback",
            }

        try:
            from langchain_core.messages import SystemMessage, HumanMessage

            system_prompt = (
                "你是一个内容可靠性评估专家。请评估以下AI回答的可靠性。"
                "判断标准：\n"
                "1. 是否包含可能不准确的事实性声明\n"
                "2. 是否使用了过于绝对的表述\n"
                "3. 是否包含无法验证的具体数据或引用\n"
                "请以JSON格式返回评估结果，包含以下字段：\n"
                "- reliable: boolean，整体是否可靠\n"
                "- confidence: float 0-1，可靠性置信度\n"
                "- risky_claims: list，可能不可靠的具体声明\n"
                "只返回JSON，不要其他内容。"
            )

            human_prompt = f"请评估以下AI回答的可靠性：\n\n{response[:2000]}"

            result = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt),
            ])

            content = result.content.strip()
            if content.startswith("```"):
                content = re.sub(r"^```\w*\n?", "", content)
                content = re.sub(r"\n?```$", "", content)

            eval_result = json.loads(content)

            confidence = float(eval_result.get("confidence", 0.5))
            confidence_level = self._classify_confidence(confidence)
            risky_claims = eval_result.get("risky_claims", [])

            claim_sources = []
            for claim in risky_claims:
                claim_sources.append({
                    "claim": claim if isinstance(claim, str) else str(claim),
                    "source": None,
                    "similarity": 0.0,
                    "status": "unsupported",
                })

            return {
                "likely_hallucination": not eval_result.get("reliable", True),
                "confidence": confidence,
                "confidence_level": confidence_level,
                "unsupported_claims": [c if isinstance(c, str) else str(c) for c in risky_claims],
                "claim_sources": claim_sources,
                "method": "llm_self_evaluation",
            }
        except json.JSONDecodeError:
            logger.warning("LLM 自我评估返回非JSON格式，降级处理")
            return {
                "likely_hallucination": False,
                "confidence": 0.0,
                "confidence_level": "low",
                "unsupported_claims": [],
                "claim_sources": [],
                "method": "llm_evaluation_parse_failed",
            }
        except Exception as e:
            logger.warning(f"LLM 自我评估失败: {e}")
            return {
                "likely_hallucination": False,
                "confidence": 0.0,
                "confidence_level": "low",
                "unsupported_claims": [],
                "claim_sources": [],
                "method": "llm_evaluation_failed",
            }

    def hallucination_check(self, response: str, knowledge_context: str) -> Dict:
        """幻觉检测：使用语义相似度 + 字符串相似度的混合检测。

        对于知识上下文中没有支撑的声明，标记为可能幻觉。
        无知识库支撑时，使用 LLM 自我评估。

        Returns:
            {
                "likely_hallucination": bool,
                "confidence": float,
                "confidence_level": str,
                "unsupported_claims": list,
                "claim_sources": list,
                "method": str,
            }
        """
        if not response or not response.strip():
            return {
                "likely_hallucination": False,
                "confidence": 0.0,
                "confidence_level": "low",
                "unsupported_claims": [],
                "claim_sources": [],
                "method": "empty_response",
            }

        if not knowledge_context or not knowledge_context.strip():
            return self._llm_self_evaluate(response)

        sources = self._extract_sources(knowledge_context)

        context_entries: List[Dict] = []
        for idx, src in enumerate(sources):
            sentences = self._split_sentences(src["content"])
            for sent in sentences:
                context_entries.append({"sentence": sent, "source_idx": idx})

        context_sentences = [e["sentence"] for e in context_entries]

        if not context_sentences:
            return self._llm_self_evaluate(response)

        response_sentences = self._split_sentences(response)
        if not response_sentences:
            return {
                "likely_hallucination": False,
                "confidence": 0.0,
                "confidence_level": "low",
                "unsupported_claims": [],
                "claim_sources": [],
                "method": "no_sentences",
            }

        unsupported: List[str] = []
        claim_sources: List[Dict] = []
        total_similarity = 0.0

        for sent in response_sentences:
            if len(sent.strip()) < 6:
                continue

            hybrid_score, best_match = self._hybrid_similarity(sent, context_sentences)
            total_similarity += hybrid_score

            source_info = "未知来源"
            if best_match:
                for entry in context_entries:
                    if entry["sentence"] == best_match:
                        src_idx = entry["source_idx"]
                        if src_idx < len(sources):
                            source_info = sources[src_idx]["source"]
                        break

            if hybrid_score < self._hallucination_threshold:
                unsupported.append(sent)
                claim_sources.append({
                    "claim": sent,
                    "source": None,
                    "similarity": round(hybrid_score, 4),
                    "status": "unsupported",
                })
            else:
                claim_sources.append({
                    "claim": sent,
                    "source": source_info,
                    "similarity": round(hybrid_score, 4),
                    "status": "supported",
                })

        checked_count = len([s for s in response_sentences if len(s.strip()) >= 6])
        if checked_count == 0:
            avg_similarity = 1.0
        else:
            avg_similarity = total_similarity / checked_count

        hallucination_ratio = len(unsupported) / max(checked_count, 1)
        confidence = round(min(hallucination_ratio * 1.5, 1.0), 2)
        confidence_level = self._classify_confidence(confidence)

        likely = len(unsupported) > 0 and hallucination_ratio > 0.5

        if confidence_level == "high":
            method = "hybrid_similarity_high_confidence"
        elif confidence_level == "medium":
            method = "hybrid_similarity_medium_confidence"
        else:
            method = "hybrid_similarity_low_confidence"

        return {
            "likely_hallucination": likely,
            "confidence": confidence,
            "confidence_level": confidence_level,
            "unsupported_claims": unsupported,
            "claim_sources": claim_sources,
            "method": method,
        }

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        parts = re.split(r"[。！？；\n]+", text)
        return [p.strip() for p in parts if p.strip()]

    def build_grounding_prompt_suffix(self, knowledge_context: str) -> str:
        """构建基于知识库的约束提示词后缀，用于在生成时约束LLM输出"""
        if not knowledge_context or not knowledge_context.strip():
            return ""
        return (
            "\n\n**重要约束**：\n"
            "1. 你的回答必须优先基于以下知识库内容\n"
            "2. 每个关键论断必须标注来源，格式为[知识库:章节名]\n"
            "3. 如果知识库中没有相关内容，必须明确声明\n"
            f"\n知识库参考内容：\n{knowledge_context[:3000]}"
        )

    @staticmethod
    def _max_similarity(sentence: str, context_sentences: List[str]) -> float:
        if not context_sentences:
            return 0.0
        max_sim = 0.0
        for ctx_sent in context_sentences:
            sim = SequenceMatcher(None, sentence, ctx_sent).ratio()
            if sim > max_sim:
                max_sim = sim
        return max_sim


def get_safety_service() -> ContentSafetyService:
    return ContentSafetyService()


def validate_content(content: str, knowledge_context: str = "") -> Tuple[bool, str]:
    safety = get_safety_service()
    input_result = safety.check_input(content)
    if not input_result["safe"]:
        flagged = input_result["flagged_words"]
        return False, f"内容安全检查未通过: 包含违规内容({', '.join(flagged)})"

    hallucination_result = safety.hallucination_check(content, knowledge_context)
    if hallucination_result.get("unsupported_claims"):
        for claim in hallucination_result["unsupported_claims"]:
            logger.warning(f"幻觉检测警告: 检测到无法验证的声明'{claim}'")

    # 当检测到幻觉时返回更详细的信息
    if hallucination_result.get("likely_hallucination"):
        confidence = hallucination_result.get("confidence", 0)
        confidence_level = hallucination_result.get("confidence_level", "low")
        unsupported_count = len(hallucination_result.get("unsupported_claims", []))
        method = hallucination_result.get("method", "unknown")
        detail = (
            f"幻觉检测警告: 疑似幻觉(置信度={confidence}, 级别={confidence_level}, "
            f"未支撑声明数={unsupported_count}, 检测方法={method})"
        )
        logger.warning(detail)
        return True, f"内容验证通过，但{detail}"

    return True, "内容验证通过"
