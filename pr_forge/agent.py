"""
Autonomous PR-to-Production agent with progressive skills, Figma pruning,
Zero-Bloat Swift optimization, and iterative verify-and-reiterate loop.
"""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional

from .blast_radius import BlastRadiusReport, analyze_blast_radius
from .config import ForgeConfig
from .context_optimizer import (
    IterationLedger,
    build_symbol_map,
    collect_repo_files,
    read_targeted_files,
)
from .figma import resolve_figma_context
from .git_ops import GitRepo, enable_pr_auto_merge, format_pr_bot_comment, post_pr_comment
from .llm import UnifiedLLM
from .pr_parser import PRContext, parse_pr_markdown
from .quality_gate import (
    ReadinessReport,
    SmokeCodeGateResult,
    compute_readiness_score,
    run_smokecode_gate,
    scan_files_for_secrets,
)
from .review_responder import (
    ReviewCommentThread,
    fetch_pr_review_comments,
    format_review_context_prompt,
    reply_to_review_comment,
)
from .runner import BuildTestRunner
from .skill_loader import load_progressive_skills
from .swarm import WorktreeTask, WorktreeTaskResult, decompose_epic_requirements, run_parallel_worktrees
from .visual_proof import VisualProofResult, capture_visual_proof


@dataclass
class ForgeResult:
    success: bool
    iterations: int
    modified_files: List[str]
    requirements_done: int
    requirements_total: int
    build_command: str
    build_passed: bool
    token_usage: Dict[str, int]
    skills_loaded: List[str]
    skill_tokens_saved: int
    report_markdown: str
    branch: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)


def _extract_json_object(text: str) -> Dict[str, Any]:
    """Extract the first valid JSON object from an LLM response (fenced, raw, or scan)."""
    fenced = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidates = list(fenced)
    raw_match = re.search(r"\{.*\}", text, re.DOTALL)
    if raw_match:
        candidates.append(raw_match.group(0))
    for cand in candidates:
        try:
            parsed = json.loads(cand)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch == "{":
            try:
                parsed, _ = decoder.raw_decode(text[idx:])
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    return {}


