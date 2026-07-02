from __future__ import annotations

import httpx

from app.config import settings
from app.models import ReviewComment, ReviewResult


class GitLabClient:
    def __init__(self) -> None:
        self.base_url = settings.gitlab_url.rstrip("/")
        self.token = settings.gitlab_token

    def _headers(self) -> dict[str, str]:
        return {"PRIVATE-TOKEN": self.token}

    async def get_mr_diff(self, project_id: int | str, mr_iid: int) -> str:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}/changes",
                headers=self._headers(),
            )
            response.raise_for_status()
            data = response.json()

        parts: list[str] = []
        for change in data.get("changes", []):
            old_path = change.get("old_path", "")
            new_path = change.get("new_path", "")
            diff = change.get("diff", "")
            parts.append(f"--- a/{old_path}\n+++ b/{new_path}\n{diff}")

        return "\n\n".join(parts)

    async def get_mr_info(self, project_id: int | str, mr_iid: int) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}",
                headers=self._headers(),
            )
            response.raise_for_status()
            return response.json()

    async def post_summary_note(self, project_id: int | str, mr_iid: int, body: str) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}/notes",
                headers=self._headers(),
                json={"body": body},
            )
            response.raise_for_status()

    async def post_line_comment(
        self,
        project_id: int | str,
        mr_iid: int,
        comment: ReviewComment,
        base_sha: str,
        start_sha: str,
        head_sha: str,
    ) -> None:
        severity_icon = {
            "error": "🔴",
            "warning": "🟡",
            "info": "🔵",
            "suggestion": "💡",
        }.get(comment.severity, "💬")

        body = f"{severity_icon} **AI Review** ({comment.severity})\n\n{comment.body}"

        position = {
            "base_sha": base_sha,
            "start_sha": start_sha,
            "head_sha": head_sha,
            "position_type": "text",
            "new_path": comment.file_path,
            "old_path": comment.file_path,
            "new_line": comment.line,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}/discussions",
                headers=self._headers(),
                json={"body": body, "position": position},
            )
            # 行号不匹配时降级为普通评论
            if response.status_code == 400:
                await self.post_summary_note(
                    project_id,
                    mr_iid,
                    f"**{comment.file_path}:{comment.line}**\n\n{body}",
                )
                return
            response.raise_for_status()

    async def post_review(self, project_id: int | str, mr_iid: int, result: ReviewResult) -> None:
        mr = await self.get_mr_info(project_id, mr_iid)
        diff_refs = mr.get("diff_refs", {})
        base_sha = diff_refs.get("base_sha", "")
        start_sha = diff_refs.get("start_sha", "")
        head_sha = diff_refs.get("head_sha", "")

        status = "✅ 建议合并" if result.approved else "⚠️ 建议修改后再合并"
        summary_body = f"""## 🤖 AI 代码审查报告

{status}

### 摘要
{result.summary}

---
*由 AI 自动审查生成，共 {len(result.comments)} 条行级评论*"""

        await self.post_summary_note(project_id, mr_iid, summary_body)

        for comment in result.comments:
            if base_sha and head_sha:
                await self.post_line_comment(
                    project_id, mr_iid, comment, base_sha, start_sha, head_sha
                )
            else:
                await self.post_summary_note(
                    project_id,
                    mr_iid,
                    f"**{comment.file_path}:{comment.line}** ({comment.severity})\n\n{comment.body}",
                )
