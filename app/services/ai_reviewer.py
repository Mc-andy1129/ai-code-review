from __future__ import annotations

import httpx

from app.config import settings
from app.models import ReviewResult, build_review_prompt, parse_ai_response


class AIReviewer:
    def __init__(self) -> None:
        self.base_url = settings.ai_api_base.rstrip("/")
        self.api_key = settings.ai_api_key
        self.model = settings.ai_model

    async def review(self, diff: str) -> ReviewResult:
        if not self.api_key:
            raise ValueError("AI_API_KEY 未配置")

        messages = build_review_prompt(diff, settings.review_language)

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.2,
                },
            )
            response.raise_for_status()
            data = response.json()

        content = data["choices"][0]["message"]["content"]
        return parse_ai_response(content)
