---
name: pr-forge
description: >-
  Token-efficient PR-to-Production engineering skill & autonomous loop with Xcode 27 iOS
  knowledge (SwiftUI 27, UIKit Modernization, Apple Frameworks) and Zero-Bloat Swift optimization.
  Use when implementing features from a PR template, PRD, Figma spec, or building iOS/Swift apps from scratch.
---

# PR Forge Skill (Xcode 27 + Zero-Bloat Swift + PR Loop)

Follow this progressive-loading workflow to build complete solutions from a PR, PRD, Figma spec, or custom skill set using minimal tokens.

## Step 1: Parse Inputs Without Bloat
- Extract the **Template** (architecture/conventions), **PRD** (numbered/checkbox acceptance criteria), **Figma** (layout/tokens only — strip vector noise), and **Additional Skills** requested by the PR.
- Inspect the repository structure via a symbol map before reading full files.

## Step 2: Load Only Relevant Skill References
Read only the modules needed for the task from `pr_forge/skills/`:
- Always apply `pr_forge/skills/pr-token-efficiency.md`
- Swift / iOS / macOS tasks: read `pr_forge/skills/swift-concise.md` (1-line higher-order Swift, Zero-Bloat Decision Ladder)
- SwiftUI / Xcode 27 UI: read `pr_forge/skills/swiftui-27.md` (`@State` macro rules, `@ContentBuilder`, `.reorderable()`, `swipeActionsContainer()`, Liquid Glass, `ToolbarOverflowMenu`, `WebView`, `AlarmKit`)
- UIKit tasks: read `pr_forge/skills/uikit-modern.md` (`traitCollection.displayScale`, `SceneDelegate`, `UIGlassEffect`, `safeAreaLayoutGuide`)
- Apple system frameworks: read `pr_forge/skills/apple-frameworks.md` (`FoundationModels`, `SwiftData` inheritance, Swift 6.2 concurrency, `InlineArray`/`Span`, `AppIntents`, `StoreKit`, `Chart3D`, `GeoToolbox`)

## Step 3: Zero-Bloat Swift Enforcement
Before finalizing any Swift code, ask:
1. Can a 10-line loop be replaced by `map`, `compactMap`, `Dictionary(grouping:by:)`, `sorted(using:)`, or `reduce`?
2. Can a custom wrapper/service be replaced directly by native Foundation, SwiftUI, SwiftData, or `URLSession.shared.data(from:)`?
3. Are `@State`, `@Observable`, and Swift 6.2 concurrency rules respected without boilerplate?

## Step 4: Verify & Reiterate Until Complete
1. Run `swift test`, `xcodebuild`, or the project's test command.
2. Audit every PRD acceptance criterion `[x]` vs `[ ]` against the actual diff.
3. Keep iterating in a compact state summary until all tests pass and every PRD item is verified complete.
