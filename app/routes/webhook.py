from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.config import settings
from app.services.review import ReviewOrchestrator

logger = logging.getLogger(__name__)
router = APIRouter()
orchestrator = ReviewOrchestrator()

GITLAB_REVIEW_ACTIONS = {"open", "update", "reopen"}
GITHUB_REVIEW_ACTIONS = {"opened", "synchronize", "reopened"}


def verify_gitlab_token(token: str | None) -> None:
    if settings.webhook_secret and token != settings.webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid GitLab webhook token")


def verify_github_signature(body: bytes, signature: str | None) -> None:
    if not settings.webhook_secret:
        return
    if not signature:
        raise HTTPException(status_code=403, detail="Missing GitHub signature")

    expected = "sha256=" + hmac.new(
        settings.webhook_secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=403, detail="Invalid GitHub signature")


@router.post("/webhook/gitlab")
async def gitlab_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_gitlab_token: str | None = Header(None),
) -> dict[str, str]:
    verify_gitlab_token(x_gitlab_token)

    payload: dict[str, Any] = await request.json()
    event = payload.get("object_kind") or payload.get("event_type")

    if event != "merge_request":
        return {"status": "ignored", "reason": f"event={event}"}

    attrs = payload.get("object_attributes", {})
    action = attrs.get("action", "")
    state = attrs.get("state", "")

    if action not in GITLAB_REVIEW_ACTIONS or state != "opened":
        return {"status": "ignored", "reason": f"action={action}, state={state}"}

    project = payload.get("project", {})
    project_id = project.get("id")
    mr_iid = attrs.get("iid")

    if not project_id or not mr_iid:
        raise HTTPException(status_code=400, detail="Missing project_id or mr_iid")

    background_tasks.add_task(orchestrator.handle_gitlab_mr, project_id, mr_iid, action)
    logger.info("GitLab MR review queued: project=%s mr=!%s action=%s", project_id, mr_iid, action)

    return {"status": "accepted", "project_id": str(project_id), "mr_iid": str(mr_iid)}


@router.post("/webhook/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str | None = Header(None),
    x_github_event: str | None = Header(None),
) -> dict[str, str]:
    body = await request.body()
    verify_github_signature(body, x_hub_signature_256)

    import json

    payload: dict[str, Any] = json.loads(body)

    if x_github_event != "pull_request":
        return {"status": "ignored", "reason": f"event={x_github_event}"}

    action = payload.get("action", "")
    pr = payload.get("pull_request", {})
    state = pr.get("state", "")

    if action not in GITHUB_REVIEW_ACTIONS or state != "open":
        return {"status": "ignored", "reason": f"action={action}, state={state}"}

    repo = payload.get("repository", {})
    owner = repo.get("owner", {}).get("login", "")
    repo_name = repo.get("name", "")
    pr_number = pr.get("number")

    if not owner or not repo_name or not pr_number:
        raise HTTPException(status_code=400, detail="Missing repository or PR info")

    background_tasks.add_task(
        orchestrator.handle_github_pr, owner, repo_name, pr_number, action
    )
    logger.info("GitHub PR review queued: %s/%s#%s action=%s", owner, repo_name, pr_number, action)

    return {
        "status": "accepted",
        "repo": f"{owner}/{repo_name}",
        "pr_number": str(pr_number),
    }
