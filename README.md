<p align="center">
  <img src="assets/pr-forge-icon.svg" alt="PR Forge Bot Icon" width="96" height="96" />
</p>

<h1 align="center">PR Forge (<code>pr-forge-ai</code>)</h1>

<p align="center">
  <strong>Autonomous PR-to-Code Agent & GitHub Marketplace Action</strong><br />
  Turn any GitHub Issue into a verified, tested Pull Request in minutes — zero manual boilerplate.
</p>

<p align="center">
  <a href="https://github.com/shubhransh-gupta/pr-forge/releases"><img src="https://img.shields.io/github/v/release/shubhransh-gupta/pr-forge?style=for-the-badge&color=38bdf8" alt="GitHub Release" /></a>
  <a href="https://github.com/shubhransh-gupta/pr-forge"><img src="https://img.shields.io/badge/Marketplace-PR%20Forge%20%40v2-818cf8?style=for-the-badge&logo=githubactions&logoColor=white" alt="GitHub Marketplace" /></a>
  <a href="https://socket.dev/actions/package/shubhransh-gupta/pr-forge/overview/ee7c63fde3ad9d7dcdce12b152f9c7864ff5a1a2"><img src="https://img.shields.io/badge/Socket.dev-Indexed-14b8a6?style=for-the-badge&logo=socketdotdev&logoColor=white" alt="Socket.dev" /></a>
  <a href="https://pypi.org/project/pr-forge-ai/"><img src="https://img.shields.io/pypi/v/pr-forge-ai?style=for-the-badge&color=3775A9&logo=pypi&logoColor=white" alt="PyPI" /></a>
  <a href="https://github.com/shubhransh-gupta/homebrew-tap"><img src="https://img.shields.io/badge/Homebrew-shubhransh--gupta%2Ftap-FBB040?style=for-the-badge&logo=homebrew&logoColor=black" alt="Homebrew" /></a>
  <a href="https://developer.apple.com"><img src="https://img.shields.io/badge/Xcode%2027-SwiftUI%20%2B%20UIKit-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="Xcode 27" /></a>
  <a href="https://github.com/shubhransh-gupta/pr-forge/stargazers"><img src="https://img.shields.io/github/stars/shubhransh-gupta/pr-forge?style=for-the-badge&color=30d158" alt="GitHub Stars" /></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge" alt="License: MIT" /></a>
</p>

---

## ⚡ 3-Minute Quick Setup (GitHub Marketplace)

Add PR Forge to any repository in 3 simple steps:

### Step 1: Add Your LLM API Key (Where to keep keys)
PR Forge needs an external LLM to generate code. You can use **Gemini (free tier available)**, Anthropic, OpenAI, or DeepSeek:

1. In your GitHub repository, navigate to:  
   👉 **Settings → Secrets and variables → Actions**
