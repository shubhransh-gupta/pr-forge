from pathlib import Path

from pr_forge.skill_loader import load_progressive_skills


def test_progressive_skills_loads_only_relevant_and_custom(tmp_path: Path):
    custom_dir = tmp_path / ".github" / "skills"
    custom_dir.mkdir(parents=True)
    (custom_dir / "custom-auth.md").write_text("Always use Keychain for tokens.", encoding="utf-8")

    # Python repo without iOS keywords should not dump SwiftUI/UIKit skills
    py_loaded = load_progressive_skills(
        requested_skills=["custom-auth"],
        prd_text="Add CLI flags for CSV export",
        repo_files=["cli.py", "tests/test_cli.py"],
        repo_dir=tmp_path,
        enforce_concise_swift=True,
    )
    assert "pr-token-efficiency" in py_loaded.selected_names
    assert "custom:custom-auth" in py_loaded.selected_names
    assert "swiftui-27" not in py_loaded.selected_names
    assert py_loaded.tokens_saved_estimate > 0

    # Swift/iOS repo with ios-xcode27 loads Xcode 27 + Zero-Bloat Swift skills
    ios_loaded = load_progressive_skills(
        requested_skills=["ios-xcode27"],
        prd_text="Build SwiftUI reorderable list with Liquid Glass",
        repo_files=["Sources/App.swift", "Package.swift"],
        repo_dir=tmp_path,
        enforce_concise_swift=True,
    )
    assert "swift-concise" in ios_loaded.selected_names
    assert "swiftui-27" in ios_loaded.selected_names
    assert "apple-frameworks" in ios_loaded.selected_names
    assert "uikit-modern" in ios_loaded.selected_names
