import logging
import os
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.core.database import init_db, close_db
from app.api import auth, chat, profile, resources, learning_path, evaluation, tutoring, knowledge, behavior, knowledge_graph, srs, cat, knowledge_tracing, subscription
from app.services.behavior_service import shutdown_behavior_tracker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: dict = defaultdict(list)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/docs", "/openapi.json"):
            return await call_next(request)
        client_ip = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        if not client_ip:
            client_ip = request.headers.get("X-Real-IP", "")
        if not client_ip:
            client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        self.requests[client_ip] = [
            t for t in self.requests[client_ip]
            if now - t < self.window_seconds
        ]

        if len(self.requests[client_ip]) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"detail": "请求过于频繁，请稍后再试"},
            )

        self.requests[client_ip].append(now)
        response = await call_next(request)
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database...")
    await init_db()
    logger.info("Database initialized.")
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "avatars"), exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "tts"), exist_ok=True)
    yield
    logger.info("Shutting down behavior tracker...")
    shutdown_behavior_tracker()
    logger.info("Closing database connection...")
    await close_db()
    logger.info("Database connection closed.")


app = FastAPI(
    title="智学平台 API",
    description="多智能体智能学习系统后端API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware, max_requests=120, window_seconds=60)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(profile.router)
app.include_router(resources.router)
app.include_router(learning_path.router)
app.include_router(evaluation.router)
app.include_router(tutoring.router)
app.include_router(knowledge.router)
app.include_router(behavior.router)
app.include_router(knowledge_graph.router)
app.include_router(srs.router)
app.include_router(cat.router)
app.include_router(knowledge_tracing.router)
app.include_router(subscription.router)

app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


@app.get("/")
async def root():
    return {"message": "智学平台 API 运行中", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    checks = {"status": "healthy", "database": "unknown", "version": "1.0.0"}
    try:
        from app.core.database import async_session_maker
        async with async_session_maker() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "connected"
    except Exception as e:
        checks["status"] = "degraded"
        checks["database"] = f"error: {str(e)[:100]}"
    return checks
