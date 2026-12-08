from __future__ import annotations

from pathlib import Path

from sift.tui.app_scan import default_output_path


def test_default_output_path_siblings_current_directory(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)

    assert default_output_path([tmp_path]) == str(
        tmp_path.parent / f"{tmp_path.name}.sift.txt"
    )


def test_default_output_path_uses_current_directory_for_other_roots(
    tmp_path: Path, monkeypatch
) -> None:
    cwd = tmp_path / "work"
    cwd.mkdir()
    root = tmp_path / "source"
    root.mkdir()
    monkeypatch.chdir(cwd)

    assert default_output_path([root]) == str(cwd / "source.sift.txt")
