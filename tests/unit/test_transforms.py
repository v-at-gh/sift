from __future__ import annotations

from pathlib import Path

import pytest

from sift.core.transforms import (
    TRANSFORM_OPERATIONS,
    compact_json,
    dispatch,
    operation_support_reason,
    prepare_content,
    remove_comments_for_file,
    remove_docs_for_file,
    strip_is_unsafe,
    supported_transform_operations,
)


@pytest.mark.parametrize(
    ("extension", "source"),
    [
        (".dart", 'void main() { print("ok"); // remove\n}\n'),
        (".java", "class A { // remove\n  int value = 1;\n}\n"),
        (".c", "int main(void) { // remove\n  return 0;\n}\n"),
        (".h", "int sample(void); // remove\n"),
        (".cc", "int main() { // remove\n  return 0;\n}\n"),
        (".hh", "class Sample {}; // remove\n"),
        (".cpp", "int main() { // remove\n  return 0;\n}\n"),
        (".hpp", "class Sample {}; // remove\n"),
        (".cxx", "int main() { // remove\n  return 0;\n}\n"),
        (".hxx", "class Sample {}; // remove\n"),
        (".go", "package sample\n// remove\nfunc main() {}\n"),
    ],
)
def test_c_style_language_comments_are_removed(tmp_path: Path, extension: str, source: str) -> None:
    path = tmp_path / f"sample{extension}"

    result = remove_comments_for_file(source, path)

    assert "remove" not in result
    assert result.count("\n") == source.count("\n")


def test_python_comments_preserve_shebang_and_string_content(tmp_path: Path) -> None:
    source = '#!/usr/bin/env python3\nvalue = "# not a comment"  # remove\n'

    result = remove_comments_for_file(source, tmp_path / "sample.py")

    assert result.startswith("#!/usr/bin/env python3\n")
    assert '"# not a comment"' in result
    assert "remove" not in result


def test_python_docstrings_are_removed_but_other_strings_remain(
    tmp_path: Path,
) -> None:
    source = '"""Module docs"""\ndef sample():\n    """Function docs"""\n    return "keep"\n'

    result = remove_docs_for_file(source, tmp_path / "sample.py")

    assert "Module docs" not in result
    assert "Function docs" not in result
    assert 'return "keep"' in result


def test_kotlin_comments_are_removed_and_strings_preserved(tmp_path: Path) -> None:
    pytest.importorskip("tree_sitter_kotlin")
    source = 'fun sample() {\n  val text = "// keep" // remove\n}\n'

    result = remove_comments_for_file(source, tmp_path / "sample.kt")

    assert '"// keep"' in result
    assert "remove" not in result


def test_kotlin_doc_comments_are_removed_but_regular_comments_remain(
    tmp_path: Path,
) -> None:
    pytest.importorskip("tree_sitter_kotlin")
    source = "/** API docs */\nfun sample() {\n  // keep\n}\n"

    result = remove_docs_for_file(source, tmp_path / "sample.kt")

    assert "API docs" not in result
    assert "// keep" in result


def test_kotlin_syntax_error_has_path_and_location(tmp_path: Path) -> None:
    pytest.importorskip("tree_sitter_kotlin")
    path = tmp_path / "broken.kt"
    source = "fun broken() {\n  val answer =\n}\n"

    with pytest.raises(ValueError) as exc_info:
        remove_comments_for_file(source, path)

    message = str(exc_info.value)
    assert str(path) in message
    assert "line 2, column" in message
    assert "unexpected token" in message


def test_rust_docs_are_removed_without_touching_regular_comments_or_strings(
    tmp_path: Path,
) -> None:
    source = '/// API docs\nfn sample() {\n  // keep\n  let text = r#"/// string"#;\n}\n'

    result = remove_docs_for_file(source, tmp_path / "sample.rs")

    assert "API docs" not in result
    assert "// keep" in result
    assert 'r#"/// string"#' in result


