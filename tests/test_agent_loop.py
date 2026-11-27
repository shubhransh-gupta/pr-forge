import json
from pathlib import Path

from pr_forge.agent import PRForgeAgent
from pr_forge.config import ForgeConfig
from pr_forge.llm import TokenUsage, UnifiedLLM
from pr_forge.pr_parser import parse_pr_markdown


class ScriptedLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.usage = TokenUsage()
        self.prompts = []

    def generate(self, prompt: str, system_instruction=None) -> str:
        self.prompts.append((prompt, system_instruction or ""))
        self.usage.add(max(1, len(prompt) // 4), 50)
        return self.responses.pop(0)


def test_agent_reiterates_until_tests_and_all_prd_requirements_pass(tmp_path: Path, monkeypatch):
    summary_file = tmp_path / "step_summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))
    # Create a real python repo with a failing requirement initially
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "math_ops.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
    (tmp_path / "test_math.py").write_text(
        "from math_ops import add, mul\n"
        "def test_all():\n"
        "    assert add(2, 3) == 5\n"
        "    assert mul(3, 4) == 12\n",
        encoding="utf-8",
    )

    pr_md = """
## Template
- Keep functions single-line where possible

## PRD
- [ ] Implement add(a, b)
- [ ] Implement mul(a, b)

## Additional Skills
- swift-concise
"""
    pr_ctx = parse_pr_markdown(pr_md, title="Implement math ops")

    scripted_responses = [
        # 1. File selection
        '["math_ops.py", "test_math.py"]',
        # 2. Iteration 1 implementation (fixes add, forgets mul -> pytest fails)
        json.dumps({
            "summary": "Implement add",
            "files": {"math_ops.py": "def add(a, b):\n    return a + b\n"},
        }),
        # 3. Iteration 1 audit
        json.dumps({
            "complete": False,
            "requirements": {"REQ-1": True, "REQ-2": False},
            "gaps": "mul(a, b) is missing so test_math.py ImportError fails",
        }),
        # 4. Iteration 2 implementation (adds mul -> pytest passes)
        json.dumps({
            "summary": "Implement mul",
            "files": {"math_ops.py": "def add(a, b):\n    return a + b\n\ndef mul(a, b):\n    return a * b\n"},
        }),
        # 5. Iteration 2 audit
        json.dumps({
            "complete": True,
            "requirements": {"REQ-1": True, "REQ-2": True},
            "gaps": "",
        }),
    ]

    cfg = ForgeConfig(
        target_repo_dir=tmp_path,
        max_iterations=4,
        test_command="pytest -q",
        create_branch=False,
        api_key="dummy-key",
    )
    llm = ScriptedLLM(scripted_responses)
    agent = PRForgeAgent(config=cfg, llm=llm)
    result = agent.run(pr_ctx)

    assert result.success is True
    assert result.iterations == 2
    assert result.build_passed is True
    assert result.requirements_done == 2
    assert result.requirements_total == 2
    assert "math_ops.py" in result.modified_files
    assert result.token_usage["calls"] == 5
    assert result.skill_tokens_saved > 0
    assert "Complete & Verified" in result.report_markdown
    assert "<!-- pr-forge-bot -->" in result.report_markdown
    assert "PR Forge Bot" in result.report_markdown
    assert summary_file.is_file()
    assert "Complete & Verified" in summary_file.read_text(encoding="utf-8")


def test_verify_only_mode_runs_tests_without_llm_key(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    pr_ctx = parse_pr_markdown("## PRD\n- [x] Verify math\n\n## Additional Skills\n- ios-xcode27", title="Verify PR")
    cfg = ForgeConfig(target_repo_dir=tmp_path, test_command="pytest -q", verify_only=True)
    result = PRForgeAgent(config=cfg).run(pr_ctx)
    assert result.success is True
    assert result.build_passed is True
    assert result.token_usage["calls"] == 0
    assert "PR Forge Bot" in result.report_markdown


def test_llm_auto_detects_provider_from_api_key_prefix():
    assert UnifiedLLM(api_key="AIzaDummy123").provider == "gemini"
    assert UnifiedLLM(api_key="AQ.Dummy123").provider == "gemini"
    assert UnifiedLLM(api_key="sk-ant-dummy123").provider == "anthropic"
    assert UnifiedLLM(api_key="sk-or-dummy123").provider == "openrouter"
    assert UnifiedLLM(api_key="sk-dummy123").provider == "openai"
