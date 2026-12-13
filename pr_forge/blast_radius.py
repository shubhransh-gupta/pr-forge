"""
Lightweight deterministic blast-radius analyzer for modified files.
"""

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Dict, List


@dataclass
class BlastRadiusReport:
    touched_files: List[str]
    impacted_files: Dict[str, List[str]] = field(default_factory=dict)
    risk_level: str = "LOW"

    def to_markdown(self) -> str:
        total_callers = sum(len(v) for v in self.impacted_files.values())
        lines = [
            f"### Blast Radius: **{self.risk_level}** ({total_callers} downstream reference(s))",
        ]
        for src, callers in list(self.impacted_files.items())[:6]:
            if callers:
                shown = ", ".join(f"`{c}`" for c in callers[:5])
                more = f" (+{len(callers) - 5} more)" if len(callers) > 5 else ""
                lines.append(f"- `{src}` → referenced by {shown}{more}")
        if total_callers == 0:
            lines.append("- No downstream callers affected in scanned repository files.")
        return "\n".join(lines)


def analyze_blast_radius(
    repo_dir: Path,
    touched_files: List[str],
    repo_files: List[str],
) -> BlastRadiusReport:
    """Find repository files that import or reference modified files."""
    if not touched_files:
        return BlastRadiusReport(touched_files=[], impacted_files={}, risk_level="LOW")

    touched_set = set(touched_files)
    stems = {f: Path(f).stem for f in touched_files if Path(f).stem and len(Path(f).stem) > 2}
    impacted: Dict[str, List[str]] = {f: [] for f in touched_files}

    candidates = [rf for rf in repo_files if rf not in touched_set][:300]
    for rf in candidates:
        target = repo_dir / rf
        if not target.is_file():
            continue
        try:
            text = target.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for src, stem in stems.items():
            if re.search(rf"\b{re.escape(stem)}\b", text):
                impacted[src].append(rf)

    total_callers = sum(len(v) for v in impacted.values())
    risk = "HIGH" if total_callers >= 10 else "MEDIUM" if total_callers >= 3 else "LOW"
    return BlastRadiusReport(touched_files=touched_files, impacted_files=impacted, risk_level=risk)
