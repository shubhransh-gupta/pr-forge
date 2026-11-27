"""
Git and GitHub PR comment/commit operations for PR Forge.
"""

import os
from pathlib import Path
import subprocess
from typing import Optional, Tuple
import requests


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


def post_pr_comment(
    repo_slug: str,
    pr_number: int,
    body: str,
    github_token: Optional[str] = None,
) -> bool:
    """Post a structured completion/audit summary comment onto a GitHub PR."""
    token = github_token or os.getenv("GITHUB_TOKEN")
    if token:
        resp = requests.post(
            f"https://api.github.com/repos/{repo_slug}/issues/{pr_number}/comments",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
            json={"body": body},
            timeout=20,
        )
        return resp.ok

    res = subprocess.run(
        ["gh", "pr", "comment", str(pr_number), "--repo", repo_slug, "--body", body],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return res.returncode == 0
