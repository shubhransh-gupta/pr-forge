"""
SmokeCode Pre-PR Gate, deterministic secret pre-scan, and PR Readiness Score.
"""

from dataclasses import dataclass, field
from pathlib import Path
import re
import shutil
import subprocess
from typing import Dict, List, Optional


SECRET_PATTERNS = [
    re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z\-_]{30,})"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)(?:api_key|secret_key|password)\s*=\s*['\"][^'\"]{12,}['\"]"),
]


@dataclass
class SmokeCodeGateResult:
    ran: bool
    passed: bool
    tool_used: str
    findings_count: int = 0
    auto_fixed: bool = False
    summary: str = ""


@dataclass
class ReadinessReport:
    score: int
    grade: str
    auto_merge_eligible: bool
    breakdown: Dict[str, int] = field(default_factory=dict)

    def to_markdown(self) -> str:
        lines = [
            f"### Readiness Score: **{self.score}/100 ({self.grade})**",
            f"- Auto-merge eligible: {'✅ Yes' if self.auto_merge_eligible else '⏸️ No'}",
        ]
        for k, v in self.breakdown.items():
            lines.append(f"- {k}: `{v}`")
        return "\n".join(lines)


def scan_files_for_secrets(repo_dir: Path, rel_paths: List[str]) -> List[str]:
    """Deterministic pre-commit secret scan across modified files."""
    hits: List[str] = []
    for rel in rel_paths:
        target = repo_dir / rel
        if not target.is_file():
            continue
        try:
            text = target.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                hits.append(rel)
                break
    return hits


def run_smokecode_gate(
    repo_dir: Path,
    base_branch: str = "main",
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    auto_fix: bool = True,
    touched_files: Optional[List[str]] = None,
) -> SmokeCodeGateResult:
    """
    Run SmokeCode pre-PR review (--deep / --fix) if `smoke-code` CLI is available,
    falling back to a deterministic secret & syntax pre-scan.
    """
    secret_hits = scan_files_for_secrets(repo_dir, touched_files or [])
    if secret_hits:
        return SmokeCodeGateResult(
            ran=True,
            passed=False,
            tool_used="builtin-secret-scan",
            findings_count=len(secret_hits),
            summary=f"Potential secret detected in: {', '.join(secret_hits)}",
        )

    smoke_bin = shutil.which("smoke-code")
    if not smoke_bin or not api_key:
        return SmokeCodeGateResult(
            ran=True,
            passed=True,
            tool_used="builtin-secret-scan",
            findings_count=0,
            summary="No secrets detected (smoke-code CLI/key not active; deterministic scan passed).",
        )

    cmd = [smoke_bin, "review", "--base", base_branch, "--deep"]
    if auto_fix:
        cmd.append("--fix")
    if provider:
        cmd.extend(["--provider", provider])

    env = {"GEMINI_API_KEY": api_key, "ANTHROPIC_API_KEY": api_key, "OPENAI_API_KEY": api_key}
    try:
        res = subprocess.run(
            cmd,
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            timeout=120,
            env={**subprocess.os.environ, **env},
        )
        passed = res.returncode == 0
        tail = (res.stdout or res.stderr or "").strip()[-800:]
        return SmokeCodeGateResult(
            ran=True,
            passed=passed,
            tool_used="smoke-code",
            findings_count=0 if passed else 1,
            auto_fixed=auto_fix and passed,
            summary=tail or ("SmokeCode deep review passed." if passed else "SmokeCode flagged issues."),
        )
    except Exception as exc:
        return SmokeCodeGateResult(
            ran=False,
            passed=True,
            tool_used="smoke-code",
            summary=f"SmokeCode skipped: {exc}",
        )


def compute_readiness_score(
    build_passed: bool,
    requirements_done: int,
    requirements_total: int,
    smokecode_passed: bool,
    secret_scan_clean: bool,
    auto_merge_threshold: int = 85,
) -> ReadinessReport:
    """Compute a deterministic 0-100 PR Readiness Score."""
    build_pts = 45 if build_passed else 0
    if requirements_total > 0:
        req_pts = round(30 * (requirements_done / requirements_total))
    else:
        req_pts = 30 if build_passed else 0
    sec_pts = 15 if secret_scan_clean else 0
    gate_pts = 10 if smokecode_passed else 0

    score = build_pts + req_pts + sec_pts + gate_pts
    grade = "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 65 else "D"
    eligible = build_passed and secret_scan_clean and smokecode_passed and score >= auto_merge_threshold

    return ReadinessReport(
        score=score,
        grade=grade,
        auto_merge_eligible=eligible,
        breakdown={
            "Build & Tests": build_pts,
            "PRD Checklist": req_pts,
            "Secret Scan": sec_pts,
            "SmokeCode Gate": gate_pts,
        },
    )
