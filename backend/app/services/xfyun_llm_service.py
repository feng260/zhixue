"""科大讯飞星火大模型适配器

提供讯飞星火大模型作为备选LLM，兼容LangChain接口。
赛题要求"开发过程中使用的其他AI辅助工具，需选用科大讯飞相关工具"。
"""
import logging
from typing import Any, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class XfyunSparkLLM:
    """讯飞星火大模型适配器

    封装讯飞星火大模型API，提供与LangChain兼容的接口。
    支持同步和流式调用。
    """

    def __init__(
        self,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> None:
        self._model = model or settings.XFYUN_SPARK_MODEL
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._app_id = settings.XFYUN_APP_ID
        self._api_key = settings.XFYUN_API_KEY
        self._api_secret = settings.XFYUN_API_SECRET
        self._enabled = bool(
            self._app_id and self._api_key and self._api_secret
        )

    @property
    def enabled(self) -> bool:
        return self._enabled

    def invoke(self, messages: List[Any]) -> Any:
        """同步调用讯飞星火大模型（兼容LangChain接口）"""
        if not self._enabled:
            raise RuntimeError("讯飞星火大模型未配置")

        try:
            from spark_ai_sdk import SparkAI
            spark = SparkAI(
                app_id=self._app_id,
                api_key=self._api_key,
                api_secret=self._api_secret,
                model=self._model,
            )

            formatted_messages = self._format_messages(messages)
            response = spark.chat(formatted_messages)

            from langchain_core.messages import AIMessage
            return AIMessage(content=response)
        except ImportError:
            logger.warning("spark_ai_sdk 未安装，尝试使用HTTP API")
            return self._invoke_via_http(messages)
        except Exception as e:
            logger.error(f"讯飞星火调用失败: {e}")
            raise

    def _invoke_via_http(self, messages: List[Any]) -> Any:
        """通过HTTP API调用讯飞星火（降级方案）"""
        import httpx

        formatted = self._format_messages(messages)

        # 使用讯飞开放平台HTTP API
        api_url = f"https://spark-api.xf-yun.com/v1/{self._model}/chat"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }

        payload = {
            "model": self._model,
            "messages": formatted,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
        }

        with httpx.Client(timeout=60.0) as client:
            response = client.post(api_url, json=payload, headers=headers)
            if response.status_code == 200:
                data = response.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                from langchain_core.messages import AIMessage
                return AIMessage(content=content)
            else:
                raise RuntimeError(f"讯飞星火API错误: HTTP {response.status_code}")

    def _format_messages(self, messages: List[Any]) -> List[Dict[str, str]]:
        """将LangChain消息格式转换为讯飞星火格式"""
        formatted = []
        for msg in messages:
            if hasattr(msg, "content"):
                role = "user"
                msg_type = getattr(msg, "type", "")
                if msg_type in ("system", "SystemMessage"):
                    role = "system"
                elif msg_type in ("ai", "assistant", "AIMessage"):
                    role = "assistant"
                formatted.append({"role": role, "content": msg.content})
            elif isinstance(msg, dict):
                formatted.append(msg)
        return formatted


def get_xfyun_llm() -> Optional[XfyunSparkLLM]:
    """获取讯飞星火LLM实例（如果已配置）"""
    if settings.XFYUN_SPARK_ENABLED:
        llm = XfyunSparkLLM()
        if llm.enabled:
            return llm
    return None
