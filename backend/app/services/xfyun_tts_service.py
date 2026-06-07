"""
科大讯飞语音合成服务

使用讯飞WebSocket API进行实时语音合成，支持降级策略：
当API不可用时返回None，不影响系统其他功能。
"""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import struct
import time
import uuid
from datetime import datetime
from typing import Optional
from urllib.parse import urlencode, urlparse

import websockets

from app.core.config import settings

logger = logging.getLogger(__name__)

# 讯飞TTS WebSocket API地址
XFYUN_TTS_URL = "wss://tts-api.xfyun.cn/v2/tts"


class XfyunTTSService:
    """科大讯飞语音合成服务"""

    def __init__(self) -> None:
        self._app_id = settings.XFYUN_APP_ID
        self._api_key = settings.XFYUN_API_KEY
        self._api_secret = settings.XFYUN_API_SECRET
        self._enabled = settings.XFYUN_TTS_ENABLED
        self._voice = settings.XFYUN_TTS_VOICE
        self._speed = settings.XFYUN_TTS_SPEED

    @property
    def enabled(self) -> bool:
        """检查讯飞TTS是否启用且配置完整"""
        return (
            self._enabled
            and bool(self._app_id)
            and bool(self._api_key)
            and bool(self._api_secret)
        )

    def _generate_auth_url(self) -> str:
        """
        生成讯飞WebSocket鉴权URL
        使用HMAC-SHA256签名进行鉴权
        """
        url_obj = urlparse(XFYUN_TTS_URL)
        now = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S GMT")

        # 拼接签名原文
        signature_origin = (
            f"host: {url_obj.hostname}\n"
            f"date: {now}\n"
            f"GET {url_obj.path} HTTP/1.1"
        )

        # 使用HMAC-SHA256进行签名
        signature_sha = hmac.new(
            self._api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()

        signature = base64.b64encode(signature_sha).decode("utf-8")

        # 拼接authorization
        authorization_origin = (
            f'api_key="{self._api_key}", '
            f'algorithm="hmac-sha256", '
            f'headers="host date request-line", '
            f'signature="{signature}"'
        )
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode(
            "utf-8"
        )

        # 拼接鉴权参数
        params = {"authorization": authorization, "date": now, "host": url_obj.hostname}

        return f"{XFYUN_TTS_URL}?{urlencode(params)}"

    async def synthesize(self, text: str, voice: Optional[str] = None) -> Optional[bytes]:
        """
        调用讯飞语音合成API，返回音频数据

        Args:
            text: 要合成的文本
            voice: 语音角色，默认使用配置中的角色

        Returns:
            音频数据（PCM格式），失败时返回None
        """
        if not self.enabled:
            logger.debug("讯飞TTS未启用，跳过语音合成")
            return None

        if not text or not text.strip():
            return None

        # 限制文本长度，讯飞TTS单次最大支持8192字符
        text = text.strip()[:8000]

        voice_name = voice or self._voice

        try:
            auth_url = self._generate_auth_url()
            audio_data = bytearray()

            # 构建请求参数
            business_params = {
                "aue": "raw",  # 音频编码：raw=PCM
                "auf": "audio/L16;rate=16000",  # 音频采样率
                "vcn": voice_name,  # 语音角色
                "speed": self._speed,  # 语速
                "volume": 50,  # 音量
                "pitch": 50,  # 音高
                "bgs": 0,  # 背景音
                "tte": "UTF8",  # 文本编码
            }

            data_params = {
                "status": 2,  # 2=一次性发送全部文本
                "text": str(base64.b64encode(text.encode("utf-8")), "utf-8"),
            }

            async with websockets.connect(auth_url) as ws:
                # 发送请求
                request = {
                    "common": {"app_id": self._app_id},
                    "business": business_params,
                    "data": data_params,
                }
                await ws.send(json.dumps(request))

                # 接收音频数据
                while True:
                    try:
                        response = await asyncio.wait_for(ws.recv(), timeout=30)
                    except asyncio.TimeoutError:
                        logger.warning("讯飞TTS接收数据超时")
                        return None

                    response_data = json.loads(response)

                    code = response_data.get("code", -1)
                    if code != 0:
                        error_msg = response_data.get("message", "未知错误")
                        sid = response_data.get("sid", "")
                        logger.error(f"讯飞TTS错误: code={code}, message={error_msg}, sid={sid}")
                        return None

                    # 收集音频数据
                    audio = response_data.get("data", {}).get("audio", "")
                    if audio:
                        audio_data.extend(base64.b64decode(audio))

                    # 判断是否结束
                    status = response_data.get("data", {}).get("status", 1)
                    if status == 2:
                        break

            if not audio_data:
                logger.warning("讯飞TTS未返回音频数据")
                return None

            logger.info(f"讯飞TTS合成成功，音频大小: {len(audio_data)} 字节")
            return bytes(audio_data)

        except Exception as e:
            logger.warning(f"讯飞TTS合成失败: {e}")
            return None

    def save_audio(self, audio_data: bytes, filename: Optional[str] = None) -> Optional[str]:
        """
        将音频数据保存为WAV文件

        Args:
            audio_data: PCM音频数据
            filename: 文件名，默认自动生成

        Returns:
            保存的文件路径，失败时返回None
        """
        if not audio_data:
            return None

        try:
            # 确保TTS目录存在
            tts_dir = os.path.join(settings.UPLOAD_DIR, "tts")
            os.makedirs(tts_dir, exist_ok=True)

            # 生成文件名
            if not filename:
                filename = f"tts_{uuid.uuid4().hex[:12]}_{int(time.time())}.wav"

            if not filename.endswith(".wav"):
                filename += ".wav"

            filepath = os.path.join(tts_dir, filename)

            # 将PCM数据转换为WAV格式
            wav_data = self._pcm_to_wav(audio_data, sample_rate=16000, channels=1, bits_per_sample=16)

            with open(filepath, "wb") as f:
                f.write(wav_data)

            logger.info(f"音频文件已保存: {filepath}")
            return filepath

        except Exception as e:
            logger.warning(f"保存音频文件失败: {e}")
            return None

    @staticmethod
    def _pcm_to_wav(
        pcm_data: bytes,
        sample_rate: int = 16000,
        channels: int = 1,
        bits_per_sample: int = 16,
    ) -> bytes:
        """
        将PCM数据转换为WAV格式

        Args:
            pcm_data: PCM音频数据
            sample_rate: 采样率
            channels: 声道数
            bits_per_sample: 位深度

        Returns:
            WAV格式的音频数据
        """
        byte_rate = sample_rate * channels * bits_per_sample // 8
        block_align = channels * bits_per_sample // 8
        data_size = len(pcm_data)

        # WAV文件头
        wav_header = struct.pack(
            "<4sI4s4sIHHIIHH4sI",
            b"RIFF",  # ChunkID
            36 + data_size,  # ChunkSize
            b"WAVE",  # Format
            b"fmt ",  # Subchunk1ID
            16,  # Subchunk1Size (PCM)
            1,  # AudioFormat (PCM=1)
            channels,  # NumChannels
            sample_rate,  # SampleRate
            byte_rate,  # ByteRate
            block_align,  # BlockAlign
            bits_per_sample,  # BitsPerSample
            b"data",  # Subchunk2ID
            data_size,  # Subchunk2Size
        )

        return wav_header + pcm_data


# 全局单例
xfyun_tts_service = XfyunTTSService()
