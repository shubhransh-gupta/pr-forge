import json
import subprocess
from pathlib import Path

from pr_forge.agent import PRForgeAgent
from pr_forge.blast_radius import analyze_blast_radius
from pr_forge.config import ForgeConfig
from pr_forge.pr_parser import RequirementItem, parse_pr_markdown
from pr_forge.quality_gate import compute_readiness_score, run_smokecode_gate, scan_files_for_secrets
from pr_forge.review_responder import ReviewCommentThread, extract_line_window, format_review_context_prompt
from pr_forge.swarm import WorktreeTask, WorktreeTaskResult, run_parallel_worktrees
from pr_forge.visual_proof import capture_visual_proof, detect_ui_files


class _MockLLM:
    def __init__(self, responses):
        self._responses = list(responses)
        self.usage = type("Usage", (), {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150, "calls": 1})()

    def generate(self, prompt, system_instruction=None):
        return self._responses.pop(0) if self._responses else "{}"


def test_secret_scan_and_readiness_score(tmp_path):
    clean = tmp_path / "app.swift"
    clean.write_text("let x = 1\n", encoding="utf-8")
    leaky = tmp_path / "leak.py"
    leaky.write_text("TOKEN = 'sk-abcdefghijklmnopqrstuvwxyz123456'\n", encoding="utf-8")

    assert scan_files_for_secrets(tmp_path, ["app.swift"]) == []
    assert scan_files_for_secrets(tmp_path, ["leak.py"]) == ["leak.py"]

    gate_fail = run_smokecode_gate(tmp_path, touched_files=["leak.py"])
    assert gate_fail.passed is False

    report = compute_readiness_score(
        build_passed=True,
        requirements_done=2,
        requirements_total=2,
        smokecode_passed=True,
        secret_scan_clean=True,
    )
    assert report.score == 100
    assert report.grade == "A"
    assert report.auto_merge_eligible is True


def test_review_responder_line_window(tmp_path):
    src = tmp_path / "src" / "auth.ts"
    src.parent.mkdir(parents=True)
    src.write_text("\n".join(f"line {i}" for i in range(1, 30)), encoding="utf-8")

    window = extract_line_window(tmp_path, "src/auth.ts", center_line=15, radius=3)
    assert "L15: line 15" in window
    assert "L12: line 12" in window

    prompt = format_review_context_prompt(
        tmp_path,
        [ReviewCommentThread(comment_id=99, path="src/auth.ts", line=15, author="alice", body="Use const")],
    )
    assert "Thread #99 by @alice" in prompt
    assert "Use const" in prompt


def test_visual_proof_detects_ui_and_screenshots(tmp_path):
    snap_dir = tmp_path / ".pr-forge" / "screenshots"
    snap_dir.mkdir(parents=True)
    (snap_dir / "home.png").write_bytes(b"PNG")

    assert detect_ui_files(["src/App.tsx", "src/utils.py"]) == ["src/App.tsx"]
    proof = capture_visual_proof(tmp_path, ["src/App.tsx"], figma_summary="Primary #0A84FF")
    assert proof.has_ui_changes is True
    assert proof.figma_aligned is True
    assert ".pr-forge/screenshots/home.png" in proof.screenshots
    assert "Visual & UI Verification" in proof.to_markdown()


def test_parallel_worktree_swarm_merges_cleanly(tmp_path):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, check=True, capture_output=True)

    reqs = [
        RequirementItem(id="R1", text="Add feature A"),
        RequirementItem(id="R2", text="Add feature B"),
    ]

    def worker(task: WorktreeTask) -> WorktreeTaskResult:
        fname = f"{task.task_id}.txt"
        (task.worktree_dir / fname).write_text(task.requirement.text, encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=task.worktree_dir, check=True)
        subprocess.run(["git", "commit", "-m", task.task_id], cwd=task.worktree_dir, check=True, capture_output=True)
        return WorktreeTaskResult(task_id=task.task_id, branch_name=task.branch_name, success=True, modified_files=[fname])

    summary = run_parallel_worktrees(tmp_path, reqs, worker)
    assert summary.tasks_total == 2
    assert summary.tasks_succeeded == 2
    assert summary.conflicts == []
    assert (tmp_path / "task-1.txt").is_file()
    assert (tmp_path / "task-2.txt").is_file()


def test_agent_v2_readiness_and_visual_report(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    llm = _MockLLM([
        json.dumps({"files": ["HomeView.swift"]}),
        json.dumps({"summary": "Add view", "files": {"HomeView.swift": "struct HomeView {}\n"}}),
        json.dumps({"complete": True, "requirements": {"REQ-1": True}}),
    ])
    cfg = ForgeConfig(
        target_repo_dir=tmp_path,
        test_command="python3 -c 'print(\"ok\")'",
        api_key="test-key",
        provider="gemini",
    )
    agent = PRForgeAgent(config=cfg, llm=llm)
    ctx = parse_pr_markdown("## PRD\n- [ ] Build HomeView", title="UI View")
    res = agent.run(ctx)

    assert res.success is True
    assert res.extra["readiness_score"] == 100
    assert res.extra["has_ui_changes"] is True
    assert "Readiness Score" in res.report_markdown
    assert "Visual & UI Verification" in res.report_markdown


def test_blast_radius_report(tmp_path):
    (tmp_path / "auth.py").write_text("def verify(): return True\n", encoding="utf-8")
    (tmp_path / "server.py").write_text("from auth import verify\n", encoding="utf-8")
    (tmp_path / "cli.py").write_text("from auth import verify\n", encoding="utf-8")
    (tmp_path / "worker.py").write_text("from auth import verify\n", encoding="utf-8")

    report = analyze_blast_radius(tmp_path, ["auth.py"], ["auth.py", "server.py", "cli.py", "worker.py"])
    assert report.risk_level == "MEDIUM"
    assert len(report.impacted_files["auth.py"]) == 3
    assert "Blast Radius" in report.to_markdown()