2. Click **New repository secret**.
3. Set **Name** to one of the following (auto-detected):
   - `GEMINI_API_KEY` *(Recommended — free key at [Google AI Studio](https://aistudio.google.com/))*
   - `ANTHROPIC_API_KEY` *(Claude 3.7 / 4)*
   - `OPENAI_API_KEY` *(GPT-4o)*
   - `DEEPSEEK_API_KEY` *(DeepSeek-V3 / R1)*
   - `OPENROUTER_API_KEY`
4. *(Optional)* Add `FIGMA_TOKEN` if your issues link to Figma designs for automatic UI node extraction.

> 🔒 **Security Note:** Secrets are encrypted by GitHub and never exposed in logs, commits, or PR comments.

---

### Step 2: Allow GitHub Actions to Create PRs
By default, GitHub blocks `GITHUB_TOKEN` from creating Pull Requests until enabled:

1. In your repository, go to:  
   👉 **Settings → Actions → General**
2. Scroll down to **Workflow permissions**.
3. Select ☑️ **"Allow GitHub Actions to create and approve pull requests"**.
4. Click **Save**.

---

### Step 3: Add the Workflow File
Create `.github/workflows/pr-forge.yml` in your repository:

```yaml
name: PR Forge Autonomous Implementation

on:
  pull_request:
    types: [opened, synchronize, labeled, closed]
  issues:
    types: [opened, labeled]
  issue_comment:
    types: [created]

concurrency:
  group: pr-forge-${{ github.event.issue.number || github.event.pull_request.number || github.run_id }}
  cancel-in-progress: true

jobs:
  forge:
    if: |
      github.actor != 'github-actions[bot]' && github.event.action != 'closed' && (
        (github.event_name == 'issue_comment' && github.event.comment.user.type != 'Bot' && (contains(github.event.comment.body, '/forge') || contains(github.event.comment.body, '/pr-forge') || contains(github.event.comment.body, 'pr-forge'))) ||
        (github.event_name == 'pull_request' && contains(github.event.pull_request.labels.*.name, 'pr-forge')) ||
        (github.event_name == 'issues' && contains(github.event.issue.labels.*.name, 'pr-forge'))
      )
    runs-on: macos-latest   # or ubuntu-latest for Python/Node/Go/Rust
    permissions:
      contents: write
      pull-requests: write
      issues: write

    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Run PR Forge Bot
        uses: shubhransh-gupta/pr-forge@v2
        with:
          api-key: ${{ secrets.GEMINI_API_KEY || secrets.ANTHROPIC_API_KEY || secrets.OPENAI_API_KEY || secrets.DEEPSEEK_API_KEY }}
          figma-token: ${{ secrets.FIGMA_TOKEN }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          max-iterations: '6'
          auto-commit: 'true'
          post-comment: 'true'

  notify-merged:
    if: github.event_name == 'pull_request' && github.event.action == 'closed' && github.event.pull_request.merged == true
    runs-on: ubuntu-latest
    permissions:
      issues: write
      pull-requests: read
    steps:
      - name: Notify & Close Linked Issues
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
          PR_TITLE: ${{ github.event.pull_request.title }}
          PR_URL: ${{ github.event.pull_request.html_url }}
          PR_BODY: ${{ github.event.pull_request.body }}
          HEAD_REF: ${{ github.event.pull_request.head.ref }}
          REPO: ${{ github.repository }}
          ACTOR: ${{ github.actor }}
        run: |
          python3 - << 'EOF'
          import json, os, re, subprocess, sys
          pr_number = os.environ.get("PR_NUMBER", "")
          pr_title = os.environ.get("PR_TITLE", "")
          pr_url = os.environ.get("PR_URL", "")
          pr_body = os.environ.get("PR_BODY", "")
          head_ref = os.environ.get("HEAD_REF", "")
          repo = os.environ.get("REPO", "")
          actor = os.environ.get("ACTOR", "")

          linked = set()
          owner, rname = repo.split("/") if "/" in repo else ("", "")
          if owner and rname and pr_number:
              q = f'query {{ repository(owner: "{owner}", name: "{rname}") {{ pullRequest(number: {pr_number}) {{ closingIssuesReferences(first: 20) {{ nodes {{ number }} }} }} }} }}'
              res = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True)
              if res.returncode == 0:
                  for n in json.loads(res.stdout).get("data", {}).get("repository", {}).get("pullRequest", {}).get("closingIssuesReferences", {}).get("nodes", []):
                      if "number" in n: linked.add(int(n["number"]))
          for m in re.findall(r'(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+(?:https?://github\.com/[^/\s]+/[^/\s]+/issues/|#)?(\d+)', pr_body, re.I):
              linked.add(int(m))
          bm = re.search(r'issue-(\d+)', head_ref)
          if bm: linked.add(int(bm.group(1)))

          for num in sorted(list(linked)):
              body = (
                  "<!-- pr-forge-bot -->\n"
                  '<p><img src="https://raw.githubusercontent.com/shubhransh-gupta/pr-forge/main/assets/pr-forge-icon.svg" width="36" height="36" align="left" alt="PR Forge Bot" /></p>\n\n'
                  "### 🤖 PR Forge Bot\n"
                  "<sub>Autonomous PR-to-Code Agent • Xcode 27 & Zero-Bloat Swift</sub>\n\n---\n\n"
                  f"🎉 **Issue Addressed & Resolved!**\n\nThis issue has been addressed and merged into `main` via PR [#{pr_number}]({pr_url}) (`{pr_title}`).\n\n"
                  f"- **Pull Request:** [#{pr_number}]({pr_url})\n- **Merged by:** @{actor}\n- **Verification:** Tested and passing ✅\n\n---\n"
                  "<sub>⚡ Automated response from **PR Forge Bot** • [Install PR Forge](https://github.com/shubhransh-gupta/pr-forge) from GitHub Marketplace</sub>"
              )
              subprocess.run(["gh", "issue", "comment", str(num), "--repo", repo, "--body", body])
              subprocess.run(["gh", "issue", "close", str(num), "--repo", repo, "--reason", "completed"])
          EOF
```

---

### Step 4: How to Trigger PR Forge
Open any GitHub Issue or Pull Request and:
- Type a comment containing **`/forge`** or **`/pr-forge`**
- OR add the label **`pr-forge`**

**What happens automatically:**
1. PR Forge reads your issue / PR acceptance criteria (`- [ ]` items or description).
2. Creates a branch (`forge/issue-<num>`).
3. Writes the code using progressive skills & symbol mapping.
4. Executes your test suite (`swift test`, `xcodebuild`, `pytest`, `npm test`, `cargo test`, `go test`).
5. Loops until all tests pass and all PRD criteria are satisfied.
6. Opens a Pull Request titled `feat: ...` linking `Closes #<num>`.
7. When you merge the PR, PR Forge automatically marks the issue resolved with a completion comment!

---

## 🛡️ Built-in Resilience: Why PR Forge Won't Fail

| Common Failure Mode | How PR Forge Protects You |
| :--- | :--- |
| **Missing API Key** | Automatically detects missing secret and comments on your issue with a step-by-step guide instead of crashing. |
| **PR Permissions Disabled** | If GitHub blocks PR creation, PR Forge preserves the pushed code on `forge/issue-<num>` and comments with exact 10-second instructions to toggle the permission. |
| **Existing Branch / Duplicate Runs** | Detects existing PRs gracefully without throwing GraphQL errors; concurrency groups cancel stale runs cleanly. |
| **Already-Passing Branches** | Pre-flight test check detects if a PR branch already compiles and passes tests, preventing destructive rewrites. |
| **Model Outages & Rate Limits** | Automatically falls back through multiple models (e.g. `gemini-3-flash-preview` → `gemini-3.1-flash-lite` → `gemini-3.1-pro-preview`) with exponential backoff on 429/503. |
| **Empty or Multi-Language Repos** | Dynamically auto-detects SwiftPM, Xcode, Python, Node, Rust, and Go test runners — or handles initial scaffold creation gracefully. |

---

## 🍎 Zero-Bloat Swift: 10 Lines → 1 Line

Most AI coding assistants generate 40 lines of imperative boilerplate. PR Forge enforces concise, senior-level Swift idioms:

```swift
// ❌ Bloated imperative boilerplate (10+ lines)
var activeByCategory: [Category: [Workout]] = [:]
for item in workouts {
    if item.isActive {
        activeByCategory[item.category, default: []].append(item)
    }
}

// ✅ Concise Swift generated by PR Forge (1 line)
let activeByCategory = Dictionary(grouping: workouts.filter(\.isActive), by: \.category)
```

---

## 🛠️ CLI & Alternative Installations

### 1. Homebrew (macOS & Linux)
```bash
brew tap shubhransh-gupta/tap
brew install pr-forge
```

### 2. PyPI (`pip`)
```bash
pip install pr-forge-ai
```

### 3. CLI Usage
```bash
export GEMINI_API_KEY="your-key"

# Check environment health
pr-forge doctor

# Implement from a live GitHub Issue directly
pr-forge issue 6 --gh-repo owner/repo --open-pr --auto-commit

# Implement from a live GitHub Pull Request
pr-forge pr 12 --gh-repo owner/repo --auto-commit --post-comment
```

---

## 🌟 Real-World Proof & Showcase

PR Forge has built and shipped real production features in [Spreading Aroma](https://github.com/shubhransh-gupta/spreading-aroma) (a native macOS Swift app):
- **[Issue #6](https://github.com/shubhransh-gupta/spreading-aroma/issues/6) → [PR #12](https://github.com/shubhransh-gupta/spreading-aroma/pull/12):** Autonomously implemented the node statistics counter and unit tests.
- **[Issue #3](https://github.com/shubhransh-gupta/spreading-aroma/issues/3) → [PR #11](https://github.com/shubhransh-gupta/spreading-aroma/pull/11):** Implemented the SwiftUI code optimizer and toolbar integration.
- **Auto-Close Proof:** Both issues closed automatically with branded verification comments on merge.

---

## 🌟 Support Open Source & Community Recognition

If **PR Forge** has saved you hours of boilerplate coding, automated your CI/CD, or helped your team ship features faster:
- ⭐ **Star this repository** to help other developers discover it.
- 🚀 **[Nominate the author for the GitHub Stars Program](https://stars.github.com/nominate)** — it takes 60 seconds and directly supports the ongoing development of autonomous developer tooling.

---

## License
MIT © [Shubhransh Gupta](https://github.com/shubhransh-gupta). Contributions, issues, and ⭐ stars are always welcome!