def test_cpp_raw_string_comments_are_preserved(tmp_path: Path) -> None:
    source = 'auto text = R"tag(// keep)tag"; // remove\n'

    result = remove_comments_for_file(source, tmp_path / "sample.cpp")

    assert "// keep" in result
    assert "remove" not in result


def test_json_compaction_preserves_string_whitespace(tmp_path: Path) -> None:
    source = '{\n  "key": "keep  spaces",\n  "count": 1\n}\n'

    result = prepare_content(source, tmp_path / "sample.json", compact_json_files=True)

    assert result == '{"key":"keep  spaces","count":1}\n'
    assert compact_json(source, tmp_path / "sample.json") == result


def test_operation_support_is_reported_per_format(tmp_path: Path) -> None:
    python_operations = supported_transform_operations(tmp_path / "sample.py")
    json_operations = supported_transform_operations(tmp_path / "sample.json")
    yaml_operations = supported_transform_operations(tmp_path / "sample.yaml")

    assert python_operations == {
        "remove_comments",
        "remove_docs",
        "python_spaces_to_tabs",
        "python_tabs_to_spaces",
    }
    assert json_operations == {"compact_json", "json_to_yaml", "strip_leading_whitespace"}
    assert yaml_operations == {"yaml_to_compact_json"}
    assert len(TRANSFORM_OPERATIONS) == 8
    assert operation_support_reason(tmp_path / "sample.go", "remove_docs")
    assert operation_support_reason(tmp_path / "sample.py", "compact_json")


def test_kotlin_operations_are_unavailable_without_optional_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dispatch, "_kotlin_available", lambda: False)

    assert supported_transform_operations(tmp_path / "sample.kt") == {"strip_leading_whitespace"}
    reason = operation_support_reason(tmp_path / "sample.kt", "remove_comments")
    assert reason is not None
    assert "uv sync --extra kotlin" in reason


def test_prepare_content_skips_unsupported_operations_and_reports_them(
    tmp_path: Path,
) -> None:
    source = '{\n  "key": "keep  spaces"\n}\n'
    unsupported: list[tuple[str, str]] = []

    result = prepare_content(
        source,
        tmp_path / "sample.json",
        remove_comments=True,
        remove_docs=True,
        compact_json_files=True,
        on_unsupported=lambda operation, reason: unsupported.append((operation, reason)),
    )

    assert result == '{"key":"keep  spaces"}\n'
    assert [operation for operation, _ in unsupported] == [
        "remove_docs",
        "remove_comments",
    ]
    assert all(reason for _, reason in unsupported)


@pytest.mark.parametrize(
    ("filename", "source"),
    [
        ("sample.py", "def sample():\n    return 1\n"),
        ("sample.yaml", "root:\n  child: 1\n"),
        ("Makefile", "target:\n\tcommand\n"),
        ("sample.md", "  # heading\n  text\n"),
    ],
)
def test_unsafe_formats_keep_leading_whitespace(tmp_path: Path, filename: str, source: str) -> None:
    path = tmp_path / filename

    assert strip_is_unsafe(path)
    assert prepare_content(source, path, strip_leading_whitespace=True) == source


@pytest.mark.parametrize(
    ("extension", "source"),
    [
        (".c", "int main() {\n    return 0;\n}\n"),
        (".kt", 'fun main() {\n    println("ok")\n}\n'),
    ],
)
def test_code_languages_allow_leading_whitespace_removal(
    tmp_path: Path, extension: str, source: str
) -> None:
    path = tmp_path / f"sample{extension}"

    assert not strip_is_unsafe(path)
    assert prepare_content(source, path, strip_leading_whitespace=True) == (
        source.replace("    ", "")
    )


def test_python_syntax_error_reports_file_and_position(tmp_path: Path) -> None:
    path = tmp_path / "broken.py"

    with pytest.raises(ValueError, match=r"invalid Python syntax") as exc_info:
        prepare_content("def broken(:\n    pass\n", path, remove_comments=True)

    assert str(path) in str(exc_info.value)
    assert "line 1, column" in str(exc_info.value)
