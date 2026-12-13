"""
Git and GitHub PR bot comment/commit operations for PR Forge.
"""

import os
from pathlib import Path
import subprocess
from typing import Optional, Tuple
import requests


BOT_COMMENT_MARKER = "<!-- pr-forge-bot -->"
BOT_ICON_URL = "https://raw.githubusercontent.com/shubhransh-gupta/pr-forge/main/assets/pr-forge-icon.svg"


class GitRepo:
    """Wrapper around git and GitHub PR integration."""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path

    def _run(self, args: list) -> Tuple[int, str, str]:
        res = subprocess.run(
            ["git"] + args,
            cwd=str(self.repo_path),
            capture_output=True,
            text=True,
        )
        return res.returncode, res.stdout, res.stderr

    def is_git_repo(self) -> bool:
        code, out, _ = self._run(["rev-parse", "--is-inside-work-tree"])
        return code == 0 and "true" in out

    def get_diff(self, max_chars: int = 8000) -> str:
        _, out, _ = self._run(["diff"])
        if len(out) > max_chars:
            return out[:max_chars] + "\n...[diff truncated]..."
        return out

    def get_changed_files(self) -> list:
        _, out, _ = self._run(["status", "--short"])
        files = []
        for line in out.splitlines():
            if len(line) > 3:
                files.append(line[3:].strip())
        return files

    def create_and_checkout_branch(self, branch_name: str) -> bool:
        code, _, _ = self._run(["checkout", "-b", branch_name])
        if code != 0:
            code, _, _ = self._run(["checkout", branch_name])
        return code == 0

    def stage_all_and_commit(self, message: str) -> bool:
        self._run(["add", "-A"])
        code, _, _ = self._run(["commit", "-m", message])
        return code == 0

    def current_branch(self) -> str:
        _, out, _ = self._run(["rev-parse", "--abbrev-ref", "HEAD"])
        return out.strip()

    def push_head(self, remote_url: str, target_branch: str) -> bool:
        code, _, _ = self._run(["push", remote_url, f"HEAD:{target_branch}"])
        return code == 0


def open_pull_request(
    repo_slug: str,
    head_branch: str,
    base_branch: str,
    title: str,
    body: str,
    github_token: Optional[str] = None,
) -> Optional[str]:
    """Open (or reuse existing) Pull Request from a forged branch and return its HTML URL."""
    import sys
    token = github_token or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    err_msg = ""
    if token:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "PR-Forge-Bot",
        }
        try:
            resp = requests.post(
                f"https://api.github.com/repos/{repo_slug}/pulls",
                headers=headers,
                json={"title": title, "head": head_branch, "base": base_branch, "body": body},
                timeout=20,
            )
            if resp.ok:
                return resp.json().get("html_url")
            err_msg = f"HTTP {resp.status_code}: {resp.text}"
        except Exception as exc:
            err_msg = str(exc)

    env = os.environ.copy()
    if token:
        env["GH_TOKEN"] = token
        env["GITHUB_TOKEN"] = token
    res = subprocess.run(
        ["gh", "pr", "create", "--repo", repo_slug, "--head", head_branch, "--base", base_branch, "--title", title, "--body", body],
        capture_output=True,
        text=True,
        timeout=20,
        env=env,
    )
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()

    # If a PR for this branch already exists, return its URL gracefully
    import re
    combined_output = f"{res.stdout}\n{res.stderr}"
    existing_match = re.search(r"https://github\.com/[^\s]+/pull/\d+", combined_output)
    if existing_match:
        return existing_match.group(0)

    if err_msg or res.stderr:
        print(f"[PR Forge] Note: PR creation info: {err_msg} | {res.stderr.strip()}", file=sys.stderr)
    return None


def format_pr_bot_comment(body_markdown: str) -> str:
    """Wrap any PR Forge report in a branded PR Forge Bot header and footer."""
    stripped = body_markdown.strip()
    if BOT_COMMENT_MARKER in stripped:
        return stripped
    return (
        f"{BOT_COMMENT_MARKER}\n"
        f'<p><img src="{BOT_ICON_URL}" width="36" height="36" align="left" alt="PR Forge Bot" /></p>\n\n'
        f"### 🤖 PR Forge Bot\n"
        f"<sub>Autonomous PR-to-Code Agent • Xcode 27 & Zero-Bloat Swift</sub>\n\n"
        f"---\n\n"
        f"{stripped}\n\n"
        f"---\n"
        f"<sub>⚡ Automated response from **PR Forge Bot** • "
        f"[Install PR Forge](https://github.com/shubhransh-gupta/pr-forge) from GitHub Marketplace</sub>\n"
    )


def post_pr_comment(
    repo_slug: str,
    pr_number: int,
    body: str,
    github_token: Optional[str] = None,
) -> bool:
    """Create or update the PR Forge Bot comment on a GitHub Pull Request."""
    formatted = format_pr_bot_comment(body)
    token = github_token or os.getenv("GITHUB_TOKEN")
    if token:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        }
        list_url = f"https://api.github.com/repos/{repo_slug}/issues/{pr_number}/comments"
        try:
            existing = requests.get(list_url, headers=headers, timeout=20)
            if existing.ok:
                for comment in existing.json():
                    if BOT_COMMENT_MARKER in (comment.get("body") or ""):
                        cid = comment["id"]
                        patch_resp = requests.patch(
                            f"https://api.github.com/repos/{repo_slug}/issues/comments/{cid}",
                            headers=headers,
                            json={"body": formatted},
                            timeout=20,
                        )
                        return patch_resp.ok
        except Exception:
            pass

        resp = requests.post(
            list_url,
            headers=headers,
            json={"body": formatted},
            timeout=20,
        )
        return resp.ok

    res = subprocess.run(
        ["gh", "pr", "comment", str(pr_number), "--repo", repo_slug, "--body", formatted],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return res.returncode == 0


def enable_pr_auto_merge(
    repo_slug: str,
    pr_number: int,
    github_token: Optional[str] = None,
    merge_method: str = "squash",
) -> bool:
    """Enable GitHub auto-merge on a PR when Readiness Score & checks pass."""
    token = github_token or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    env = os.environ.copy()
    if token:
        env["GH_TOKEN"] = token
        env["GITHUB_TOKEN"] = token
    flag = "--squash" if merge_method == "squash" else "--merge"
    try:
        res = subprocess.run(
            ["gh", "pr", "merge", str(pr_number), "--repo", repo_slug, "--auto", flag],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        return res.returncode == 0
    except Exception:
        return False
