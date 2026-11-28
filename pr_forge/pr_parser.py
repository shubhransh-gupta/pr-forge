"""
Parser for Pull Request templates, PRDs, Figma links/specs, and custom skill references.
"""

from dataclasses import dataclass, field
import json
import os
import re
import subprocess
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import requests


@dataclass
class FigmaReference:
    """Extracted Figma file/node reference or inline spec."""

    url: str = ""
    file_key: str = ""
    node_id: str = ""
    inline_spec: str = ""


@dataclass
class RequirementItem:
    """Single verifiable PRD acceptance criterion."""

    id: str
    text: str
    done: bool = False


@dataclass
class PRContext:
    """Structured context extracted from a Pull Request description or spec file."""

    title: str = ""
    raw_body: str = ""
    template: str = ""
    prd: str = ""
    figma_specs: List[FigmaReference] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    requirements: List[RequirementItem] = field(default_factory=list)
    changed_files_hint: List[str] = field(default_factory=list)
    pr_number: Optional[int] = None
    issue_number: Optional[int] = None
    repo_slug: Optional[str] = None

    def completion_ratio(self) -> Tuple[int, int]:
        done_count = sum(1 for r in self.requirements if r.done)
        return done_count, len(self.requirements)

    def all_requirements_complete(self) -> bool:
        return bool(self.requirements) and all(r.done for r in self.requirements)


_SECTION_ALIASES: Dict[str, str] = {
    "template": "template",
    "pr template": "template",
    "architecture": "template",
    "scaffold": "template",
    "prd": "prd",
    "requirements": "prd",
    "product requirements": "prd",
    "acceptance criteria": "prd",
    "spec": "prd",
    "specification": "prd",
    "what to build": "prd",
    "goal": "prd",
    "feature": "prd",
    "task": "prd",
    "description": "prd",
    "issue": "prd",
    "figma": "figma",
    "design": "figma",
    "ui spec": "figma",
    "design tokens": "figma",
    "skills": "skills",
    "additional skills": "skills",
    "rules": "skills",
    "constraints": "skills",
}

_FIGMA_URL_RE = re.compile(
    r"https?://(?:www\.)?figma\.com/(?:file|design|proto)/([A-Za-z0-9]+)(?:/[^\s\)]*)?"
)


def parse_figma_url(url: str) -> FigmaReference:
    """Extract file_key and node_id (normalized to ':' separator) from a Figma URL."""
    m = _FIGMA_URL_RE.search(url)
    file_key = m.group(1) if m else ""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    raw_node = qs.get("node-id", qs.get("node_id", [""]))[0]
    node_id = raw_node.replace("-", ":") if raw_node else ""
    return FigmaReference(url=url.strip(), file_key=file_key, node_id=node_id)


def _split_markdown_sections(body: str) -> Dict[str, str]:
    """Split markdown body into canonical sections using top-level/second-level headings."""
    sections: Dict[str, List[str]] = {"_preamble": []}
    current = "_preamble"
    heading_re = re.compile(r"^\s{0,3}#{1,4}\s+(.+?)\s*$")

    for line in body.splitlines():
        hm = heading_re.match(line)
        if hm:
            raw_heading = re.sub(r"[^\w\s-]", "", hm.group(1)).strip().lower()
            canonical = _SECTION_ALIASES.get(raw_heading)
            if canonical is None:
                for alias, target in _SECTION_ALIASES.items():
                    if alias in raw_heading:
                        canonical = target
                        break
            current = canonical or raw_heading
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def _extract_requirements(prd_text: str, full_body: str) -> List[RequirementItem]:
    """Extract verifiable checklist or bulleted items from PRD/body."""
    source = prd_text or full_body
    items: List[RequirementItem] = []
    checkbox_re = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+(.+)$")
    bullet_re = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.+)$")

    for line in source.splitlines():
        cm = checkbox_re.match(line)
        if cm:
            items.append(
                RequirementItem(
                    id=f"REQ-{len(items) + 1}",
                    text=cm.group(2).strip(),
                    done=(cm.group(1).lower() == "x"),
                )
            )
    if items:
        return items

    # Fall back to bullets inside explicit PRD section only (avoid noise from unrelated prose)
    if prd_text:
        for line in prd_text.splitlines():
            bm = bullet_re.match(line)
            if bm:
                text = bm.group(1).strip()
                if len(text) > 4:
                    items.append(RequirementItem(id=f"REQ-{len(items) + 1}", text=text, done=False))

    if not items and source.strip():
        first_chunk = re.split(r"(?<=[.!?])\s+", source.strip())[0]
        summary_text = first_chunk[:280].strip() or source.strip()[:280]
        items.append(RequirementItem(id="REQ-1", text=summary_text, done=False))
    return items


