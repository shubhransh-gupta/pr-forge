"""
Epic-to-Parallel-Worktree decomposition ("Swarm Mode") for PR Forge.
Splits multi-requirement PRs/Epics into isolated git worktrees, executes them
concurrently, and merges verified branches back cleanly.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import subprocess
from typing import Callable, List, Optional

from .pr_parser import PRContext, RequirementItem


@dataclass
class WorktreeTask:
    task_id: str
    requirement: RequirementItem
    branch_name: str
    worktree_dir: Path


@dataclass
class WorktreeTaskResult:
    task_id: str
    branch_name: str
    success: bool
    modified_files: List[str] = field(default_factory=list)
    error: str = ""


@dataclass
class SwarmSummary:
    tasks_total: int
    tasks_succeeded: int
    merged_branches: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    modified_files: List[str] = field(default_factory=list)


def decompose_epic_requirements(pr_ctx: PRContext, max_tasks: int = 4) -> List[RequirementItem]:
    """Return pending requirements eligible for parallel worktree execution."""
    pending = [r for r in pr_ctx.requirements if not r.done]
    return pending[:max_tasks]


def _run_git(repo_dir: Path, args: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git"] + args,
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
    )


def run_parallel_worktrees(
    repo_dir: Path,
    requirements: List[RequirementItem],
    worker_fn: Callable[[WorktreeTask], WorktreeTaskResult],
    max_workers: int = 3,
) -> SwarmSummary:
    """
    Create isolated git worktrees for each requirement, execute `worker_fn` in parallel,
    merge successful branches into the current HEAD branch, and clean up worktrees.
    """
    if not requirements:
        return SwarmSummary(tasks_total=0, tasks_succeeded=0)

    worktree_root = repo_dir / ".pr-forge-worktrees"
    worktree_root.mkdir(parents=True, exist_ok=True)

    tasks: List[WorktreeTask] = []
    for idx, req in enumerate(requirements, start=1):
        tid = f"task-{idx}"
        branch = f"forge/swarm-{tid}"
        wt_dir = worktree_root / tid
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)
        _run_git(repo_dir, ["branch", "-D", branch])
        res = _run_git(repo_dir, ["worktree", "add", "-b", branch, str(wt_dir)])
        if res.returncode == 0:
            tasks.append(WorktreeTask(task_id=tid, requirement=req, branch_name=branch, worktree_dir=wt_dir))

    results: List[WorktreeTaskResult] = []
    try:
        with ThreadPoolExecutor(max_workers=min(max_workers, max(1, len(tasks)))) as pool:
            futures = [pool.submit(worker_fn, t) for t in tasks]
            for fut in as_completed(futures):
                results.append(fut.result())

        merged_branches: List[str] = []
        conflicts: List[str] = []
        modified_files: List[str] = []

        for r in sorted(results, key=lambda x: x.task_id):
            if not r.success:
                continue
            merge_res = _run_git(repo_dir, ["merge", "--no-ff", "--no-edit", r.branch_name])
            if merge_res.returncode == 0:
                merged_branches.append(r.branch_name)
                for f in r.modified_files:
                    if f not in modified_files:
                        modified_files.append(f)
            else:
                _run_git(repo_dir, ["merge", "--abort"])
                conflicts.append(r.branch_name)

        return SwarmSummary(
            tasks_total=len(tasks),
            tasks_succeeded=sum(1 for r in results if r.success),
            merged_branches=merged_branches,
            conflicts=conflicts,
            modified_files=modified_files,
        )
    finally:
        for t in tasks:
            _run_git(repo_dir, ["worktree", "remove", "--force", str(t.worktree_dir)])
            _run_git(repo_dir, ["branch", "-D", t.branch_name])
        shutil.rmtree(worktree_root, ignore_errors=True)
