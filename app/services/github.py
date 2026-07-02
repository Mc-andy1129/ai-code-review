from __future__ import annotations

import httpx

from app.config import settings
from app.models import ReviewComment, ReviewResult


class GitHubClient:
    def __init__(self) -> None:
        self.token = settings.github_token
        self.api_base = "https://api.github.com"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}/pulls/{pr_number}",
                headers={**self._headers(), "Accept": "application/vnd.github.diff"},
            )
            response.raise_for_status()
            return response.text

    async def get_pr_info(self, owner: str, repo: str, pr_number: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}/pulls/{pr_number}",
                headers=self._headers(),
            )
            response.raise_for_status()
            return response.json()

    async def get_pr_files(self, owner: str, repo: str, pr_number: int) -> list[dict]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}/pulls/{pr_number}/files",
                headers=self._headers(),
            )
            response.raise_for_status()
            return response.json()

    async def post_review(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        result: ReviewResult,
        commit_sha: str,
    ) -> None:
        comments_payload = []
        for comment in result.comments:
            severity_icon = {
                "error": "🔴",
                "warning": "🟡",
                "info": "🔵",
                "suggestion": "💡",
            }.get(comment.severity, "💬")

            comments_payload.append(
                {
                    "path": comment.file_path,
                    "line": comment.line,
                    "side": "RIGHT",
                    "body": f"{severity_icon} **AI Review** ({comment.severity})\n\n{comment.body}",
                }
            )

        event = "APPROVE" if result.approved else "COMMENT"
        body = f"""## 🤖 AI 代码审查报告

### 摘要
{result.summary}

---
*由 AI 自动审查生成，共 {len(result.comments)} 条行级评论*"""

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.api_base}/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                headers=self._headers(),
                json={
                    "commit_id": commit_sha,
                    "body": body,
                    "event": event,
                    "comments": comments_payload,
                },
            )
            # 行级评论失败时降级为仅发 summary
            if response.status_code == 422 and comments_payload:
                await client.post(
                    f"{self.api_base}/repos/{owner}/{repo}/issues/{pr_number}/comments",
                    headers=self._headers(),
                    json={"body": body},
                )
                return
            response.raise_for_status()
