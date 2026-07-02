from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


@dataclass
class ReviewComment:
    file_path: str
    line: int
    body: str
    severity: str = "info"  # error | warning | info | suggestion


@dataclass
class ReviewResult:
    summary: str
    comments: list[ReviewComment]
    approved: bool = True


def parse_ai_response(raw: str) -> ReviewResult:
    """从 AI 返回文本中解析 JSON 格式的审查结果。"""
    text = raw.strip()

    # 尝试提取 markdown 代码块中的 JSON
    code_block = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if code_block:
        text = code_block.group(1).strip()

    # 尝试找到 JSON 对象
    json_match = re.search(r"\{[\s\S]*\}", text)
    if json_match:
        text = json_match.group(0)

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return ReviewResult(
            summary=text[:2000],
            comments=[],
            approved=True,
        )

    comments: list[ReviewComment] = []
    for item in data.get("comments", []):
        if not isinstance(item, dict):
            continue
        file_path = item.get("file") or item.get("file_path") or ""
        line = item.get("line") or item.get("line_number") or 0
        body = item.get("body") or item.get("message") or item.get("comment") or ""
        if file_path and body:
            comments.append(
                ReviewComment(
                    file_path=str(file_path),
                    line=int(line) if line else 1,
                    body=str(body),
                    severity=str(item.get("severity", "info")),
                )
            )

    return ReviewResult(
        summary=str(data.get("summary", "审查完成")),
        approved=bool(data.get("approved", True)),
        comments=comments,
    )


def build_review_prompt(diff: str, language: str = "zh") -> list[dict[str, str]]:
    lang_instruction = (
        "请用中文回复。"
        if language == "zh"
        else "Please respond in English."
    )

    system_prompt = f"""你是一位资深代码审查专家。请仔细审查以下代码变更(diff)，找出潜在问题并给出建设性建议。

{lang_instruction}

你必须以严格的 JSON 格式返回结果，不要包含任何其他文字：
{{
  "summary": "整体审查摘要，2-5句话",
  "approved": true或false,
  "comments": [
    {{
      "file": "文件路径",
      "line": 行号(整数，指变更后的新文件行号),
      "severity": "error|warning|info|suggestion",
      "body": "具体审查意见"
    }}
  ]
}}

审查重点：
- 逻辑错误与边界条件
- 安全漏洞（SQL注入、XSS、敏感信息泄露等）
- 性能问题
- 代码可读性与可维护性
- 是否符合最佳实践

如果代码质量良好，comments 可以为空数组，approved 设为 true。
只评论 diff 中实际变更的代码行。"""

    user_prompt = f"请审查以下代码 diff：\n\n```diff\n{diff}\n```"

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
