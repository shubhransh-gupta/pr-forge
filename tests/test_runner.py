import json
from pathlib import Path

from pr_forge.runner import (
    BuildTestRunner,
    _append_package_resolved_context,
    _compact_error_summary,
)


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

    empty = tmp_path / "empty"
    empty.mkdir()
    runner = BuildTestRunner(empty)
    assert runner.detect_command() == ""
    res = runner.run("")
    assert res.passed is True
    assert res.command == "none"

    (empty / "Package.swift").write_text("// swift-tools-version: 6.0", encoding="utf-8")
    assert runner.detect_command() == "swift test"


def test_compact_error_summary_normalizes_swift_macro_diagnostics():
    raw_log = "\n".join(
        [
            "/@__swiftmacro_10MyAppTests11MyViewModel10ObservablefMm_.swift:42:5: error: type 'MyViewModel' does not conform to protocol 'Observable'",
            "    internal let _$observationRegistrar = Observation.ObservationRegistrar()",
            "    ^",
            "Sources/MyApp/MyViewModel.swift:12:1: note: in expansion of macro 'Observable' here",
        ]
    )
    summary = _compact_error_summary(raw_log)
    assert "Sources/MyApp/MyViewModel.swift:12:1: error: [via @Observable macro expansion]" in summary
    assert "@__swiftmacro_" not in summary.splitlines()[0]


def test_append_package_resolved_context_on_spm_conflict(tmp_path: Path):
    resolved = {
        "pins": [
            {
                "identity": "swift-argument-parser",
                "state": {"version": "1.3.0"},
            },
            {
                "identity": "kingfisher",
                "state": {"version": "8.16.0"},
            },
        ],
        "version": 2,
    }
    (tmp_path / "Package.resolved").write_text(json.dumps(resolved), encoding="utf-8")

    spm_err = "error: Dependencies could not be resolved because root depends on 'kingfisher' 9.0.0..<10.0.0."
    annotated = _append_package_resolved_context(tmp_path, spm_err)
    assert "[Package.resolved pins: swift-argument-parser@1.3.0, kingfisher@8.16.0]" in annotated

    unrelated_err = "AssertionError: expected 1 == 2"
    assert _append_package_resolved_context(tmp_path, unrelated_err) == unrelated_err


def test_macro_multiline_expansion_and_xcode_package_resolved(tmp_path: Path):
    # >10 lines of expanded macro body between error and note, plus no column on note
    raw_log = "\n".join(
        [
            "<macro-expansion>:42: error: @Model requires stored properties",
            *[f"    let _generatedLine{i} = {i}" for i in range(12)],
            "Sources/Models/Item.swift:9: note: expanded from macro 'Model'",
        ]
    )
    summary = _compact_error_summary(raw_log)
    assert "Sources/Models/Item.swift:9: error: [via @Model macro expansion]" in summary

    xc_resolved = (
        tmp_path
        / "MyApp.xcodeproj"
        / "project.xcworkspace"
        / "xcshareddata"
        / "swiftpm"
        / "Package.resolved"
    )
    xc_resolved.parent.mkdir(parents=True)
    xc_resolved.write_text(
        json.dumps({"pins": [{"identity": "alamofire", "state": {"version": "5.9.1"}}], "version": 2}),
        encoding="utf-8",
    )
    err = "error: Package.resolved is out of date and conflicts with Package.swift"
    annotated = _append_package_resolved_context(tmp_path, err)
    assert "[Package.resolved pins: alamofire@5.9.1]" in annotated
