"""
Build & test runner with Apple Swift/Xcode, Python, Node, Rust, and Go detection.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Dict, List, Optional


@dataclass
class BuildTestResult:
    command: str
    passed: bool
    exit_code: int
    output_summary: str


_VIRTUAL_MACRO_RE = re.compile(
    r"^(?:[^:\n]*@__swiftmacro_[^:]*|<macro-expansion>|generated code):\d+(?::\d+)?:\s*(error|warning):\s*(.+)$"
)
_EXPANSION_NOTE_RE = re.compile(
    r"^(.+?:\d+(?::\d+)?):\s*note:\s*(?:in expansion of macro|expanded from macro)\s+'([^']+)'"
)
_OTHER_DIAG_RE = re.compile(r"^.+?:\d+(?::\d+)?:\s*(?:error|warning):")
_SPM_CONFLICT_MARKERS = (
    "package resolution failed",
    "dependencies could not be resolved",
    "package.resolved",
    "conflicts with",
    "unresolvable",
    "version requirements",
)


def _normalize_swift_macro_diagnostics(lines: List[str]) -> List[str]:
    """Map virtual Swift macro-expansion errors (@__swiftmacro_...) back to source file:line."""
    normalized: List[str] = []
    total = len(lines)
    for idx, line in enumerate(lines):
        match = _VIRTUAL_MACRO_RE.match(line.strip())
        if not match:
            normalized.append(line)
            continue

        severity, message = match.group(1), match.group(2)
        source_loc = None
        macro_name = None
        # Look ahead up to 25 lines for the compiler note pointing to the real source span.
        for lookahead in range(idx + 1, min(total, idx + 26)):
            candidate = lines[lookahead].strip()
            note_match = _EXPANSION_NOTE_RE.match(candidate)
            if note_match and "@__swiftmacro_" not in note_match.group(1):
                source_loc = note_match.group(1)
                macro_name = note_match.group(2)
                break
            if _OTHER_DIAG_RE.match(candidate) and "@__swiftmacro_" not in candidate:
                break

        if source_loc:
            normalized.append(
                f"{source_loc}: {severity}: [via @{macro_name} macro expansion] {message}"
            )
        else:
            normalized.append(line)
    return normalized


def _find_package_resolved_files(repo_dir: Path) -> List[Path]:
    """Locate Package.resolved in SPM root or Xcode workspace/project SwiftPM folders."""
    candidates: List[Path] = [
        repo_dir / "Package.resolved",
        repo_dir / ".swiftpm" / "xcode" / "package.xcworkspace" / "xcshareddata" / "swiftpm" / "Package.resolved",
    ]
    candidates.extend(sorted(repo_dir.glob("*.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved")))
    candidates.extend(sorted(repo_dir.glob("*.xcworkspace/xcshareddata/swiftpm/Package.resolved")))
    return [p for p in candidates if p.is_file()]


def _extract_package_resolved_pins(repo_dir: Path) -> Dict[str, str]:
    """Read pinned dependency versions from Package.resolved (v1/v2/v3)."""
    pins: Dict[str, str] = {}
    for resolved_path in _find_package_resolved_files(repo_dir):
        try:
            data = json.loads(resolved_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        pins_list = data.get("pins")
        if pins_list is None and isinstance(data.get("object"), dict):
            pins_list = data["object"].get("pins")
        if not isinstance(pins_list, list):
            continue

        for entry in pins_list:
            if not isinstance(entry, dict):
                continue
            identity = entry.get("identity") or entry.get("package") or ""
            state = entry.get("state") or {}
            version = state.get("version") or state.get("branch") or (state.get("revision") or "")[:8]
            if identity and version:
                pins[str(identity)] = str(version)
    return pins


def _append_package_resolved_context(repo_dir: Path, summary: str) -> str:
    """Append Package.resolved pin context when SwiftPM dependency resolution fails."""
    lower = summary.lower()
    if not any(marker in lower for marker in _SPM_CONFLICT_MARKERS):
        return summary
    pins = _extract_package_resolved_pins(repo_dir)
    if not pins:
        return summary
    pin_items = [f"{name}@{ver}" for name, ver in list(pins.items())[:15]]
    return f"{summary}\n[Package.resolved pins: {', '.join(pin_items)}]"


def _compact_error_summary(combined_output: str, max_lines: int = 40) -> str:
    """Drop giant compiler command lines, normalize macro frames, and keep real errors in token budget."""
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
    normalized = _normalize_swift_macro_diagnostics(kept or combined_output.splitlines())
    return "\n".join(normalized[-max_lines:])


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
            if res.returncode != 0:
                tail = _append_package_resolved_context(self.repo_dir, tail)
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
