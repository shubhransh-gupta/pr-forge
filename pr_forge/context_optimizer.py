"""
Token-efficiency helpers: compact symbol maps, context budgeting, and rolling IterationLedger.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
from typing import Dict, List, Set

from .pr_parser import RequirementItem


IGNORED_DIRS: Set[str] = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build",
    ".build", "DerivedData", ".swiftpm", ".pytest_cache", "Pods",
}

_SYMBOL_PATTERNS: Dict[str, re.Pattern] = {
    ".swift": re.compile(
        r"^\s*(?:public|internal|private|fileprivate|open|final|@MainActor|\s)*"
        r"(struct|class|enum|protocol|actor|extension|func|macro)\s+([A-Za-z_][A-Za-z0-9_]*)"
    ),
    ".py": re.compile(r"^\s*(?:async\s+)?(def|class)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    ".ts": re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(function|class|interface|type)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    ".tsx": re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(function|class|interface|type)\s+([A-Za-z_][A-Za-z0-9_]*)"),
}


def collect_repo_files(repo_dir: Path, limit: int = 200) -> List[str]:
    """List relative repository file paths skipping build/cache/vendor directories."""
    files: List[str] = []
    for root, dirs, filenames in os.walk(repo_dir):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            if fname.startswith(".") and fname not in {".swiftlint.yml", ".gitignore"}:
                continue
            rel = os.path.relpath(os.path.join(root, fname), repo_dir)
            files.append(rel)
            if len(files) >= limit:
                return files
    return files


def build_symbol_map(repo_dir: Path, files: List[str], max_files: int = 60) -> str:
    """
    Build an ultra-compact repo outline (path -> key type/function symbols).
    Replaces dumping full file contents during planning, cutting prompt tokens dramatically.
    """
    lines: List[str] = []
    for rel in files[:max_files]:
        ext = Path(rel).suffix.lower()
        pat = _SYMBOL_PATTERNS.get(ext)
        if not pat:
            lines.append(f"- {rel}")
            continue
        fp = repo_dir / rel
        symbols: List[str] = []
        try:
            for line in fp.read_text(encoding="utf-8", errors="ignore").splitlines()[:300]:
                m = pat.match(line)
                if m:
                    symbols.append(f"{m.group(1)} {m.group(2)}")
                if len(symbols) >= 12:
                    break
        except OSError:
            pass
        sym_str = f" :: {', '.join(symbols)}" if symbols else ""
        lines.append(f"- {rel}{sym_str}")
    return "\n".join(lines)


def read_targeted_files(
    repo_dir: Path,
    target_paths: List[str],
    max_chars_per_file: int = 8000,
    max_total_chars: int = 28000,
) -> Dict[str, str]:
    """Read only requested files within a strict character/token budget."""
    contents: Dict[str, str] = {}
    used = 0
    for rel in target_paths:
        if used >= max_total_chars:
            break
        fp = (repo_dir / rel).resolve()
        try:
            fp.relative_to(repo_dir.resolve())
        except ValueError:
            continue
        if not fp.is_file():
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        budget = min(max_chars_per_file, max_total_chars - used)
        if len(text) > budget:
            text = text[:budget] + "\n...[truncated for token budget]..."
        contents[rel] = text
        used += len(text)
    return contents


@dataclass
class IterationLedger:
    """
    Compact rolling state across loop iterations so prompt size stays O(1)
    instead of growing quadratically with conversation history.
    """

    iteration: int = 0
    touched_files: Set[str] = field(default_factory=set)
    last_build_status: str = "not-run"
    last_error_tail: str = ""
    last_audit_notes: str = ""

    def render(self, requirements: List[RequirementItem]) -> str:
        req_lines = [
            f"- [{'x' if r.done else ' '}] {r.id}: {r.text}"
            for r in requirements
        ]
        parts = [
            f"Iteration: {self.iteration}",
            f"Touched files: {', '.join(sorted(self.touched_files)) or 'none'}",
            f"Build/Test status: {self.last_build_status}",
            "PRD Checklist:\n" + ("\n".join(req_lines) or "- (none)"),
        ]
        if self.last_error_tail:
            parts.append(f"Latest Build/Test Tail:\n{self.last_error_tail[-1800:]}")
        if self.last_audit_notes:
            parts.append(f"Previous Self-Audit Notes:\n{self.last_audit_notes[-1000:]}")
        return "\n\n".join(parts)
