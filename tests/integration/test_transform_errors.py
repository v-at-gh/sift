from __future__ import annotations

import io
from pathlib import Path

import pytest

from sift.core import SourceFile, write_dump_stream


@pytest.mark.parametrize(
    ("filename", "source", "options", "error_fragment"),
    [
        (
            "broken.py",
            "def broken(:\n    pass\n",
            {"remove_comments": True},
            "invalid Python syntax",
        ),
        (
            "broken.json",
            '{"ok": }\n',
            {"compact_json_files": True},
            "invalid JSON",
        ),
    ],
)
def test_transform_syntax_errors_are_reported_per_file(
    tmp_path: Path,
    filename: str,
    source: str,
    options: dict[str, bool],
    error_fragment: str,
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    path = root / filename
    path.write_text(source, encoding="utf-8")
    source_file = SourceFile(path=path, root=root, relative_path=filename)
    output = io.StringIO()

    result = write_dump_stream([source_file], output, **options)

    assert result.written == 1
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.path == path
    assert error.kind == "transform"
    assert error_fragment in error.message
    assert "line 1, column" in error.message
    assert source in output.getvalue()


def test_kotlin_syntax_errors_are_reported_per_file(tmp_path: Path) -> None:
    pytest.importorskip("tree_sitter_kotlin")
    root = tmp_path / "source"
    root.mkdir()
    path = root / "broken.kt"
    source = "fun broken() {\n  val answer =\n}\n"
    path.write_text(source, encoding="utf-8")
    source_file = SourceFile(path=path, root=root, relative_path=path.name)
    output = io.StringIO()

    result = write_dump_stream([source_file], output, remove_comments=True)

    assert result.written == 1
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.path == path
    assert error.kind == "transform"
    assert "invalid Kotlin syntax" in error.message
    assert "line 2, column" in error.message
    assert source in output.getvalue()
