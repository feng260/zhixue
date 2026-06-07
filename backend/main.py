import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import init_db
from app.api.chat import router as chat_router
from app.api.profile import router as profile_router
from app.api.resources import router as resources_router
from app.api.learning_path import router as learning_path_router
from app.api.tutoring import router as tutoring_router
from app.api.evaluation import router as evaluation_router
from app.api.auth import router as auth_router
from app.api.knowledge import router as knowledge_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("data", exist_ok=True)
    os.makedirs("data/resources", exist_ok=True)
    os.makedirs(settings.CHROMA_PERSIST_DIR, exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "avatars"), exist_ok=True)

    await init_db()

    print(f"[智学] 系统启动完成")
    print(f"[智学] 数据库路径: {settings.DATABASE_URL}")
    print(f"[智学] ChromaDB路径: {settings.CHROMA_PERSIST_DIR}")
    print(f"[智学] OpenAI模型: {settings.OPENAI_MODEL}")
    print(f"[智学] 已注册课程: {settings.SUPPORTED_COURSES}")

    yield

    print("[智学] 系统关闭")


app = FastAPI(
    title="智学 - 多智能体个性化学习系统",
    description="基于多智能体架构的个性化学习平台API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(profile_router)
app.include_router(resources_router)
app.include_router(learning_path_router)
app.include_router(tutoring_router)
app.include_router(evaluation_router)
app.include_router(knowledge_router)

app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "service": "智学 - 多智能体个性化学习系统",
        "version": "1.0.0",
        "supported_courses": settings.SUPPORTED_COURSES,
        "resource_types": settings.ALLOWED_RESOURCE_TYPES,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )