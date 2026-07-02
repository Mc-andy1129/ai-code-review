from __future__ import annotations

import httpx

from app.config import settings


class FeishuNotifier:
    def __init__(self) -> None:
        self.webhook_url = settings.feishu_webhook_url

    async def send_mr_notification(
        self,
        *,
        platform: str,
        title: str,
        author: str,
        mr_url: str,
        action: str,
        summary: str | None = None,
        approved: bool | None = None,
    ) -> None:
        if not self.webhook_url:
            return

        status_emoji = "🔍"
        if action == "review_completed":
            status_emoji = "✅" if approved else "⚠️"
        elif action == "review_started":
            status_emoji = "🚀"
        elif action == "review_failed":
            status_emoji = "❌"

        platform_label = "GitLab" if platform == "gitlab" else "GitHub"

        lines = [
            f"{status_emoji} **{platform_label} Merge Request 通知**",
            "",
            f"**标题**: {title}",
            f"**作者**: {author}",
            f"**状态**: {self._action_label(action, approved)}",
            f"**链接**: {mr_url}",
        ]

        if summary:
            lines.extend(["", f"**审查摘要**: {summary}"])

        content = "\n".join(lines)

        template = "blue"
        if action == "review_completed":
            template = "green" if approved else "orange"
        elif action == "review_failed":
            template = "red"

        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": f"{platform_label} 代码审查"},
                    "template": template,
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {"tag": "lark_md", "content": content},
                    },
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "查看 MR"},
                                "url": mr_url,
                                "type": "primary",
                            }
                        ],
                    },
                ],
            },
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(self.webhook_url, json=payload)
            response.raise_for_status()

    @staticmethod
    def _action_label(action: str, approved: bool | None) -> str:
        labels = {
            "mr_opened": "新建 Merge Request",
            "mr_updated": "更新 Merge Request",
            "review_started": "AI 审查进行中",
            "review_completed": "AI 审查完成" + (" (通过)" if approved else " (需修改)"),
            "review_failed": "AI 审查失败",
        }
        return labels.get(action, action)
