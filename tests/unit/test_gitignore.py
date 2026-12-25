from __future__ import annotations

from pathlib import Path

from sift.core.gitignore import GitIgnoreFilter


def test_gitignore_root_parsing(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("*.pyc\nbuild/\n", encoding="utf-8")
    filt = GitIgnoreFilter(tmp_path)

    assert filt.match(tmp_path / "a.py") is False
    assert filt.match(tmp_path / "a.pyc") is True
    assert filt.match(tmp_path / "build", is_dir=True) is True
    assert filt.match(tmp_path / "build" / "out.txt") is True


def test_gitignore_nested_hierarchy(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("*.log\n", encoding="utf-8")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / ".gitignore").write_text("!important.log\n", encoding="utf-8")
    filt = GitIgnoreFilter(tmp_path)

    assert filt.match(tmp_path / "foo.log") is True
    assert filt.match(tmp_path / "sub" / "important.log") is False
    assert filt.match(tmp_path / "sub" / "other.log") is True


def test_gitignore_negation_rules(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("*.log\n!keep.log\n", encoding="utf-8")
    filt = GitIgnoreFilter(tmp_path)

    assert filt.match(tmp_path / "foo.log") is True
    assert filt.match(tmp_path / "keep.log") is False


def test_gitignore_directory_trailing_slash(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("build/\n", encoding="utf-8")
    (tmp_path / "build").write_text("file named build", encoding="utf-8")
    filt = GitIgnoreFilter(tmp_path)

    assert filt.match(tmp_path / "build", is_dir=True) is True
    assert filt.match(tmp_path / "build", is_dir=False) is False


def test_gitignore_no_gitignore_file(tmp_path: Path) -> None:
    filt = GitIgnoreFilter(tmp_path)
    assert filt.match(tmp_path / "foo.py") is False


def test_gitignore_anchored_pattern(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("/build\n", encoding="utf-8")
    filt = GitIgnoreFilter(tmp_path)

    assert filt.match(tmp_path / "build", is_dir=True) is True
    assert filt.match(tmp_path / "sub" / "build", is_dir=True) is False
