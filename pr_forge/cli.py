"""
Command-line interface for PR Forge.
"""

import argparse
import os
from pathlib import Path
import shutil
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .agent import PRForgeAgent
from .config import ForgeConfig
from .git_ops import GitRepo, open_pull_request
from .pr_parser import fetch_github_issue, fetch_github_pr, parse_pr_markdown
from .skill_loader import XCODE_ADDITIONAL_DOCS_DIR, list_builtin_skills


console = Console()

PR_TEMPLATE_CONTENT = """## Template
<!-- Optional: target architecture, starter pattern, or folder conventions -->
- SwiftUI / UIKit / @Observable state (zero-bloat, no redundant wrappers)

## PRD
<!-- Describe what to build and list verifiable acceptance criteria -->
- [ ] Requirement 1
- [ ] Requirement 2

## Figma
<!-- Paste Figma URL (https://www.figma.com/design/...) or inline design tokens -->

## Additional Skills
<!-- Built-in: ios-xcode27, swiftui-27, uikit-modern, apple-frameworks, swift-concise, or custom .md paths -->
- ios-xcode27
- swift-concise
"""

WORKFLOW_TEMPLATE_CONTENT = """name: PR Forge Autonomous Implementation

on:
  pull_request:
    types: [opened, synchronize, labeled]
  issues:
    types: [opened, labeled]
  issue_comment:
    types: [created]
  workflow_dispatch:
    inputs:
      pr_number:
        description: 'Pull Request or Issue number'
        required: true
        type: string

concurrency:
  group: pr-forge-${{ github.event.issue.number || github.event.pull_request.number || github.run_id }}
  cancel-in-progress: true

jobs:
  forge:
    if: |
      github.actor != 'github-actions[bot]' && (
        github.event_name == 'workflow_dispatch' ||
        (github.event_name == 'issue_comment' && github.event.comment.user.type != 'Bot' && (contains(github.event.comment.body, '/forge') || contains(github.event.comment.body, '/pr-forge') || contains(github.event.comment.body, 'pr-forge'))) ||
        (github.event_name == 'pull_request' && contains(github.event.pull_request.labels.*.name, 'pr-forge')) ||
        (github.event_name == 'issues' && contains(github.event.issue.labels.*.name, 'pr-forge'))
      )
    runs-on: macos-latest
    permissions:
      contents: write
      pull-requests: write
      issues: write

    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Run PR Forge Bot (GitHub Marketplace Action)
        uses: shubhransh-gupta/pr-forge@v1
        with:
          api-key: ${{ secrets.GEMINI_API_KEY }}
          figma-token: ${{ secrets.FIGMA_TOKEN }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          pr-number: ${{ inputs.pr_number }}
          max-iterations: '6'
          auto-commit: 'true'
          post-comment: 'true'
"""


def _build_config(args: argparse.Namespace, repo_path: Path) -> ForgeConfig:
    return ForgeConfig(
        provider=args.provider,
        model=args.model,
        api_key=args.api_key,
        base_url=args.base_url,
        figma_token=args.figma_token,
        github_token=args.github_token,
        max_iterations=args.max_iterations,
        test_command=args.test_cmd,
        target_repo_dir=repo_path,
        create_branch=args.create_branch,
        auto_commit=args.auto_commit,
        post_pr_comment=args.post_comment,
        enforce_concise_swift=not args.no_concise_swift,
        verify_only=args.verify_only,
        enable_smokecode_gate=not args.no_smokecode_gate,
        respond_to_reviews=not args.no_review_reply,
        swarm_mode=args.swarm,
        auto_merge=args.auto_merge,
        visual_cmd=args.visual_cmd,
    )


def _render_result(result) -> None:
    table = Table(title="PR Forge Execution Summary", border_style="cyan")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    table.add_row("Outcome", "[bold green]COMPLETE & VERIFIED[/bold green]" if result.success else "[bold red]INCOMPLETE[/bold red]")
    table.add_row("Iterations", str(result.iterations))
    table.add_row("PRD Checklist", f"{result.requirements_done}/{result.requirements_total}")
    table.add_row("Verification", f"{'PASS' if result.build_passed else 'FAIL'} (`{result.build_command}`)")
    table.add_row("Modified Files", ", ".join(result.modified_files) or "None")
    table.add_row("Active Skills", ", ".join(result.skills_loaded))
    table.add_row(
        "Token Usage",
        f"{result.token_usage['total_tokens']} total (~{result.skill_tokens_saved} skill tokens saved)",
    )
    console.print(table)


