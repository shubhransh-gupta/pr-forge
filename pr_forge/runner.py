"""
Build & test runner with Apple Swift/Xcode, Python, Node, Rust, and Go detection.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys
from typing import Optional


@dataclass
class BuildTestResult:
    command: str
    passed: bool
    exit_code: int
    output_summary: str


def _compact_error_summary(combined_output: str, max_lines: int = 40) -> str:
    """Drop giant compiler command lines and stale warnings so real errors stay in token budget."""
    if not combined_output:
        return "No output"
    kept = []
    skip_next_cmd = False
    for line in combined_output.splitlines():
        stripped = line.strip()
        if stripped.startswith("warning: Stale file "):
            continue
        if stripped.startswith("Failed frontend command:"):
            skip_next_cmd = True
            continue
        if skip_next_cmd:
            skip_next_cmd = False
            if len(stripped) > 220 or "-frontend" in stripped:
                continue
        if len(line) > 350 and ("-frontend" in line or "-I/" in line or "-F/" in line):
            continue
        kept.append(line)
    return "\n".join((kept or combined_output.splitlines())[-max_lines:])


class BuildTestRunner:
    """Detects and executes build/test verification for Swift/Xcode and multi-language repos."""

    def __init__(self, repo_dir: Path, custom_cmd: Optional[str] = None, timeout: int = 90):
        self.repo_dir = repo_dir
        self.custom_cmd = custom_cmd
        self.timeout = timeout

    def detect_command(self) -> str:
        if self.custom_cmd:
            return self.custom_cmd

        # Swift Package Manager
        if (self.repo_dir / "Package.swift").is_file():
            return "swift test"

        # Xcode workspace / project
        workspaces = sorted(self.repo_dir.glob("*.xcworkspace"))
        if workspaces:
            scheme = workspaces[0].stem
            return f"xcodebuild -workspace {workspaces[0].name} -scheme {scheme} -destination 'generic/platform=iOS Simulator' build"

        projects = sorted(self.repo_dir.glob("*.xcodeproj"))
        if projects:
            scheme = projects[0].stem
            return f"xcodebuild -project {projects[0].name} -scheme {scheme} -destination 'generic/platform=iOS Simulator' build"

        # Python
        if (
            (self.repo_dir / "pytest.ini").is_file()
            or (self.repo_dir / "pyproject.toml").is_file()
            or (self.repo_dir / "tests").is_dir()
        ):
            return "pytest"
        if (self.repo_dir / "setup.py").is_file():
            return "python -m unittest discover"

        # Node / JS / TS
        if (self.repo_dir / "package.json").is_file():
            return "npm test"

        # Rust / Go
        if (self.repo_dir / "Cargo.toml").is_file():
            return "cargo test"
        if (self.repo_dir / "go.mod").is_file():
            return "go test ./..."

        return ""

    def run(self, command: Optional[str] = None) -> BuildTestResult:
        cmd_str = command if command is not None else self.detect_command()
        if not cmd_str:
            return BuildTestResult(
                command="none",
                passed=True,
                exit_code=0,
                output_summary="No build/test runner detected yet.",
            )
        env = os.environ.copy()
        py_bin_dir = str(Path(sys.executable).parent)
        if py_bin_dir not in env.get("PATH", ""):
            env["PATH"] = f"{py_bin_dir}:{env.get('PATH', '')}"
        xcode_dev = Path("/Applications/Xcode.app/Contents/Developer")
        if "DEVELOPER_DIR" not in env and xcode_dev.is_dir():
            env["DEVELOPER_DIR"] = str(xcode_dev)

        try:
            res = subprocess.run(
                cmd_str,
                cwd=str(self.repo_dir),
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=env,
            )
            combined = (res.stdout + "\n" + res.stderr).strip()
            tail = _compact_error_summary(combined, max_lines=40)
            return BuildTestResult(
                command=cmd_str,
                passed=(res.returncode == 0),
                exit_code=res.returncode,
                output_summary=tail,
            )
        except subprocess.TimeoutExpired:
            return BuildTestResult(
                command=cmd_str,
                passed=False,
                exit_code=-1,
                output_summary=f"Command timed out after {self.timeout}s",
            )
        except Exception as exc:
            return BuildTestResult(
                command=cmd_str,
                passed=False,
                exit_code=-1,
                output_summary=f"Execution failed: {exc}",
            )
