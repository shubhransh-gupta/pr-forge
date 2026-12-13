"""
Inline PR review-comment fetcher, contextual snippet extractor, and thread responder.
"""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests


@dataclass
class ReviewCommentThread:
    comment_id: int
    path: str
    line: Optional[int]
    author: str
    body: str
    diff_hunk: str = ""
    in_reply_to_id: Optional[int] = None


def fetch_pr_review_comments(
    repo_slug: str,
    pr_number: int,
    github_token: Optional[str] = None,
) -> List[ReviewCommentThread]:
    """Fetch top-level inline review comments on a PR that have not yet been replied to by PR Forge."""
    token = github_token or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if not token or not repo_slug or not pr_number:
        return []

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "PR-Forge-Bot",
    }
    url = f"https://api.github.com/repos/{repo_slug}/pulls/{pr_number}/comments"
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if not resp.ok:
            return []
        raw_comments = resp.json()
    except Exception:
        return []

    replied_ids = set()
    for c in raw_comments:
        parent_id = c.get("in_reply_to_id")
        body = c.get("body") or ""
        if parent_id and ("PR Forge" in body or "pr-forge" in body.lower()):
            replied_ids.add(parent_id)

    threads: List[ReviewCommentThread] = []
    for c in raw_comments:
        if c.get("in_reply_to_id"):
            continue
        cid = int(c.get("id", 0))
        if cid in replied_ids:
            continue
        user = (c.get("user") or {}).get("login", "reviewer")
        if user.endswith("[bot]"):
            continue
        threads.append(
            ReviewCommentThread(
                comment_id=cid,
                path=str(c.get("path") or ""),
                line=c.get("line") or c.get("original_line"),
                author=str(user),
                body=str(c.get("body") or ""),
                diff_hunk=str(c.get("diff_hunk") or ""),
            )
        )
    return threads


def extract_line_window(repo_dir: Path, rel_path: str, center_line: Optional[int], radius: int = 20) -> str:
    """Read a focused window of lines around an inline review comment."""
    target = (repo_dir / rel_path).resolve()
    try:
        target.relative_to(repo_dir.resolve())
    except ValueError:
        return ""
    if not target.is_file():
        return ""
    lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    if center_line is None:
        return "\n".join(f"L{i+1}: {l}" for i, l in enumerate(lines[:60]))
    start = max(1, center_line - radius)
    end = min(len(lines), center_line + radius)
    return "\n".join(f"L{idx}: {lines[idx - 1]}" for idx in range(start, end + 1))


def reply_to_review_comment(
    repo_slug: str,
    pr_number: int,
    comment_id: int,
    body: str,
    github_token: Optional[str] = None,
) -> bool:
    """Post an inline reply to a specific PR review comment thread."""
    token = github_token or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if not token or not repo_slug or not pr_number:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "PR-Forge-Bot",
    }
    url = f"https://api.github.com/repos/{repo_slug}/pulls/{pr_number}/comments/{comment_id}/replies"
    try:
        resp = requests.post(url, headers=headers, json={"body": body}, timeout=20)
        return resp.ok
    except Exception:
        return False


def format_review_context_prompt(repo_dir: Path, threads: List[ReviewCommentThread]) -> str:
    """Build a compact prompt block for all pending inline review comments."""
    if not threads:
        return ""
    sections = ["## Pending Inline PR Review Comments"]
    for t in threads[:10]:
        window = extract_line_window(repo_dir, t.path, t.line)
        sections.append(
            f"### Thread #{t.comment_id} by @{t.author} on `{t.path}` (L{t.line or '?'})\n"
            f"Reviewer asked: {t.body}\n"
            f"Code window:\n```\n{window}\n```"
        )
    return "\n\n".join(sections)