def _render_doctor() -> None:
    tbl = Table(title=f"PR Forge v{__version__} Environment Doctor", border_style="cyan")
    tbl.add_column("Check", style="cyan")
    tbl.add_column("Status", style="white")
    llm_keys = [k for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY") if os.getenv(k)]
    tbl.add_row("LLM API Key", ", ".join(llm_keys) if llm_keys else "[yellow]Not set[/yellow]")
    tbl.add_row("FIGMA_TOKEN", "Set" if os.getenv("FIGMA_TOKEN") else "[dim]Optional (not set)[/dim]")
    tbl.add_row("GitHub CLI (`gh`)", shutil.which("gh") or "[yellow]Not found[/yellow]")
    tbl.add_row("Swift / Xcodebuild", f"swift={bool(shutil.which('swift'))}, xcodebuild={bool(shutil.which('xcodebuild'))}")
    tbl.add_row("Xcode 27 Docs", "Detected" if XCODE_ADDITIONAL_DOCS_DIR.is_dir() else "[dim]Using bundled distilled skills[/dim]")
    console.print(tbl)


def _add_common_agent_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", "-r", default=".", help="Target repository directory (default: .)")
    parser.add_argument("--provider", "-p", default=None, help="gemini, anthropic, openai, deepseek, openrouter, ollama")
    parser.add_argument("--model", "-m", default=None, help="Model override")
    parser.add_argument("--api-key", "-k", default=None, help="LLM API key override")
    parser.add_argument("--base-url", default=None, help="Custom OpenAI-compatible base URL")
    parser.add_argument("--figma-token", default=None, help="Figma personal access token")
    parser.add_argument("--github-token", default=None, help="GitHub token for PR fetch/comment")
    parser.add_argument("--test-cmd", "-t", default=None, help="Custom build/test command")
    parser.add_argument("--max-iterations", type=int, default=6, help="Max verify-and-reiterate loops (default: 6)")
    parser.add_argument("--create-branch", action="store_true", help="Create a working git branch")
    parser.add_argument("--auto-commit", action="store_true", help="Commit verified changes automatically")
    parser.add_argument("--post-comment", action="store_true", help="Post summary comment back to GitHub PR")
    parser.add_argument("--no-concise-swift", action="store_true", help="Disable automatic Zero-Bloat Swift rule injection")
    parser.add_argument("--verify-only", action="store_true", help="Parse PR, load skills, run build/tests, and post PR Forge Bot report without calling an LLM")
    parser.add_argument("--no-smokecode-gate", action="store_true", help="Disable SmokeCode/secret pre-PR quality gate")
    parser.add_argument("--no-review-reply", action="store_true", help="Disable automatic inline PR review-comment replies")
    parser.add_argument("--swarm", action="store_true", help="Enable parallel git worktree decomposition for multi-item Epics")
    parser.add_argument("--auto-merge", action="store_true", help="Enable GitHub auto-merge when Readiness Score meets threshold")
    parser.add_argument("--visual-cmd", default=None, help="Optional shell command to capture UI screenshots into .pr-forge/screenshots/")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="pr-forge",
        description="PR Forge — Token-efficient PR-to-Production agent with Xcode 27 iOS & Zero-Bloat Swift skills.",
    )
    parser.add_argument("--version", action="version", version=f"pr-forge {__version__}")
    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="Implement a PR specification from a markdown file or inline PRD")
    run_p.add_argument("--pr-file", "-f", default=None, help="Path to PR markdown file containing Template/PRD/Figma/Skills")
    run_p.add_argument("--prd", default=None, help="Inline PRD / prompt text")
    run_p.add_argument("--title", default="PR Implementation", help="PR title")
    _add_common_agent_flags(run_p)

    pr_p = sub.add_parser("pr", help="Fetch and implement a live GitHub Pull Request")
    pr_p.add_argument("pr_number", type=int, help="GitHub PR number")
    pr_p.add_argument("--gh-repo", required=True, help="GitHub repository slug (owner/repo)")
    _add_common_agent_flags(pr_p)

    issue_p = sub.add_parser("issue", help="Implement a GitHub Issue from scratch, commit on a branch, and open a PR")
    issue_p.add_argument("issue_number", type=int, help="GitHub Issue number")
    issue_p.add_argument("--gh-repo", required=True, help="GitHub repository slug (owner/repo)")
    issue_p.add_argument("--base-branch", default="main", help="Base branch for the new PR (default: main)")
    issue_p.add_argument("--open-pr", action="store_true", help="Push branch and open a Pull Request automatically")
    _add_common_agent_flags(issue_p)

    sub.add_parser("skills", help="List bundled Xcode 27 iOS, Zero-Bloat Swift, and PR efficiency skills")
    sub.add_parser("doctor", help="Check LLM keys, GitHub CLI, Figma token, and Xcode 27 availability")

    init_p = sub.add_parser("init-pr-template", help="Install PR template & GitHub Action workflow into a repo")
    init_p.add_argument("--repo", "-r", default=".", help="Target repository directory")

    args = parser.parse_args()

    if args.command == "doctor":
        _render_doctor()
        return

    if args.command == "skills":
        tbl = Table(title="Bundled PR Forge Skills", border_style="cyan")
        tbl.add_column("Skill", style="bold cyan")
        tbl.add_column("Focus", style="white")
        for name, desc in list_builtin_skills():
            tbl.add_row(name, desc)
        console.print(tbl)
        return

    if args.command == "init-pr-template":
        repo_path = Path(args.repo).resolve()
        tpl_path = repo_path / ".github" / "PULL_REQUEST_TEMPLATE.md"
        wf_path = repo_path / ".github" / "workflows" / "pr-forge.yml"
        tpl_path.parent.mkdir(parents=True, exist_ok=True)
        wf_path.parent.mkdir(parents=True, exist_ok=True)
        tpl_path.write_text(PR_TEMPLATE_CONTENT, encoding="utf-8")
        wf_path.write_text(WORKFLOW_TEMPLATE_CONTENT, encoding="utf-8")
        console.print(f"[green]Installed[/green] {tpl_path} and {wf_path}")
        return

    if args.command not in ("run", "pr", "issue"):
        parser.print_help()
        return

    repo_path = Path(args.repo).resolve()
    config = _build_config(args, repo_path)
    if args.command == "issue":
        config.create_branch = True
    try:
        config.validate()
    except ValueError as exc:
        console.print(Panel(f"[bold red]Configuration Error[/bold red]\n{exc}", border_style="red"))
        sys.exit(1)

    if args.command == "pr":
        pr_ctx = fetch_github_pr(args.gh_repo, args.pr_number, config.github_token)
    elif args.command == "issue":
        pr_ctx = fetch_github_issue(args.gh_repo, args.issue_number, config.github_token)
    else:
        if args.pr_file:
            body = Path(args.pr_file).read_text(encoding="utf-8")
        elif args.prd:
            body = f"## PRD\n{args.prd}"
        else:
            console.print("[red]Provide --pr-file or --prd.[/red]")
            sys.exit(1)
        pr_ctx = parse_pr_markdown(body=body, title=args.title)

    agent = PRForgeAgent(config=config)
    with console.status("[bold cyan]PR Forge working...[/bold cyan]", spinner="dots"):
        result = agent.run(pr_ctx, on_step=lambda m: console.print(f"  [dim]•[/dim] {m}"))

    if args.command == "issue" and getattr(args, "open_pr", False) and result.success and result.branch:
        git = GitRepo(repo_path)
        remote_url = (
            f"https://x-access-token:{config.github_token}@github.com/{args.gh_repo}.git"
            if config.github_token
            else "origin"
        )
        if git.push_head(remote_url, result.branch):
            pr_url = open_pull_request(
                repo_slug=args.gh_repo,
                head_branch=result.branch,
                base_branch=args.base_branch,
                title=f"feat: {pr_ctx.title or f'Issue #{args.issue_number}'}",
                body=f"Closes #{args.issue_number}\n\n{result.report_markdown}",
                github_token=config.github_token,
            )
            if pr_url:
                console.print(f"[green]Opened PR:[/green] {pr_url}")

    _render_result(result)
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
