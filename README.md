# ⚡ PR Forge (`pr-forge-ai`)

**Token-efficient PR-to-Production autonomous development agent** with built-in **Xcode 27 iOS skills** (SwiftUI 27, UIKit Modernization, Apple Frameworks) and **Ponytail-style Swift optimization**.

Drop a **Template**, **PRD**, **Figma link/tokens**, and **Skills** into any Pull Request — PR Forge plans from a compact symbol map, implements with minimal expressive Swift/code, verifies builds & tests, self-audits every PRD checklist item, and loops until the full solution passes.

---

## Why PR Forge?

- **PR-Native Inputs**: Parses `## Template`, `## PRD`, `## Figma`, and `## Additional Skills` directly from any PR body or markdown spec.
- **Token-Efficient by Design**:
  - **Progressive Skill Loading**: Injects only the skills matching the PR/repo instead of dumping massive prompts.
  - **Symbol-Map Planning**: Reads type/function outlines first, then loads only targeted files under a token budget.
  - **O(1) Rolling State Ledger**: Keeps prompt size flat across multiple verify-and-reiterate rounds.
  - **Figma Tree Pruning**: Strips vector/geometry bloat, keeping layout axes, spacing, radii, hex fills, typography, and copy.
- **Xcode 27 iOS & Apple Ecosystem Ready**:
  - **SwiftUI 27**: `@State` macro rules, `@ContentBuilder`, `.reorderable()` / `.reorderContainer(for:)`, `swipeActionsContainer()`, `AsyncImage(request:)`, `alert(item:)` / `confirmationDialog(item:)`, `ToolbarOverflowMenu`, Liquid Glass (`.glassEffect()` / `GlassEffectContainer`), `WebView` / `WebPage`, `AlarmKit`.
  - **UIKit Modernization**: `traitCollection.displayScale` + `registerForTraitChanges`, `SceneDelegate`, `safeAreaLayoutGuide`, `UIGlassEffect` / `UIGlassContainerEffect`, scroll edge effects.
  - **Apple Frameworks**: `FoundationModels` (`LanguageModelSession`, `@Generable`), `SwiftData` inheritance, Swift 6.2 concurrency, `InlineArray` & `Span`, `AppIntents`, `StoreKit`, `Chart3D`, `GeoToolbox`, `WidgetKit` / visionOS widgets.
- **Ponytail-Style Swift Conciseness**: Replaces 10-line imperative loops and redundant wrappers with 1-line Swift standard library higher-order functions (`map`, `compactMap`, `Dictionary(grouping:by:)`, `sorted(using:)`) and high-level Apple APIs.

---

## Installation

### 1. PyPI (`pip`)
```bash
pip install pr-forge-ai
```

### 2. Homebrew
```bash
brew tap shubhransh-gupta/tap
brew install pr-forge
```

### 3. GitHub Marketplace Action
Add `.github/workflows/pr-forge.yml` (or run `pr-forge init-pr-template`):
```yaml
on:
  issue_comment:
    types: [created]

jobs:
  forge:
    if: github.event.issue.pull_request && contains(github.event.comment.body, '/forge')
    runs-on: macos-latest
    permissions:
      contents: write
      pull-requests: write
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: shubhransh-gupta/pr-forge@v1
        with:
          api-key: ${{ secrets.GEMINI_API_KEY }}
          figma-token: ${{ secrets.FIGMA_TOKEN }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
```

### 4. As an AI Agent Skill (`SKILL.md`)
Copy `SKILL.md` and `pr_forge/skills/` into your agent's skills directory (Antigravity, Claude Code, Cursor, etc.).

---

## Quick Start

```bash
export GEMINI_API_KEY="..."
export FIGMA_TOKEN="..."   # optional, for live Figma node extraction

# Inspect bundled Xcode 27 + Ponytail skills
pr-forge skills

# Bootstrap PR template + GitHub workflow in any repo
pr-forge init-pr-template --repo .

# Run against a local PR spec file
pr-forge run --repo . --pr-file pr_spec.md --max-iterations 6

# Run directly against a live GitHub PR
pr-forge pr 42 --gh-repo owner/ios-app --repo . --auto-commit --post-comment
```

---

## PR Format Example

```markdown
## Template
- SwiftUI + @Observable, zero redundant service wrappers

## PRD
- [ ] Build a reorderable WorkoutGrid with Liquid Glass cards
- [ ] Persist workouts in SwiftData using class inheritance
- [ ] Add unit tests verifying sorting & grouping

## Figma
https://www.figma.com/design/ABC123/WorkoutApp?node-id=12-34

## Additional Skills
- ios-xcode27
- ponytail-swift
```

---

## License
MIT
