from __future__ import annotations

import logging

from app.config import settings
from app.models import ReviewResult
from app.services.ai_reviewer import AIReviewer
from app.services.feishu import FeishuNotifier
from app.services.github import GitHubClient
from app.services.gitlab import GitLabClient

logger = logging.getLogger(__name__)


class ReviewOrchestrator:
    def __init__(self) -> None:
        self.ai = AIReviewer()
        self.feishu = FeishuNotifier()
        self.gitlab = GitLabClient()
        self.github = GitHubClient()

    async def handle_gitlab_mr(
        self,
        project_id: int | str,
        mr_iid: int,
        action: str = "open",
    ) -> ReviewResult:
        mr = await self.gitlab.get_mr_info(project_id, mr_iid)
        title = mr.get("title", "")
        author = mr.get("author", {}).get("name", "unknown")
        mr_url = mr.get("web_url", "")

        await self.feishu.send_mr_notification(
            platform="gitlab",
            title=title,
            author=author,
            mr_url=mr_url,
            action="mr_opened" if action == "open" else "mr_updated",
        )

        await self.feishu.send_mr_notification(
            platform="gitlab",
            title=title,
            author=author,
            mr_url=mr_url,
            action="review_started",
        )

        try:
            diff = await self.gitlab.get_mr_diff(project_id, mr_iid)
            if len(diff) > settings.max_diff_chars:
                diff = diff[: settings.max_diff_chars] + "\n\n... (diff 已截断)"

            result = await self.ai.review(diff)
            await self.gitlab.post_review(project_id, mr_iid, result)

            await self.feishu.send_mr_notification(
                platform="gitlab",
                title=title,
                author=author,
                mr_url=mr_url,
                action="review_completed",
                summary=result.summary,
                approved=result.approved,
            )
            return result

        except Exception as e:
            logger.exception("GitLab MR review failed: %s", e)
            await self.feishu.send_mr_notification(
                platform="gitlab",
                title=title,
                author=author,
                mr_url=mr_url,
                action="review_failed",
                summary=str(e),
            )
            raise

    async def handle_github_pr(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        action: str = "opened",
    ) -> ReviewResult:
        pr = await self.github.get_pr_info(owner, repo, pr_number)
        title = pr.get("title", "")
        author = pr.get("user", {}).get("login", "unknown")
        pr_url = pr.get("html_url", "")
        commit_sha = pr.get("head", {}).get("sha", "")

        feishu_action = "mr_opened" if action in ("opened", "reopened") else "mr_updated"
        await self.feishu.send_mr_notification(
            platform="github",
            title=title,
            author=author,
            mr_url=pr_url,
            action=feishu_action,
        )

        await self.feishu.send_mr_notification(
            platform="github",
            title=title,
            author=author,
            mr_url=pr_url,
            action="review_started",
        )

        try:
            diff = await self.github.get_pr_diff(owner, repo, pr_number)
            if len(diff) > settings.max_diff_chars:
                diff = diff[: settings.max_diff_chars] + "\n\n... (diff 已截断)"

            result = await self.ai.review(diff)
            await self.github.post_review(owner, repo, pr_number, result, commit_sha)

            await self.feishu.send_mr_notification(
                platform="github",
                title=title,
                author=author,
                mr_url=pr_url,
                action="review_completed",
                summary=result.summary,
                approved=result.approved,
            )
            return result

        except Exception as e:
            logger.exception("GitHub PR review failed: %s", e)
            await self.feishu.send_mr_notification(
                platform="github",
                title=title,
                author=author,
                mr_url=pr_url,
                action="review_failed",
                summary=str(e),
            )
            raise
