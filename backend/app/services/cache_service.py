"""LLM 响应缓存服务 - 基于 LRU + TTL 的内存缓存"""

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

MAX_CACHE_SIZE = 200
DEFAULT_TTL = 30 * 60  # 30 分钟


class _CacheEntry:
    __slots__ = ("response", "expires_at")

    def __init__(self, response: dict, expires_at: float):
        self.response = response
        self.expires_at = expires_at


class LLMCacheService:
    """线程安全的 LRU + TTL 内存缓存"""

    def __init__(self, max_size: int = MAX_CACHE_SIZE, ttl: int = DEFAULT_TTL):
        self._cache: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._max_size = max_size
        self._ttl = ttl
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    # ---- 公共方法 ----

    def get_cached_response(self, key: str) -> Optional[dict]:
        """获取缓存响应，命中且未过期返回 dict，否则返回 None"""
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                self._misses += 1
                return None
            if time.time() > entry.expires_at:
                # 已过期，删除
                del self._cache[key]
                self._misses += 1
                return None
            # LRU：移到末尾表示最近使用
            self._cache.move_to_end(key)
            self._hits += 1
            return entry.response

    def set_cached_response(self, key: str, response: dict) -> None:
        """写入缓存"""
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = _CacheEntry(response, time.time() + self._ttl)
            # 超出容量时淘汰最久未使用的
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

    def compute_cache_key(self, question: str, profile: dict, kb_context: str) -> str:
        """根据问题 + 学生画像摘要 + 知识库上下文哈希 计算缓存键"""
        profile_summary = json.dumps(profile, sort_keys=True, ensure_ascii=False)
        kb_hash = hashlib.md5(kb_context.encode("utf-8")).hexdigest()
        raw = f"{question}||{profile_summary}||{kb_hash}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def clear_cache(self) -> None:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    def get_cache_stats(self) -> Dict[str, Any]:
        """返回缓存统计信息"""
        with self._lock:
            total = self._hits + self._misses
            return {
                "hits": self._hits,
                "misses": self._misses,
                "size": len(self._cache),
                "hit_rate": round(self._hits / total, 4) if total > 0 else 0.0,
                "max_size": self._max_size,
                "ttl_seconds": self._ttl,
            }


# 全局单例
cache_service = LLMCacheService()
