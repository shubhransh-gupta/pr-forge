# PR Forge — Launch & Marketing Kit

## 1. Publishing Checklist (GitHub Marketplace, PyPI, Homebrew)

1. **Create & Push GitHub Repo**:
   ```bash
   cd pr-forge
   git init && git add . && git commit -m "feat: initial PR Forge v0.1.0 release"
   gh repo create shubhransh-gupta/pr-forge --public --source=. --push
   git tag v0.1.0 && git push origin v0.1.0
   ```
2. **GitHub Marketplace**:
   - Open `https://github.com/shubhransh-gupta/pr-forge` -> **Draft a new release** -> tag `v0.1.0` -> check **"Publish this Action to the GitHub Marketplace"** (`action.yml` is already configured with `branding` + `inputs`).
3. **PyPI (`pip install pr-forge-ai`)**:
   - Configure **Trusted Publishing** on `https://pypi.org/manage/account/publishing/` for `shubhransh-gupta/pr-forge` (`ci-publish.yml`), OR upload locally:
     ```bash
     pip install build twine
     python -m build
     twine upload dist/*
     ```
4. **Homebrew Tap (`brew install shubhransh-gupta/tap/pr-forge`)**:
   - Compute tarball SHA256 after tagging `v0.1.0`:
     ```bash
     curl -sL https://github.com/shubhransh-gupta/pr-forge/archive/refs/tags/v0.1.0.tar.gz | shasum -a 256
     ```
   - Update `sha256` in `Formula/pr-forge.rb` and push to `shubhransh-gupta/homebrew-tap`.

---

## 2. Ready-to-Post Reddit Drafts

> Note: Create/verify your Reddit account manually (Reddit requires email verification & CAPTCHA) before posting, and follow each subreddit's Show-Off / Self-Promotion rules.

### Draft A — `r/iOSProgramming` & `r/swift`
**Title:** I built PR Forge — a token-efficient PR-to-Code agent with Xcode 27 SwiftUI/UIKit skills & Ponytail-style Swift optimization

**Body:**
Most PR coding bots dump huge files into context, burn tokens, and generate 40 lines of imperative boilerplate when 3 lines of Swift would do.

I built **PR Forge** (`pr-forge-ai`) — an open-source GitHub Action + CLI + Agent Skill designed specifically to take a **PR Template + PRD + Figma link/tokens + Skills** and implement the feature in an iterative verify-and-reiterate loop until tests pass and every PRD checkbox is audited complete.

What makes it different for Apple/iOS devs:
- **Xcode 27 / SDK 27 ready**: Understands `@State` macro migration rules, `@ContentBuilder` unification, `.reorderable()` / `.reorderContainer`, `swipeActionsContainer()`, `ToolbarOverflowMenu`, Liquid Glass (`.glassEffect()` / `UIGlassEffect`), `WebView`/`WebPage`, `FoundationModels`, `SwiftData` class inheritance, `InlineArray`/`Span`, and UIKit `traitCollection.displayScale` modernization.
- **Ponytail-style Swift conciseness**: Enforces a "ladder of laziness" — preferring `map`/`compactMap`/`Dictionary(grouping:by:)`/`KeyPathComparator` and high-level Apple APIs over verbose loops and redundant wrapper classes.
- **Lower token usage**: Progressive skill loading + symbol-map planning + Figma vector pruning + an O(1) rolling iteration ledger.

Install via `pip install pr-forge-ai`, Homebrew (`Formula/pr-forge.rb`), or drop `shubhransh-gupta/pr-forge@v1` into `.github/workflows/`.
Repo: https://github.com/shubhransh-gupta/pr-forge

Would love feedback from Swift/iOS engineers — especially on which Xcode 27 edge cases or Ponytail patterns you'd want added next!

---

### Draft B — `r/SideProject`
**Title:** Open-sourced PR Forge: drop a PRD + Figma + Skills into a GitHub PR and let it iterate until all checklist items & tests pass

**Body:**
I got tired of AI PR agents stopping after one half-baked commit or blowing through API credits by re-sending the entire codebase on every retry.

So I built **PR Forge** (`pip install pr-forge-ai` / GitHub Marketplace Action):
1. Parses `## Template`, `## PRD`, `## Figma`, and `## Additional Skills` from any PR.
2. Uses symbol maps, pruned Figma trees, and progressive skill loading to cut token usage.
3. Loops through **Implement -> Build/Test -> Self-Audit PRD checklist -> Reiterate** until every acceptance criterion passes.
4. Ships with distilled Xcode 27 iOS skills + Ponytail-style minimal code rules.

Repo: https://github.com/shubhransh-gupta/pr-forge — curious how you handle PRD-to-PR workflows on your team!
