"""
Configuration for PR Forge supporting multi-provider LLMs, GitHub PRs, Figma, and Xcode 27 skills.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def load_env() -> None:
    """Load nearby .env / .env.local if present without overriding existing env vars."""
    candidates = [
        Path.cwd() / ".env",
        Path.cwd() / ".env.local",
        Path.home() / ".config" / "pr-forge" / ".env",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        try:
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key, val = key.strip(), val.strip().strip("'\"")
                    if key and key not in os.environ:
                        os.environ[key] = val
            break
        except OSError:
            pass


load_env()


@dataclass
class ForgeConfig:
    """Runtime settings for a PR Forge run."""

    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    figma_token: Optional[str] = None
    github_token: Optional[str] = None
    max_iterations: int = 6
    test_command: Optional[str] = None
    timeout_per_run: int = 90
    target_repo_dir: Path = field(default_factory=Path.cwd)
    create_branch: bool = False
    branch_prefix: str = "forge/pr"
    auto_commit: bool = False
    post_pr_comment: bool = False
    token_budget: int = 24000
    enforce_concise_swift: bool = True
    verify_only: bool = False
    enable_smokecode_gate: bool = True
    respond_to_reviews: bool = True
    swarm_mode: bool = False
    auto_merge: bool = False
    readiness_threshold: int = 85
    visual_cmd: Optional[str] = None

    def __post_init__(self) -> None:
        if not self.figma_token:
            self.figma_token = os.getenv("FIGMA_TOKEN")
        if not self.github_token:
            self.github_token = os.getenv("GITHUB_TOKEN")

    def validate(self) -> None:
        """Ensure at least one LLM credential or custom base_url is configured unless verify_only."""
        if self.verify_only:
            return
        available = [
            self.api_key,
            os.getenv("GEMINI_API_KEY"),
            os.getenv("OPENAI_API_KEY"),
            os.getenv("ANTHROPIC_API_KEY"),
            os.getenv("OPENROUTER_API_KEY"),
            os.getenv("DEEPSEEK_API_KEY"),
            os.getenv("NVIDIA_API_KEY"),
            self.base_url,
        ]
        if not any(available):
            raise ValueError(
                "No LLM API key found. Set GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, "
                "DEEPSEEK_API_KEY, OPENROUTER_API_KEY, or pass --api-key / --base-url."
            )