def _extract_skills(skills_text: str, full_body: str) -> List[str]:
    """Extract skill names, relative paths, or URLs from Skills section or HTML directives."""
    found: List[str] = []

    directive_re = re.compile(r"<!--\s*pr-forge-skills:\s*(.+?)\s*-->", re.IGNORECASE)
    for m in directive_re.finditer(full_body):
        found.extend([s.strip() for s in re.split(r"[,\s]+", m.group(1)) if s.strip()])

    if skills_text:
        for line in skills_text.splitlines():
            cleaned = re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", line).strip()
            cleaned = cleaned.strip("`").strip()
            if not cleaned:
                continue
            # Support comma-separated inline list or "name: desc"
            if "," in cleaned and not cleaned.startswith("http"):
                for part in cleaned.split(","):
                    token = part.strip().strip("`")
                    if token:
                        found.append(token)
            else:
                token = cleaned.split()[0].strip("`:,") if " " in cleaned and "/" not in cleaned else cleaned
                if token:
                    found.append(token)

    # Deduplicate preserving order
    return list(dict.fromkeys(found))


def parse_pr_markdown(
    body: str,
    title: str = "",
    pr_number: Optional[int] = None,
    issue_number: Optional[int] = None,
    repo_slug: Optional[str] = None,
    changed_files: Optional[List[str]] = None,
) -> PRContext:
    """Parse a PR body/template markdown string into structured PRContext."""
    sections = _split_markdown_sections(body)
    template = sections.get("template", "")
    prd = sections.get("prd", "") or sections.get("_preamble", "")
    figma_raw = sections.get("figma", "")
    skills_raw = sections.get("skills", "")

    figma_refs: List[FigmaReference] = []
    seen_urls = set()
    for match in _FIGMA_URL_RE.finditer(figma_raw + "\n" + body):
        url = match.group(0)
        if url not in seen_urls:
            seen_urls.add(url)
            figma_refs.append(parse_figma_url(url))

    if figma_raw and not figma_refs:
        figma_refs.append(FigmaReference(inline_spec=figma_raw))
    elif figma_raw and figma_refs:
        figma_refs[0].inline_spec = figma_raw

    return PRContext(
        title=title.strip(),
        raw_body=body,
        template=template,
        prd=prd,
        figma_specs=figma_refs,
        skills=_extract_skills(skills_raw, body),
        requirements=_extract_requirements(sections.get("prd", ""), body),
        changed_files_hint=changed_files or [],
        pr_number=pr_number,
        issue_number=issue_number,
        repo_slug=repo_slug,
    )


def _fetch_github_item(
    repo_slug: str,
    number: int,
    is_pr: bool,
    github_token: Optional[str] = None,
) -> PRContext:
    """Fetch PR or Issue title, body, and changed files via GitHub REST API or `gh` CLI."""
    token = github_token or os.getenv("GITHUB_TOKEN")
    if token:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        }
        kind_path = "pulls" if is_pr else "issues"
        resp = requests.get(
            f"https://api.github.com/repos/{repo_slug}/{kind_path}/{number}",
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        changed: List[str] = []
        if is_pr:
            files_resp = requests.get(
                f"https://api.github.com/repos/{repo_slug}/pulls/{number}/files",
                headers=headers,
                timeout=20,
            )
            changed = [f["filename"] for f in files_resp.json()] if files_resp.ok else []
        return parse_pr_markdown(
            body=data.get("body") or "",
            title=data.get("title") or "",
            pr_number=number if is_pr else None,
            issue_number=None if is_pr else number,
            repo_slug=repo_slug,
            changed_files=changed,
        )

    cmd = (
        ["gh", "pr", "view", str(number), "--repo", repo_slug, "--json", "title,body,files"]
        if is_pr
        else ["gh", "issue", "view", str(number), "--repo", repo_slug, "--json", "title,body"]
    )
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        label = "PR" if is_pr else "Issue"
        raise RuntimeError(f"Failed to fetch {label} #{number} from {repo_slug}: {res.stderr.strip()}")
    payload = json.loads(res.stdout)
    changed = [f.get("path", "") for f in payload.get("files", []) if f.get("path")] if is_pr else []
    return parse_pr_markdown(
        body=payload.get("body") or "",
        title=payload.get("title") or "",
        pr_number=number if is_pr else None,
        issue_number=None if is_pr else number,
        repo_slug=repo_slug,
        changed_files=changed,
    )


def fetch_github_pr(repo_slug: str, pr_number: int, github_token: Optional[str] = None) -> PRContext:
    """Fetch PR title, body, and changed files via GitHub REST API or `gh` CLI."""
    return _fetch_github_item(repo_slug, pr_number, is_pr=True, github_token=github_token)


def fetch_github_issue(repo_slug: str, issue_number: int, github_token: Optional[str] = None) -> PRContext:
    """Fetch GitHub Issue title and body (Template/PRD/Figma/Skills) for zero-commit Issue-to-PR flows."""
    return _fetch_github_item(repo_slug, issue_number, is_pr=False, github_token=github_token)
