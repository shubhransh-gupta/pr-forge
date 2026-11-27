"""
Progressive skill loader with built-in Xcode 27 iOS / Ponytail Swift skills
and optional local macOS Xcode AdditionalDocumentation lookup.
"""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple


SKILLS_DIR = Path(__file__).resolve().parent / "skills"

# Default local Xcode 27 AdditionalDocumentation path (only used on macOS when present)
XCODE_ADDITIONAL_DOCS_DIR = Path(
    "/Applications/Xcode.app/Contents/PlugIns/IDEIntelligenceChat.framework/"
    "Versions/A/Resources/AdditionalDocumentation"
)

SKILL_CATALOG: Dict[str, Dict[str, object]] = {
    "ponytail-swift": {
        "file": "ponytail-swift.md",
        "summary": "Ponytail ladder-of-laziness & 1-line higher-order Swift / native Apple API idioms",
        "keywords": ["swift", "ios", "macos", "ponytail", "refactor", "clean", "uikit", "swiftui"],
    },
    "swiftui-27": {
        "file": "swiftui-27.md",
        "summary": "Xcode 27 / SDK 27 SwiftUI (@State macro, @ContentBuilder, reorderable, swipeActionsContainer, Liquid Glass, Toolbar, WebView, AlarmKit)",
        "keywords": ["swiftui", "ios", "visionos", "watchos", "glass", "toolbar", "reorder", "swipe", "webview", "alarmkit", "xcode 27"],
    },
    "uikit-modern": {
        "file": "uikit-modern.md",
        "summary": "UIKit modernization (traitCollection.displayScale, SceneDelegate, safeAreaLayoutGuide, UIGlassEffect, scroll edge effects)",
        "keywords": ["uikit", "uiviewcontroller", "uiscreen", "scenedelegate", "safearea", "uicollectionview", "ios"],
    },
    "apple-frameworks": {
        "file": "apple-frameworks.md",
        "summary": "SDK 27 Apple frameworks (FoundationModels, SwiftData inheritance, Swift 6.2 concurrency, InlineArray/Span, AppIntents, StoreKit, Chart3D, GeoToolbox, WidgetKit)",
        "keywords": ["foundationmodels", "swiftdata", "appintents", "storekit", "chart3d", "charts", "mapkit", "geotoolbox", "widget", "concurrency", "inlinearray", "span", "ios", "apple"],
    },
    "pr-token-efficiency": {
        "file": "pr-token-efficiency.md",
        "summary": "Token-saving protocol (diff-first edits, symbol map, compact state ledger)",
        "keywords": ["pr", "token", "always"],
    },
}

SKILL_ALIASES: Dict[str, List[str]] = {
    "ios": ["ponytail-swift", "swiftui-27", "uikit-modern", "apple-frameworks"],
    "ios-xcode27": ["ponytail-swift", "swiftui-27", "uikit-modern", "apple-frameworks"],
    "xcode27": ["ponytail-swift", "swiftui-27", "uikit-modern", "apple-frameworks"],
    "xcode-27": ["ponytail-swift", "swiftui-27", "uikit-modern", "apple-frameworks"],
    "swift": ["ponytail-swift", "apple-frameworks"],
    "swiftui": ["ponytail-swift", "swiftui-27"],
    "uikit": ["ponytail-swift", "uikit-modern"],
    "ponytail": ["ponytail-swift"],
}


@dataclass
class LoadedSkills:
    """Result of progressive skill selection."""

    selected_names: List[str]
    combined_prompt: str
    estimated_tokens: int
    full_catalog_tokens: int

    @property
    def tokens_saved_estimate(self) -> int:
        return max(0, self.full_catalog_tokens - self.estimated_tokens)


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4) if text else 0


def list_builtin_skills() -> List[Tuple[str, str]]:
    """Return (skill_name, summary) pairs for all bundled skills."""
    return [(name, str(meta["summary"])) for name, meta in SKILL_CATALOG.items()]


def _read_custom_skill(skill_ref: str, repo_dir: Path) -> Optional[Tuple[str, str]]:
    """Load a custom skill file referenced by relative/absolute path or .github/skills name."""
    candidates = [
        Path(skill_ref),
        repo_dir / skill_ref,
        repo_dir / ".github" / "skills" / skill_ref,
        repo_dir / ".github" / "skills" / f"{skill_ref}.md",
        repo_dir / "skills" / skill_ref / "SKILL.md",
        repo_dir / "skills" / f"{skill_ref}.md",
    ]
    for path in candidates:
        if path.is_file():
            try:
                content = path.read_text(encoding="utf-8")[:6000]
                return path.stem, content
            except OSError:
                continue
    return None


