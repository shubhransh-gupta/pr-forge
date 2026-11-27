from pr_forge.pr_parser import parse_figma_url, parse_pr_markdown


def test_parse_figma_url_normalizes_node_id():
    ref = parse_figma_url("https://www.figma.com/design/XyZ987/MobileApp?node-id=12-345&t=abc")
    assert ref.file_key == "XyZ987"
    assert ref.node_id == "12:345"


def test_parse_pr_markdown_extracts_all_sections():
    body = """
## Template
- SwiftUI + @Observable

## PRD
- [ ] Build Liquid Glass workout grid
- [x] Add SwiftData model

## Figma
https://www.figma.com/design/File123/App?node-id=4-8
Corner radius 16, gap 12

## Additional Skills
- ios-xcode27
- .github/skills/team-rules.md
<!-- pr-forge-skills: ponytail-swift -->
"""
    ctx = parse_pr_markdown(body=body, title="Add Workout Grid", pr_number=42, repo_slug="owner/app")
    assert ctx.title == "Add Workout Grid"
    assert ctx.pr_number == 42
    assert "SwiftUI" in ctx.template
    assert len(ctx.requirements) == 2
    assert ctx.requirements[0].id == "REQ-1"
    assert ctx.requirements[0].done is False
    assert ctx.requirements[1].done is True
    assert len(ctx.figma_specs) == 1
    assert ctx.figma_specs[0].file_key == "File123"
    assert ctx.figma_specs[0].node_id == "4:8"
    assert "Corner radius 16" in ctx.figma_specs[0].inline_spec
    assert "ios-xcode27" in ctx.skills
    assert ".github/skills/team-rules.md" in ctx.skills
    assert "ponytail-swift" in ctx.skills
