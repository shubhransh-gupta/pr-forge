# PR Forge — Master Launch & Omnichannel Marketing Kit

This kit contains ready-to-copy launch copy, social posts, community threads, and submission templates for launching **PR Forge** on the GitHub Marketplace, Product Hunt, X (Twitter), LinkedIn, Hacker News, and Reddit.

---

## 1. GitHub Marketplace Publishing Guide

`action.yml` is already fully configured with required metadata:
- **Name:** `PR Forge — PR-to-Code Autonomous Agent`
- **Branding:** `icon: 'cpu'`, `color: 'blue'`
- **Author:** `Shubhransh Gupta`
- **Version tag:** `v1` (points to the latest autonomous issue-to-PR engine)

### Steps to Publish:
1. Open the release draft on GitHub:  
   👉 [https://github.com/shubhransh-gupta/pr-forge/releases/new](https://github.com/shubhransh-gupta/pr-forge/releases/new)
2. **Choose a tag:** Select `v1` (or create `v1.0.0`).
3. **Target:** `main`.
4. **Release Title:** `PR Forge v1.0.0 — Autonomous PR-to-Code Agent with Xcode 27 & Zero-Bloat Swift`.
5. **Marketplace Checkbox:** Check ☑️ **"Publish this Action to the GitHub Marketplace"**.
6. **Categories:**
   - Primary: `Continuous integration`
   - Secondary: `Code quality` or `Utilities`
7. Click **"Publish release"**.

---

## 2. Product Hunt Launch Kit

### Details
- **Product Name:** PR Forge
- **Tagline:** Autonomous Issue-to-PR bot with Xcode 27 & Zero-Bloat Swift
- **Categories:** Developer Tools, GitHub, Artificial Intelligence, Open Source, iOS
- **Website URL:** `https://github.com/shubhransh-gupta/pr-forge`

### Short Description (60 chars)
Autonomous PR-to-code agent that turns issues into tested PRs.

### Description (260 chars)
PR Forge is a token-efficient GitHub Action & CLI agent. Comment `/forge` on any GitHub Issue: PR Forge autonomously creates a branch, implements the code with Xcode 27 & concise Swift skills, verifies tests in CI/CD, opens a PR, and closes the issue on merge.

### Maker's First Comment
> Hey Product Hunt! 👋
> 
> I built **PR Forge** because every AI coding agent I tried suffered from two huge problems:
> 1. **Context Bloat:** They dump the entire repository into prompt context, burning tokens and hitting rate limits after 2 retries.
> 2. **Half-Baked Code:** They produce verbose, outdated code (like old UIKit boilerplate or redundant Group wrappers) and leave the engineer to manually debug compilation errors.
> 
> **PR Forge changes that:**
> - 🤖 **Zero-Commit Issue-to-PR:** Just label an issue `pr-forge` or comment `/forge`. PR Forge clones your repo in GitHub Actions, writes the implementation under `PR Forge Bot`, runs your test suite (`swift test`, `pytest`, `npm test`), and opens a verified Pull Request.
> - ⚡ **Token-Efficient Progressive Loading:** Extracts targeted symbol maps, prunes Figma vector blobs, and dynamically loads distilled skills only when relevant — reducing token overhead by up to 60%.
> - 🍏 **Xcode 27 & Zero-Bloat Swift:** Native support for modern Swift 6 concurrency, Liquid Glass (`.glassEffect()`), SwiftUI 27 macros, and concise functional idioms instead of 40-line boilerplate loops.
> - 🎉 **Complete Lifecycle:** Once the PR is merged, PR Forge Bot automatically comments on the issue and marks it resolved.
> 
> Check out the live real-world showcase on [Spreading Aroma](https://github.com/shubhransh-gupta/spreading-aroma), where PR Forge built the node statistics counter, code optimizer, and test suites autonomously!
> 
> PR Forge is 100% open-source under MIT. You can install it via GitHub Marketplace (`shubhransh-gupta/pr-forge@v1`), Homebrew (`brew install shubhransh-gupta/tap/pr-forge`), or PyPI (`pip install pr-forge-ai`).
> 
> I'd love to hear your thoughts, feedback, and what skills you want us to add next!

---

## 3. X (Twitter) Launch Thread

### Tweet 1 (Hook + Video / Screenshot)
> Stop manually writing boilerplate PRs.
> 
> Introducing PR Forge: an open-source GitHub Action & CLI agent that turns any GitHub Issue into a tested, verified Pull Request in minutes.
> 
> Just comment `/forge` on your issue.
> 
> Here's how it works 👇 🧵
> [Link: https://github.com/shubhransh-gupta/pr-forge]

### Tweet 2 (The Problem)
> Most AI agents fail on PRs for two reasons:
> 1. They dump your whole codebase into context and burn \$5/run.
> 2. They stop at the first code edit without running tests, leaving you with broken builds.
> 
> PR Forge fixes both with a verify-and-reiterate loop + token pruning.

### Tweet 3 (Zero-Bloat Swift & Xcode 27)
> For Apple developers, PR Forge is a superpower.
> 
> It ships with built-in skills for:
> • Xcode 27 & iOS 27 SDKs
> • Swift 6 `@State` macro & concurrency
> • Liquid Glass (`.glassEffect()`)
> • Zero-Bloat Swift (concise functional idioms, zero redundant Group wrappers)

### Tweet 4 (Live Proof)
> Does it actually work?
> 
> We tested it live on Spreading Aroma (a native macOS Swift app). PR Forge autonomously:
> • Built the node statistics counter
> • Created unit tests
> • Passed `swift test` in GitHub Actions
> • Opened PR #12 and closed Issue #6 on merge!
> 
> [Image / Link: https://github.com/shubhransh-gupta/spreading-aroma/pull/12]

### Tweet 5 (Call to Action)
> PR Forge is free and open source:
> 
> 📦 GitHub Marketplace: `shubhransh-gupta/pr-forge@v1`
> 🍺 Homebrew: `brew install shubhransh-gupta/tap/pr-forge`
> 🐍 PyPI: `pip install pr-forge-ai`
> 
> Star the repo on GitHub: https://github.com/shubhransh-gupta/pr-forge
> 
> RT if you want autonomous PRs on your team! 🔄

---

## 4. LinkedIn Post

**Headline:** Introducing PR Forge: Autonomous Issue-to-PR Development for Modern Engineering Teams 🚀

**Post Copy:**
> As engineering teams scale, senior developers spend hours writing repetitive boilerplate, resolving standard issue tickets, and manually iterating on CI test failures.
> 
> Today, I'm open-sourcing **PR Forge** — an autonomous PR-to-Code agent that runs directly inside GitHub Actions.
> 
> 💡 **How it works:**
> 1. A product manager or engineer opens an issue with acceptance criteria or a Figma link.
> 2. You comment `/forge` or add the `pr-forge` label.
> 3. PR Forge checks out the repository, writes the code, executes your CI/CD test suite (`swift test`, `pytest`, `npm test`), iterates until 100% of tests pass, and opens a Pull Request on your behalf.
> 4. When merged, PR Forge automatically verifies the fix and closes the linked issue with a completion audit.
> 
> 🔬 **Why we built it differently:**
> • **Token-Efficient Context Optimization:** Employs symbol maps and progressive skill loading to reduce LLM token usage by up to 60%.
> • **Platform-Specific Craftsmanship:** Packed with distilled knowledge for Xcode 27, Swift 6 strict concurrency, and Zero-Bloat Swift rules.
> • **Zero Host Dependencies:** Completely containerized in GitHub Actions or runnable locally via Homebrew & PyPI.
> 
> We ran PR Forge through real-world trials on Spreading Aroma, where it autonomously implemented features, generated test suites, and pushed passing PRs end-to-end.
> 
> Explore the repo, install the GitHub Action, or run it via CLI:
> 🔗 GitHub: https://github.com/shubhransh-gupta/pr-forge
> 
> How is your team automating issue-to-PR workflows? Let's discuss in the comments!

---

## 5. Hacker News (Show HN)

**Title:** Show HN: PR Forge – Token-efficient GitHub Action that implements issues into tested PRs

**Post Body:**
> Hi HN,
> 
> I built PR Forge (https://github.com/shubhransh-gupta/pr-forge), an open-source agent that takes a GitHub Issue (or PR with a PRD / Figma link) and implements it in an autonomous verify-and-reiterate loop until CI tests pass.
> 
> Existing code agents often suffer from two issues:
> 1. Context stuffing: Ingesting whole repositories into LLM prompts burns through tokens and context windows. PR Forge uses symbol mapping, progressive skill loading, and Figma vector pruning to only feed relevant AST nodes.
> 2. Lack of self-verification: Agents frequently guess code and exit. PR Forge runs a tight loop: Plan -> Edit -> Test (`swift test`, `pytest`, `npm test`) -> Self-Audit PRD Acceptance Criteria -> Reiterate.
> 
> It also bundles distilled domain skills for Xcode 27 and modern Swift 6 (strict concurrency, Liquid Glass, avoiding imperative boilerplate).
> 
> It runs as:
> - A GitHub Action (`shubhransh-gupta/pr-forge@v1`)
> - A CLI tool (`brew install shubhransh-gupta/tap/pr-forge` or `pip install pr-forge-ai`)
> - An agent skill (`SKILL.md`) for Antigravity, Claude Code, and Cursor.
> 
> Code & Architecture: https://github.com/shubhransh-gupta/pr-forge
> 
> Feedback on the agent loop, context optimizer, or skill architecture is very welcome!

---

## 6. Reddit Community Posts

### Subreddit: `r/iOSProgramming` & `r/swift`
**Title:** I built an open-source GitHub Action that implements issues & opens tested PRs using modern Swift 6 & Xcode 27 rules

**Body:**
> Hey everyone,
> 
> Like many of you, I've tried using AI coding assistants on iOS projects, but was constantly frustrated by:
> 1. AI generating outdated iOS 14 / UIKit boilerplate instead of modern Swift 6 / SwiftUI APIs.
> 2. Redundant wrapper views (like unnecessary `Group { ... }` wrappers or `.foregroundStyle(.primary)`).
> 3. AI making an edit, breaking the build, and giving up.
> 
> I built **PR Forge** (`pr-forge-ai`), an open-source agent that runs in GitHub Actions or your local terminal.
> 
> When you comment `/forge` on an issue:
> • It detects the project type (SwiftPM or Xcode `.xcodeproj`).
> • Applies progressive skills: `@State` macro rules, `.glassEffect()`, `WebView`/`WebPage` in SwiftUI, `InlineArray`, and functional Swift idioms.
> • Runs `swift test` or `xcodebuild`.
> • Self-audits every checkbox in your issue PRD.
> • Pushes a commit under `PR Forge Bot` and opens a PR.
> 
> We tested it end-to-end on a live macOS Swift project ([Spreading Aroma](https://github.com/shubhransh-gupta/spreading-aroma)), where it autonomously built a node statistics counter, code optimizer, and unit test suites that passed CI and merged cleanly.
> 
> Repo: https://github.com/shubhransh-gupta/pr-forge
> 
> What are the most annoying Swift/Xcode boilerplate patterns you'd want an autonomous agent to automate?

---

## 7. Awesome Lists Submission PRs

### Submission for `sdras/awesome-actions`
- **Category:** Development & Code Quality
- **Entry:** `- [PR Forge](https://github.com/shubhransh-gupta/pr-forge) - Token-efficient autonomous PR-to-code agent that implements issues, runs test verification loops, and opens tested Pull Requests.`

### Submission for `matteocrippa/awesome-swift`
- **Category:** Developer Tools / Automation
- **Entry:** `- [PR Forge](https://github.com/shubhransh-gupta/pr-forge) - Autonomous GitHub Action and CLI agent with distilled Xcode 27 and Zero-Bloat Swift skills.`
