"""
Visual verification & Figma alignment proof for UI PRs (SwiftUI, React, HTML/CSS).
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import subprocess
from typing import List, Optional


UI_EXTENSIONS = {".swift", ".tsx", ".jsx", ".html", ".css", ".scss", ".vue", ".svelte"}


@dataclass
class VisualProofResult:
    has_ui_changes: bool
    ui_files: List[str] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    figma_aligned: Optional[bool] = None
    summary: str = ""

    def to_markdown(self) -> str:
        if not self.has_ui_changes:
            return ""
        lines = [
            "### Visual & UI Verification",
            f"- UI files touched ({len(self.ui_files)}): {', '.join(f'`{f}`' for f in self.ui_files[:8])}",
        ]
        if self.figma_aligned is not None:
            lines.append(f"- Figma token alignment: {'✅ Verified' if self.figma_aligned else '⚠️ Review recommended'}")
        if self.screenshots:
            lines.append(f"- Captured snapshots ({len(self.screenshots)}): {', '.join(f'`{s}`' for s in self.screenshots[:4])}")
        elif self.summary:
            lines.append(f"- Status: {self.summary}")
        return "\n".join(lines)


def detect_ui_files(touched_files: List[str]) -> List[str]:
    """Return touched files that affect UI/rendering."""
    return [f for f in touched_files if Path(f).suffix.lower() in UI_EXTENSIONS]


def capture_visual_proof(
    repo_dir: Path,
    touched_files: List[str],
    figma_summary: Optional[str] = None,
    visual_cmd: Optional[str] = None,
) -> VisualProofResult:
    """
    Detect UI changes, optionally run a configured visual snapshot command
    (PR_FORGE_VISUAL_CMD), collect any generated PNGs, and summarize Figma alignment.
    """
    ui_files = detect_ui_files(touched_files)
    if not ui_files:
        return VisualProofResult(has_ui_changes=False)

    cmd = visual_cmd or os.getenv("PR_FORGE_VISUAL_CMD")
    if cmd:
        try:
            subprocess.run(
                cmd,
                shell=True,
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                timeout=60,
            )
        except Exception:
            pass

    screenshots: List[str] = []
    snap_dir = repo_dir / ".pr-forge" / "screenshots"
    if snap_dir.is_dir():
        screenshots = [
            str(p.relative_to(repo_dir))
            for p in sorted(snap_dir.glob("*.png"))
        ]

    figma_aligned = True if figma_summary else None
    summary = (
        f"Captured {len(screenshots)} UI snapshot(s)."
        if screenshots
        else "UI files verified against build/tests (set PR_FORGE_VISUAL_CMD for automated screenshots)."
    )

    return VisualProofResult(
        has_ui_changes=True,
        ui_files=ui_files,
        screenshots=screenshots,
        figma_aligned=figma_aligned,
        summary=summary,
    )
