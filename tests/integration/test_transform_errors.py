from __future__ import annotations

import io
from pathlib import Path

import pytest

import sift.cli as cli
from sift.core import SourceFile, write_dump_stream
from sift.markers import iter_dump_files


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

    remove_comments = options.get("remove_comments", False)
    remove_docs = options.get("remove_docs", False)
    compact_json = options.get("compact_json_files", options.get("compact_json", False))
    strip_leading_whitespace = options.get("strip_leading_whitespace", False)

    result = write_dump_stream(
        [source_file],
        output,
        remove_comments=remove_comments,
        remove_docs=remove_docs,
        compact_json_files=compact_json,
        strip_leading_whitespace=strip_leading_whitespace,
    )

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


def test_mixed_file_types_receive_only_supported_operations(tmp_path: Path) -> None:
    root = tmp_path / "source"
    root.mkdir()
    samples = {
        "sample.py": '"""module docs"""\n# remove me\nvalue = 1\n',
        "sample.json": '{\n  "key": "keep  spaces"\n}\n',
        "sample.txt": "  plain text\n",
        "sample.c": "int main() {\n  return 0; // remove me\n}\n",
    }
    files = []
    for name, source in samples.items():
        path = root / name
        path.write_text(source, encoding="utf-8")
        files.append(SourceFile(path=path, root=root, relative_path=name))
    output = io.StringIO()

    result = write_dump_stream(
        files,
        output,
        remove_comments=True,
        remove_docs=True,
        compact_json_files=True,
        strip_leading_whitespace=True,
    )

    dumped = dict(iter_dump_files(output.getvalue()))
    assert result.written == len(samples)
    assert all(error.kind == "unsupported_transform" for error in result.errors)
    assert len(result.errors) == 8
    assert "module docs" not in dumped["sample.py"]
    assert "remove me" not in dumped["sample.py"]
    assert '{"key":"keep  spaces"}' in dumped["sample.json"]
    assert dumped["sample.txt"] == "plain text\n"
    assert "remove me" not in dumped["sample.c"]
    assert any("compact_json skipped" in error.message for error in result.errors)


def test_cli_mixed_file_types_warns_and_writes_supported_operations(
    tmp_path: Path,
    isolated_home: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    (root / "sample.py").write_text('"""module docs"""\n# remove me\nvalue = 1\n', encoding="utf-8")
    (root / "sample.json").write_text('{\n  "key": "keep  spaces"\n}\n', encoding="utf-8")
    output = tmp_path / "mixed.sift.txt"

    result = cli.main(
        [
            str(root),
            "--output",
            str(output),
            "--remove-comments",
            "--remove-docs",
            "--compact-json",
        ]
    )

    assert result == 0
    dumped = dict(iter_dump_files(output.read_text(encoding="utf-8")))
    assert "module docs" not in dumped["sample.py"]
    assert "remove me" not in dumped["sample.py"]
    assert '{"key":"keep  spaces"}' in dumped["sample.json"]
    assert "warning:" in capsys.readouterr().err