def query_local_xcode27_docs(query_text: str, max_snippets: int = 2) -> str:
    """
    When running on macOS with Xcode 27 installed, extract targeted section snippets
    matching query keywords without loading full documentation into context.
    """
    if not XCODE_ADDITIONAL_DOCS_DIR.is_dir():
        return ""

    tokens = {t for t in re.findall(r"[a-z0-9]{4,}", query_text.lower())}
    if not tokens:
        return ""

    scored: List[Tuple[int, Path]] = []
    for md in XCODE_ADDITIONAL_DOCS_DIR.glob("*.md"):
        name_tokens = set(re.findall(r"[a-z0-9]{3,}", md.stem.lower()))
        score = len(tokens & name_tokens) * 3
        if score > 0:
            scored.append((score, md))

    if not scored:
        return ""

    scored.sort(key=lambda x: x[0], reverse=True)
    snippets: List[str] = []
    for _, path in scored[:max_snippets]:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
            # Keep only overview + first code example (~1200 chars) to save tokens
            snippets.append(f"[Local Xcode 27 Ref: {path.name}]\n{text[:1200].strip()}")
        except OSError:
            pass
    return "\n\n".join(snippets)


def load_progressive_skills(
    requested_skills: List[str],
    prd_text: str,
    repo_files: List[str],
    repo_dir: Path,
    enforce_ponytail: bool = True,
) -> LoadedSkills:
    """
    Stage-1/Stage-2 progressive skill loader:
    1. Always includes `pr-token-efficiency`.
    2. Expands explicit skill names/aliases and loads custom repo skill files.
    3. Auto-selects relevant Xcode 27 iOS skills based on repo files (.swift/.xcodeproj) and PRD keywords.
    """
    selected_builtin: List[str] = ["pr-token-efficiency"]
    custom_blocks: List[Tuple[str, str]] = []

    corpus = f"{prd_text}\n{' '.join(repo_files)}".lower()
    is_apple_repo = any(
        f.endswith((".swift", ".xcodeproj", ".xcworkspace")) or "package.swift" in f.lower()
        for f in repo_files
    ) or any(k in corpus for k in ["swift", "ios", "swiftui", "uikit", "xcode", "apple"])

    # Expand explicit skill references from the PR
    for ref in requested_skills:
        norm = ref.strip().lower()
        if norm in SKILL_ALIASES:
            for mapped in SKILL_ALIASES[norm]:
                if mapped not in selected_builtin:
                    selected_builtin.append(mapped)
        elif norm in SKILL_CATALOG:
            if norm not in selected_builtin:
                selected_builtin.append(norm)
        else:
            custom = _read_custom_skill(ref, repo_dir)
            if custom:
                custom_blocks.append(custom)

    # Auto-detect relevant Apple/Xcode 27 skills without loading unrelated ones
    if is_apple_repo:
        if enforce_ponytail and "ponytail-swift" not in selected_builtin:
            selected_builtin.append("ponytail-swift")
        for skill_name, meta in SKILL_CATALOG.items():
            if skill_name in selected_builtin:
                continue
            kws = meta["keywords"]
            if any(kw in corpus for kw in kws):
                selected_builtin.append(skill_name)
        # Ensure SwiftUI-27 is available for generic iOS app requests if neither SwiftUI nor UIKit was explicit
        if "swiftui-27" not in selected_builtin and "uikit-modern" not in selected_builtin:
            selected_builtin.append("swiftui-27")

    parts: List[str] = []
    for name in selected_builtin:
        path = SKILLS_DIR / str(SKILL_CATALOG[name]["file"])
        if path.is_file():
            parts.append(f"## Skill: {name}\n{path.read_text(encoding='utf-8').strip()}")

    for cname, ctext in custom_blocks:
        parts.append(f"## Custom Skill: {cname}\n{ctext.strip()}")

    if is_apple_repo:
        local_ref = query_local_xcode27_docs(prd_text)
        if local_ref:
            parts.append(local_ref)

    combined = "\n\n".join(parts)

    # Compute baseline cost if all bundled skills were loaded unconditionally
    full_catalog_chars = sum(
        (SKILLS_DIR / str(m["file"])).stat().st_size
        for m in SKILL_CATALOG.values()
        if (SKILLS_DIR / str(m["file"])).is_file()
    )
    selected_names = selected_builtin + [f"custom:{n}" for n, _ in custom_blocks]
    return LoadedSkills(
        selected_names=selected_names,
        combined_prompt=combined,
        estimated_tokens=estimate_tokens(combined),
        full_catalog_tokens=max(estimate_tokens(combined), full_catalog_chars // 4),
    )
