from pydantic_settings import BaseSettings
from typing import List
import secrets
import warnings


class Settings(BaseSettings):
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o"

    EMBEDDING_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_MODEL: str = "BAAI/bge-large-zh-v1"

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/zhixue.db"
    CHROMA_PERSIST_DIR: str = "./data/chroma"

    MAX_WORKERS: int = 5

    SECRET_KEY: str = ""
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_MAX_LENGTH: int = 128
    USERNAME_MIN_LENGTH: int = 3
    USERNAME_MAX_LENGTH: int = 32

    SUPPORTED_COURSES: List[str] = []

    UPLOAD_DIR: str = "./data/uploads"
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_UPLOAD_EXTENSIONS: List[str] = [
        ".txt", ".md", ".pdf", ".docx", ".csv", ".json",
    ]

    SENSITIVE_WORDS_PATH: str = ""

    ALLOWED_RESOURCE_TYPES: List[str] = [
        "doc",
        "mindmap",
        "exercise",
        "reading",
        "video",
        "code",
        "ppt",
    ]

    ALLOWED_COGNITIVE_STYLES: List[str] = [
        "visual",
        "auditory",
        "reading",
        "kinesthetic",
    ]

    ALLOWED_LEARNING_PACE: List[str] = ["slow", "moderate", "fast"]

    MIN_DIFFICULTY: int = 1
    MAX_DIFFICULTY: int = 5

    HALLUCINATION_CHECK_ENABLED: bool = True
    SENSITIVE_FILTER_ENABLED: bool = True

    # 视频生成相关配置（火山引擎 Seedance）
    VOLCENGINE_AK: str = ""
    VOLCENGINE_SK: str = ""
    VIDEO_GENERATION_ENABLED: bool = False
    VIDEO_GENERATION_API_URL: str = "https://visual.volcengineapi.com"

    # 科大讯飞配置
    XFYUN_APP_ID: str = ""
    XFYUN_API_KEY: str = ""
    XFYUN_API_SECRET: str = ""
    XFYUN_TTS_ENABLED: bool = False
    XFYUN_TTS_VOICE: str = "xiaoyan"
    XFYUN_TTS_SPEED: int = 50

    # 科大讯飞星火大模型配置
    XFYUN_SPARK_ENABLED: bool = False
    XFYUN_SPARK_MODEL: str = "generalv3.5"

    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3001", "http://127.0.0.1:3001"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def model_post_init(self, __context):
        if not self.SECRET_KEY:
            self.SECRET_KEY = secrets.token_urlsafe(32)
            warnings.warn(
                "SECRET_KEY 未设置，已自动生成随机密钥。"
                "服务重启后所有已登录用户将需要重新登录。"
                "请在 .env 中配置 SECRET_KEY 以确保稳定性。"
            )
        if not self.JWT_SECRET_KEY:
            self.JWT_SECRET_KEY = secrets.token_urlsafe(32)
            warnings.warn(
                "JWT_SECRET_KEY 未设置，已自动生成随机密钥。"
                "服务重启后所有已登录用户将需要重新登录。"
                "请在 .env 中配置 JWT_SECRET_KEY 以确保稳定性。"
            )
        if "change-in-production" in self.SECRET_KEY or "change-in-production" in self.JWT_SECRET_KEY:
            warnings.warn("检测到默认密钥，请在生产环境中更换 SECRET_KEY 和 JWT_SECRET_KEY！")


settings = Settings()