class PRForgeAgent:
    """Implements PR specs end-to-end in a token-efficient verify-and-reiterate loop."""

    def __init__(
        self,
        config: Optional[ForgeConfig] = None,
        llm: Optional[UnifiedLLM] = None,
        runner: Optional[BuildTestRunner] = None,
    ):
        self.config = config or ForgeConfig()
        if llm is None and not self.config.verify_only:
            self.config.validate()
        self.repo_dir = self.config.target_repo_dir.resolve()
        self.git = GitRepo(self.repo_dir)
        self.runner = runner or BuildTestRunner(
            repo_dir=self.repo_dir,
            custom_cmd=self.config.test_command,
            timeout=self.config.timeout_per_run,
        )
        self.llm = llm or UnifiedLLM(
            provider=self.config.provider,
            model=self.config.model,
            api_key=self.config.api_key,
            base_url=self.config.base_url,
            timeout=self.config.timeout_per_run,
        )

    def _safe_write_files(self, file_map: Dict[str, str]) -> List[str]:
        written: List[str] = []
        root = self.repo_dir.resolve()
        for rel_path, content in file_map.items():
            if not isinstance(rel_path, str) or not isinstance(content, str):
                continue
            target = (root / rel_path).resolve()
            try:
                target.relative_to(root)
            except ValueError:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(rel_path)
        return written

    def _safe_apply_patches(self, patches: List[Dict[str, Any]]) -> List[str]:
        """Apply targeted search-and-replace edits to existing files safely."""
        modified: List[str] = []
        root = self.repo_dir.resolve()
        for patch in patches:
            if not isinstance(patch, dict):
                continue
            rel_path = patch.get("path")
            search = patch.get("search")
            replace = patch.get("replace")
            if not all(isinstance(v, str) for v in (rel_path, search, replace)) or not search:
                continue
            target = (root / rel_path).resolve()
            try:
                target.relative_to(root)
            except ValueError:
                continue
            if not target.is_file():
                continue
            content = target.read_text(encoding="utf-8", errors="ignore")
            if search in content:
                target.write_text(content.replace(search, replace, 1), encoding="utf-8")
                if rel_path not in modified:
                    modified.append(rel_path)
            else:
                # Normalization fallback for line-ending and whitespace discrepancies
                norm_search = search.replace("\r\n", "\n").strip()
                norm_content = content.replace("\r\n", "\n")
                if norm_search and norm_search in norm_content:
                    norm_replace = replace.replace("\r\n", "\n").strip()
                    target.write_text(norm_content.replace(norm_search, norm_replace, 1), encoding="utf-8")
                    if rel_path not in modified:
                        modified.append(rel_path)
        return modified

    def _select_target_files(
        self,
        pr_ctx: PRContext,
        symbol_map: str,
        system_prompt: str,
    ) -> List[str]:
        prompt = (
            "Select existing files to inspect (and/or note up to 5 paths) before implementing this PR.\n"
            "Return ONLY a JSON array of relative file paths (max 8).\n\n"
            f"PR Title: {pr_ctx.title}\n"
            f"PRD:\n{pr_ctx.prd[:2500]}\n\n"
            f"Changed files hint: {json.dumps(pr_ctx.changed_files_hint)}\n\n"
            f"Repository Symbol Map:\n{symbol_map}"
        )
        resp = self.llm.generate(prompt, system_instruction=system_prompt)
        match = re.search(r"\[.*?\]", resp, re.DOTALL)
        if match:
            try:
                paths = json.loads(match.group(0))
                if isinstance(paths, list):
                    return [str(p) for p in paths[:8]]
            except json.JSONDecodeError:
                pass
        return pr_ctx.changed_files_hint[:6]

    def _audit_iteration(
        self,
        pr_ctx: PRContext,
        diff_text: str,
        build_passed: bool,
        build_output: str,
        system_prompt: str,
    ) -> Dict[str, Any]:
        req_lines = "\n".join(f"- {r.id}: {r.text}" for r in pr_ctx.requirements)
        prompt = (
            "Audit the current implementation against EVERY PRD requirement, template rule, Figma spec, "
            "active skills, and Zero-Bloat conciseness (replace bloated imperative loops with higher-order "
            "functions / high-level Apple APIs where applicable).\n\n"
            "Return ONLY JSON:\n"
            "{\n"
            '  "complete": true | false,\n'
            '  "requirements": {"REQ-1": true, "REQ-2": false},\n'
            '  "gaps": "concise list of missing features, build fixes, or code simplifications needed"\n'
            "}\n\n"
            f"Requirements:\n{req_lines}\n\n"
            f"Build/Test Passed: {build_passed}\n"
            f"Build/Test Output Tail:\n{build_output[-1500:]}\n\n"
            f"Current Git Diff / Changes:\n{diff_text[:4000]}"
        )
        resp = self.llm.generate(prompt, system_instruction=system_prompt)
        return _extract_json_object(resp)

    def _build_report(
        self,
        pr_ctx: PRContext,
        ledger: IterationLedger,
        build_cmd: str,
        build_passed: bool,
        skills_loaded: List[str],
        skills_saved: int,
        gate_result: Optional[SmokeCodeGateResult] = None,
        visual_result: Optional[VisualProofResult] = None,
        readiness: Optional[ReadinessReport] = None,
        blast_radius: Optional[BlastRadiusReport] = None,
    ) -> str:
        done_n, total_n = pr_ctx.completion_ratio()
        status_badge = "Complete & Verified" if (build_passed and pr_ctx.all_requirements_complete()) else "Needs Attention"
        req_md = "\n".join(
            f"- [{'x' if r.done else ' '}] **{r.id}**: {r.text}"
            for r in pr_ctx.requirements
        )
        files_md = ", ".join(f"`{f}`" for f in sorted(ledger.touched_files)) or "None"
        extra_sections: List[str] = []
        if gate_result and gate_result.ran:
            gate_status = "✅ PASS" if gate_result.passed else "❌ FAIL"
            extra_sections.append(
                f"### SmokeCode & Security Gate ({gate_result.tool_used}): {gate_status}\n"
                f"- {gate_result.summary}"
            )
        if visual_result and visual_result.has_ui_changes:
            extra_sections.append(visual_result.to_markdown())
        if blast_radius and blast_radius.touched_files:
            extra_sections.append(blast_radius.to_markdown())
        if readiness:
            extra_sections.append(readiness.to_markdown())

        extra_md = ("\n\n" + "\n\n".join(extra_sections)) if extra_sections else ""
        return format_pr_bot_comment(
            f"#### Status: {status_badge}\n\n"
            f"- **Iterations**: {ledger.iteration}/{self.config.max_iterations}\n"
            f"- **Requirements**: {done_n}/{total_n} complete\n"
            f"- **Verification (`{build_cmd}`)**: {'PASS' if build_passed else 'FAIL'}\n"
            f"- **Modified Files**: {files_md}\n"
            f"- **Active Skills**: {', '.join(f'`{s}`' for s in skills_loaded)}\n"
            f"- **Tokens Used**: {self.llm.usage.total_tokens} "
            f"(prompt={self.llm.usage.prompt_tokens}, completion={self.llm.usage.completion_tokens}, "
            f"~{skills_saved} skill tokens saved via progressive loading)\n\n"
            f"#### PRD Checklist\n{req_md}"
            f"{extra_md}"
        )

    def run(
        self,
        pr_context: PRContext,
        on_step: Optional[Callable[[str], None]] = None,
    ) -> ForgeResult:
        """Execute the full PR-to-code verify-and-reiterate loop."""
        def log(msg: str) -> None:
            if on_step:
                on_step(msg)

        repo_files = collect_repo_files(self.repo_dir)
        symbol_map = build_symbol_map(self.repo_dir, repo_files)
        figma_summary = resolve_figma_context(pr_context.figma_specs, self.config.figma_token)
        loaded_skills = load_progressive_skills(
            requested_skills=pr_context.skills,
            prd_text=f"{pr_context.title}\n{pr_context.prd}\n{pr_context.template}",
            repo_files=repo_files,
            repo_dir=self.repo_dir,
            enforce_concise_swift=self.config.enforce_concise_swift,
        )
        log(f"Loaded progressive skills ({', '.join(loaded_skills.selected_names)}); saved ~{loaded_skills.tokens_saved_estimate} tokens.")

        branch_name: Optional[str] = None
        if self.git.is_git_repo() and self.config.create_branch:
            if pr_context.issue_number:
                branch_name = f"forge/issue-{pr_context.issue_number}"
            else:
                slug = re.sub(r"[^a-zA-Z0-9_-]", "-", (pr_context.title or "feature").lower())[:28].strip("-") or "feature"
                branch_name = f"{self.config.branch_prefix}-{pr_context.pr_number or slug}"
            self.git.create_and_checkout_branch(branch_name)
            log(f"Checked out branch `{branch_name}`.")

        build_cmd = self.runner.detect_command()
        ledger = IterationLedger()
        build_passed = False

        review_threads: List[ReviewCommentThread] = []
        if (
            not self.config.verify_only
            and self.config.respond_to_reviews
            and pr_context.pr_number
            and pr_context.repo_slug
        ):
            review_threads = fetch_pr_review_comments(
                pr_context.repo_slug,
                pr_context.pr_number,
                self.config.github_token,
            )
            if review_threads:
                log(f"Loaded {len(review_threads)} pending inline PR review comment(s).")
        review_prompt_block = format_review_context_prompt(self.repo_dir, review_threads)

        if self.config.verify_only:
            log(f"Verify-only mode: running `{build_cmd}` and auditing PR metadata...")
            test_res = self.runner.run(build_cmd)
            build_passed = test_res.passed
            ledger.last_build_status = "PASS" if build_passed else f"FAIL (exit {test_res.exit_code})"
            ledger.touched_files.update(pr_context.changed_files_hint)
            success = build_passed
        else:
            system_prompt = (
                "You are PR Forge, an autonomous senior software & iOS/Xcode 27 architect.\n"
                "Follow all active skills strictly. Write minimal, zero-bloat Swift/code: "
                "prefer standard library higher-order functions and high-level native Apple APIs over verbose boilerplate.\n"
                "Keep outputs minimal and token-efficient.\n\n"
                f"{loaded_skills.combined_prompt}"
            )

            candidate_paths = self._select_target_files(pr_context, symbol_map, system_prompt)
            log(f"Targeted {len(candidate_paths)} files from symbol map.")

            # Pre-flight check: if the branch ALREADY passes tests cleanly (e.g. following a merge or existing PR commit),
            # check whether requirements are already satisfied before attempting destructive re-generation.
            initial_res = self.runner.run(build_cmd)
            already_clean = False
            if initial_res.passed and pr_context.pr_number:
                log(f"Pre-flight verification passed (`{build_cmd}`). Auditing existing branch implementation...")
                audit = self._audit_iteration(
                    pr_ctx=pr_context,
                    diff_text=self.git.get_diff() if self.git.is_git_repo() else "All existing tests pass.",
                    build_passed=True,
                    build_output=initial_res.output_summary,
                    system_prompt=system_prompt,
                )
                audit_complete = bool(audit.get("complete", False))
                req_status = audit.get("requirements") or {}
                all_done = (
                    isinstance(req_status, dict)
                    and bool(req_status)
                    and all(bool(v) for v in req_status.values())
                )
                is_simple_ref = bool(
                    pr_context.requirements
                    and len(pr_context.requirements) == 1
                    and pr_context.requirements[0].text.lower().startswith(("closes #", "fixes #"))
                )
                if all_done or audit_complete or is_simple_ref:
                    if not review_threads:
                        log("Branch already compiles, passes all tests, and satisfies requirements. Skipping redundant edits.")
                        for req in pr_context.requirements:
                            req.done = True
                        build_passed = True
                        ledger.last_build_status = "PASS"
                        already_clean = True

            while not already_clean and ledger.iteration < self.config.max_iterations:
                if (
                    self.config.swarm_mode
                    and ledger.iteration == 0
                    and self.git.is_git_repo()
                    and len([r for r in pr_context.requirements if not r.done]) >= 2
                ):
                    swarm_reqs = decompose_epic_requirements(pr_context)
                    log(f"Swarm mode: decomposing {len(swarm_reqs)} requirement(s) across parallel git worktrees...")

                    def _swarm_worker(task: WorktreeTask) -> WorktreeTaskResult:
                        sub_cfg = ForgeConfig(
                            provider=self.config.provider,
                            model=self.config.model,
                            api_key=self.config.api_key,
                            base_url=self.config.base_url,
                            figma_token=self.config.figma_token,
                            github_token=self.config.github_token,
                            max_iterations=max(2, self.config.max_iterations // 2),
                            test_command=self.config.test_command,
                            timeout_per_run=self.config.timeout_per_run,
                            target_repo_dir=task.worktree_dir,
                            create_branch=False,
                            auto_commit=True,
                            post_pr_comment=False,
                            enforce_concise_swift=self.config.enforce_concise_swift,
                            enable_smokecode_gate=False,
                            respond_to_reviews=False,
                            swarm_mode=False,
                        )
                        sub_ctx = PRContext(
                            title=f"{pr_context.title} [{task.requirement.id}]",
                            prd=task.requirement.text,
                            template=pr_context.template,
                            requirements=[task.requirement],
                            skills=pr_context.skills,
                            figma_specs=pr_context.figma_specs,
                        )
                        sub_res = PRForgeAgent(config=sub_cfg).run(sub_ctx)
                        return WorktreeTaskResult(
                            task_id=task.task_id,
                            branch_name=task.branch_name,
                            success=sub_res.success,
                            modified_files=sub_res.modified_files,
                        )

                    swarm_summary = run_parallel_worktrees(self.repo_dir, swarm_reqs, _swarm_worker)
                    ledger.touched_files.update(swarm_summary.modified_files)
                    log(
                        f"Swarm merged {len(swarm_summary.merged_branches)}/{swarm_summary.tasks_total} worktree(s); "
                        f"conflicts={len(swarm_summary.conflicts)}"
                    )
                    test_res = self.runner.run(build_cmd)
                    build_passed = test_res.passed
                    ledger.last_build_status = "PASS" if build_passed else f"FAIL (exit {test_res.exit_code})"
                    if build_passed and not swarm_summary.conflicts and pr_context.all_requirements_complete():
                        break

                ledger.iteration += 1
                log(f"Iteration {ledger.iteration}/{self.config.max_iterations}: implementing & verifying...")

                files_to_read = list(dict.fromkeys(candidate_paths + sorted(ledger.touched_files)))
                file_contents = read_targeted_files(self.repo_dir, files_to_read)

                impl_prompt = (
                    "Implement or refine the solution for this PR using minimal tokens.\n"
                    "PREFER `patches` (exact search/replace) for existing files so untouched helpers stay intact; "
                    "use `files` only for brand-new files or when replacing a small file completely.\n"
                    "Return ONLY valid JSON matching:\n"
                    "{\n"
                    '  "summary": "short 1-line summary",\n'
                    '  "patches": [{"path": "relative/path.ext", "search": "exact existing snippet", "replace": "replacement snippet"}],\n'
                    '  "files": {"new/file.ext": "complete file content"}\n'
                    "}\n\n"
                    f"PR Title: {pr_context.title}\n"
                    f"Template / Architecture:\n{pr_context.template or '(none)'}\n\n"
                    f"PRD:\n{pr_context.prd}\n\n"
                    f"Figma Spec:\n{figma_summary or '(none)'}\n\n"
                    f"{review_prompt_block + chr(10) + chr(10) if review_prompt_block else ''}"
                    f"Rolling State:\n{ledger.render(pr_context.requirements)}\n\n"
                    f"Repository Symbol Map:\n{symbol_map}\n\n"
                    f"Targeted File Contents:\n{json.dumps(file_contents, indent=2)}"
                )
                raw_impl = self.llm.generate(impl_prompt, system_instruction=system_prompt)
                parsed_impl = _extract_json_object(raw_impl)
                patch_list = parsed_impl.get("patches") or []
                file_updates = parsed_impl.get("files") or {}
                written: List[str] = []
                if isinstance(patch_list, list) and patch_list:
                    written.extend(self._safe_apply_patches(patch_list))
                if isinstance(file_updates, dict) and file_updates:
                    for w in self._safe_write_files(file_updates):
                        if w not in written:
                            written.append(w)
                if written:
                    ledger.touched_files.update(written)
                    log(f"Updated {len(written)} file(s): {', '.join(written)}")
                else:
                    log("No file edits parsed in this step; running verification & audit.")

                # Refresh repo files/symbol map and re-detect test command (supports building from empty repo!)
                repo_files = collect_repo_files(self.repo_dir)
                symbol_map = build_symbol_map(self.repo_dir, repo_files)
                build_cmd = self.runner.detect_command()

                test_res = self.runner.run(build_cmd)
                build_passed = test_res.passed
                ledger.last_build_status = "PASS" if build_passed else f"FAIL (exit {test_res.exit_code})"
                ledger.last_error_tail = "" if build_passed else test_res.output_summary
                log(f"Build/Test `{build_cmd}` -> {ledger.last_build_status}")

                diff_text = self.git.get_diff() if self.git.is_git_repo() else "\n".join(sorted(ledger.touched_files))
                if not diff_text and ledger.touched_files:
                    snap = read_targeted_files(self.repo_dir, sorted(ledger.touched_files), max_chars_per_file=2000)
                    diff_text = json.dumps(snap)

                audit = self._audit_iteration(
                    pr_ctx=pr_context,
                    diff_text=diff_text,
                    build_passed=build_passed,
                    build_output=test_res.output_summary,
                    system_prompt=system_prompt,
                )

                req_status = audit.get("requirements") or {}
                if isinstance(req_status, dict):
                    for req in pr_context.requirements:
                        if req.id in req_status:
                            req.done = bool(req_status[req.id])

                audit_complete = bool(audit.get("complete", False))
                ledger.last_audit_notes = str(audit.get("gaps") or "")

                done_n, total_n = pr_context.completion_ratio()
                log(f"Self-audit: {done_n}/{total_n} requirements complete; audit_complete={audit_complete}")

                if build_passed and (pr_context.all_requirements_complete() or (audit_complete and total_n == 0)):
                    for req in pr_context.requirements:
                        req.done = True
                    break

            success = build_passed and pr_context.all_requirements_complete()

        touched_list = sorted(ledger.touched_files)
        secret_hits = scan_files_for_secrets(self.repo_dir, touched_list)
        gate_result: Optional[SmokeCodeGateResult] = None
        if self.config.enable_smokecode_gate and not self.config.verify_only:
            gate_result = run_smokecode_gate(
                repo_dir=self.repo_dir,
                base_branch="main",
                provider=self.config.provider,
                api_key=self.config.api_key,
                auto_fix=True,
                touched_files=touched_list,
            )
            log(f"SmokeCode/Security gate ({gate_result.tool_used}): {'PASS' if gate_result.passed else 'FAIL'}")
            if not gate_result.passed:
                success = False

        visual_result = capture_visual_proof(
            repo_dir=self.repo_dir,
            touched_files=touched_list,
            figma_summary=figma_summary,
            visual_cmd=self.config.visual_cmd,
        )

        blast_radius = analyze_blast_radius(self.repo_dir, touched_list, repo_files)

        done_n, total_n = pr_context.completion_ratio()
        readiness = compute_readiness_score(
            build_passed=build_passed,
            requirements_done=done_n,
            requirements_total=total_n,
            smokecode_passed=gate_result.passed if gate_result else True,
            secret_scan_clean=len(secret_hits) == 0,
            auto_merge_threshold=self.config.readiness_threshold,
        )

        report = self._build_report(
            pr_ctx=pr_context,
            ledger=ledger,
            build_cmd=build_cmd,
            build_passed=build_passed,
            skills_loaded=loaded_skills.selected_names,
            skills_saved=loaded_skills.tokens_saved_estimate,
            gate_result=gate_result,
            visual_result=visual_result,
            readiness=readiness,
            blast_radius=blast_radius,
        )

        if success and self.config.auto_commit and self.git.is_git_repo():
            self.git.stage_all_and_commit(f"feat(pr-forge): implement {pr_context.title or 'PR specification'}")

        if success and review_threads and pr_context.pr_number and pr_context.repo_slug:
            for th in review_threads:
                if th.path in ledger.touched_files or not ledger.touched_files:
                    reply_to_review_comment(
                        pr_context.repo_slug,
                        pr_context.pr_number,
                        th.comment_id,
                        f"Addressed by PR Forge in `{th.path}` and verified (`{build_cmd}` passed).",
                        self.config.github_token,
                    )

        target_comment_num = pr_context.pr_number or pr_context.issue_number
        if self.config.post_pr_comment and pr_context.repo_slug and target_comment_num:
            post_pr_comment(pr_context.repo_slug, target_comment_num, report, self.config.github_token)

        auto_merged = False
        if (
            self.config.auto_merge
            and readiness.auto_merge_eligible
            and pr_context.pr_number
            and pr_context.repo_slug
        ):
            auto_merged = enable_pr_auto_merge(
                pr_context.repo_slug,
                pr_context.pr_number,
                self.config.github_token,
            )

        step_summary = os.getenv("GITHUB_STEP_SUMMARY")
        if step_summary:
            try:
                with open(step_summary, "a", encoding="utf-8") as fh:
                    fh.write(report + "\n")
            except OSError:
                pass

        done_n, total_n = pr_context.completion_ratio()
        return ForgeResult(
            success=success,
            iterations=ledger.iteration,
            modified_files=sorted(ledger.touched_files),
            requirements_done=done_n,
            requirements_total=total_n,
            build_command=build_cmd,
            build_passed=build_passed,
            token_usage={
                "prompt_tokens": self.llm.usage.prompt_tokens,
                "completion_tokens": self.llm.usage.completion_tokens,
                "total_tokens": self.llm.usage.total_tokens,
                "calls": self.llm.usage.calls,
            },
            skills_loaded=loaded_skills.selected_names,
            skill_tokens_saved=loaded_skills.tokens_saved_estimate,
            report_markdown=report,
            branch=branch_name,
            extra={
                "readiness_score": readiness.score,
                "readiness_grade": readiness.grade,
                "auto_merge_eligible": readiness.auto_merge_eligible,
                "auto_merged": auto_merged,
                "has_ui_changes": visual_result.has_ui_changes,
                "review_threads_count": len(review_threads),
                "blast_radius_risk": blast_radius.risk_level,
            },
        )

    @classmethod
    def from_markdown(
        cls,
        markdown_text: str,
        title: str = "",
        config: Optional[ForgeConfig] = None,
    ) -> ForgeResult:
        ctx = parse_pr_markdown(body=markdown_text, title=title)
        return cls(config=config).run(ctx)
