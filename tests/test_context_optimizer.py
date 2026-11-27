from pathlib import Path

from pr_forge.context_optimizer import (
    IterationLedger,
    build_symbol_map,
    collect_repo_files,
    read_targeted_files,
)
from pr_forge.pr_parser import RequirementItem


def test_symbol_map_and_targeted_reads(tmp_path: Path):
    (tmp_path / "Sources").mkdir()
    (tmp_path / "Sources" / "WorkoutView.swift").write_text(
        "import SwiftUI\n@MainActor struct WorkoutView: View {\n  func reload() {}\n}\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("def run_job():\n    pass\n", encoding="utf-8")

    files = collect_repo_files(tmp_path)
    smap = build_symbol_map(tmp_path, files)
    assert "WorkoutView.swift :: struct WorkoutView, func reload" in smap
    assert "app.py :: def run_job" in smap

    # Path traversal outside repo_dir must be ignored
    reads = read_targeted_files(tmp_path, ["app.py", "../etc/passwd"])
    assert list(reads.keys()) == ["app.py"]

    ledger = IterationLedger(iteration=2, touched_files={"app.py"}, last_build_status="FAIL")
    rendered = ledger.render([RequirementItem(id="REQ-1", text="Do X", done=True)])
    assert "Iteration: 2" in rendered
    assert "[x] REQ-1: Do X" in rendered
