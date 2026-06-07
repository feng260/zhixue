"""
视频生成服务模块

提供基于火山引擎 Seedance API 的视频/动画生成能力，
支持降级策略（API不可用时返回脚本本身）。
"""

import json
import logging
import uuid
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class VideoGenerationService:
    """视频生成服务，调用火山引擎 Seedance API 生成教学视频片段"""

    def __init__(self) -> None:
        self.api_url = settings.VIDEO_GENERATION_API_URL
        self.ak = settings.VOLCENGINE_AK
        self.sk = settings.VOLCENGINE_SK
        self.enabled = settings.VIDEO_GENERATION_ENABLED

    async def generate_video_from_script(
        self,
        script: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        根据教学视频脚本生成视频片段

        Args:
            script: 教学视频脚本，包含 scenes、title 等字段

        Returns:
            包含视频URL或降级结果的字典
        """
        # 检查是否启用视频生成
        if not self.enabled:
            logger.info("视频生成功能未启用，返回降级结果")
            return self._fallback_result(script, reason="视频生成功能未启用")

        # 检查API凭证
        if not self.ak or not self.sk:
            logger.warning("火山引擎API凭证未配置，返回降级结果")
            return self._fallback_result(script, reason="API凭证未配置")

        try:
            # 构建请求参数
            scenes = script.get("scenes", [])
            title = script.get("title", "教学视频")

            # 将脚本转换为视频生成提示词
            prompt = self._script_to_prompt(title, scenes)

            # 调用火山引擎 Seedance API
            result = await self._call_seedance_api(prompt, title)

            if result.get("status") == "success":
                return {
                    "status": "success",
                    "video_url": result.get("video_url", ""),
                    "duration": result.get("duration", 0),
                    "script": script,
                    "task_id": result.get("task_id", ""),
                }

            # API调用失败，降级
            logger.warning(f"视频生成API返回失败: {result.get('message', '未知错误')}")
            return self._fallback_result(script, reason=result.get("message", "API调用失败"))

        except Exception as e:
            logger.error(f"视频生成异常: {e}")
            return self._fallback_result(script, reason=f"生成异常: {str(e)}")

    async def generate_animation_for_concept(
        self,
        concept: str,
        explanation: str,
    ) -> Dict[str, Any]:
        """
        为概念生成概念动画

        Args:
            concept: 概念名称
            explanation: 概念解释

        Returns:
            包含动画视频URL或降级结果的字典
        """
        if not self.enabled:
            logger.info("视频生成功能未启用，返回降级结果")
            return self._fallback_concept_result(concept, explanation, reason="视频生成功能未启用")

        if not self.ak or not self.sk:
            logger.warning("火山引擎API凭证未配置，返回降级结果")
            return self._fallback_concept_result(concept, explanation, reason="API凭证未配置")

        try:
            # 构建概念动画提示词
            prompt = (
                f"请为以下概念生成一段教学动画视频。\n"
                f"概念名称：{concept}\n"
                f"概念解释：{explanation}\n"
                f"要求：动画应直观展示概念的核心原理，使用清晰的图示和标注，"
                f"适合教学场景，时长控制在30-60秒。"
            )

            result = await self._call_seedance_api(prompt, f"概念动画-{concept}")

            if result.get("status") == "success":
                return {
                    "status": "success",
                    "video_url": result.get("video_url", ""),
                    "duration": result.get("duration", 0),
                    "concept": concept,
                    "explanation": explanation,
                    "task_id": result.get("task_id", ""),
                }

            logger.warning(f"概念动画生成API返回失败: {result.get('message', '未知错误')}")
            return self._fallback_concept_result(
                concept, explanation, reason=result.get("message", "API调用失败")
            )

        except Exception as e:
            logger.error(f"概念动画生成异常: {e}")
            return self._fallback_concept_result(concept, explanation, reason=f"生成异常: {str(e)}")

    async def _call_seedance_api(
        self,
        prompt: str,
        title: str = "",
    ) -> Dict[str, Any]:
        """
        调用火山引擎 Seedance 视频生成API

        Args:
            prompt: 视频生成提示词
            title: 视频标题

        Returns:
            API响应结果
        """
        task_id = str(uuid.uuid4())

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                # 提交视频生成任务
                submit_payload = {
                    "req_key": "high_aes",
                    "binary_data_base64": [],
                    "prompt": prompt,
                    "title": title,
                }

                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.ak}",
                }

                submit_url = f"{self.api_url}/2024-12-01/v1/aigc/video_generation/submit"

                response = await client.post(
                    submit_url,
                    json=submit_payload,
                    headers=headers,
                )

                if response.status_code != 200:
                    return {
                        "status": "error",
                        "message": f"API请求失败: HTTP {response.status_code}",
                        "task_id": task_id,
                    }

                resp_data = response.json()

                # 检查提交是否成功
                if resp_data.get("code", -1) != 10000:
                    return {
                        "status": "error",
                        "message": resp_data.get("msg", "提交任务失败"),
                        "task_id": task_id,
                    }

                # 获取任务ID
                api_task_id = resp_data.get("data", {}).get("task_id", task_id)

                # 查询任务结果（简化处理，实际应使用异步轮询）
                query_url = f"{self.api_url}/2024-12-01/v1/aigc/video_generation/query"
                query_payload = {"req_key": "high_aes", "task_id": api_task_id}

                # 最多轮询3次
                for _ in range(3):
                    query_resp = await client.post(
                        query_url,
                        json=query_payload,
                        headers=headers,
                    )

                    if query_resp.status_code != 200:
                        break

                    query_data = query_resp.json()

                    if query_data.get("code") == 10000:
                        task_status = query_data.get("data", {}).get("status", "")

                        if task_status == "succeeded":
                            video_url = query_data.get("data", {}).get("video_url", "")
                            duration = query_data.get("data", {}).get("duration", 0)
                            return {
                                "status": "success",
                                "video_url": video_url,
                                "duration": duration,
                                "task_id": api_task_id,
                            }
                        elif task_status == "failed":
                            return {
                                "status": "error",
                                "message": "视频生成任务失败",
                                "task_id": api_task_id,
                            }
                        # 任务仍在处理中，等待后重试
                        import asyncio
                        await asyncio.sleep(5)

                # 轮询超时，返回降级
                return {
                    "status": "error",
                    "message": "视频生成超时，请稍后查看",
                    "task_id": api_task_id,
                }

        except httpx.TimeoutException:
            return {"status": "error", "message": "API请求超时", "task_id": task_id}
        except httpx.ConnectError:
            return {"status": "error", "message": "无法连接视频生成服务", "task_id": task_id}
        except Exception as e:
            return {"status": "error", "message": f"API调用异常: {str(e)}", "task_id": task_id}

    def _script_to_prompt(
        self,
        title: str,
        scenes: list,
    ) -> str:
        """
        将视频脚本转换为视频生成提示词

        Args:
            title: 视频标题
            scenes: 场景列表

        Returns:
            视频生成提示词
        """
        prompt_parts = [f"教学视频：{title}"]

        for scene in scenes:
            scene_title = scene.get("scene_title", scene.get("title", ""))
            visual = scene.get("visual", scene.get("visual_description", ""))
            narration = scene.get("narration", "")

            if scene_title:
                prompt_parts.append(f"场景：{scene_title}")
            if visual:
                prompt_parts.append(f"画面：{visual}")
            if narration:
                prompt_parts.append(f"解说：{narration}")

        prompt_parts.append(
            "要求：画面清晰专业，适合教学场景，动画流畅自然，"
            "配色简洁大方，文字标注清晰可读。"
        )

        return "\n".join(prompt_parts)

    def _fallback_result(
        self,
        script: Dict[str, Any],
        reason: str = "",
    ) -> Dict[str, Any]:
        """
        生成降级结果（API不可用时返回脚本本身）

        Args:
            script: 原始脚本
            reason: 降级原因

        Returns:
            降级结果字典
        """
        return {
            "status": "fallback",
            "video_url": "",
            "script": script,
            "fallback_reason": reason,
            "message": f"视频生成服务暂不可用（{reason}），已返回视频脚本作为替代",
        }

    def _fallback_concept_result(
        self,
        concept: str,
        explanation: str,
        reason: str = "",
    ) -> Dict[str, Any]:
        """
        生成概念动画降级结果

        Args:
            concept: 概念名称
            explanation: 概念解释
            reason: 降级原因

        Returns:
            降级结果字典
        """
        return {
            "status": "fallback",
            "video_url": "",
            "concept": concept,
            "explanation": explanation,
            "fallback_reason": reason,
            "message": f"动画生成服务暂不可用（{reason}），已返回概念解释作为替代",
        }


# 全局单例
video_generation_service = VideoGenerationService()
