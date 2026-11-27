from pathlib import Path

from pr_forge.runner import BuildTestRunner


def test_runner_detects_swift_and_xcode_projects(tmp_path: Path):
    spm = tmp_path / "spm"
    spm.mkdir()
    (spm / "Package.swift").write_text("// swift-tools-version: 6.0", encoding="utf-8")
    assert BuildTestRunner(spm).detect_command() == "swift test"

    xc = tmp_path / "xc"
    xc.mkdir()
    (xc / "MyApp.xcodeproj").mkdir()
    cmd = BuildTestRunner(xc).detect_command()
    assert "xcodebuild -project MyApp.xcodeproj -scheme MyApp" in cmd
