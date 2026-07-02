from __future__ import annotations

import logging

from fastapi import FastAPI

from app.config import settings
from app.routes.webhook import router as webhook_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="AI Code Review Agent",
    description="GitLab/GitHub MR 自动 AI 代码审查 + 飞书通知",
    version="1.0.0",
)

app.include_router(webhook_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "platform": settings.platform}
