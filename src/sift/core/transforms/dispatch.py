"""Language and format dispatch for comments and documentation."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from ..files import SourceFile
from .c_style import C_STYLE_COMMENT_OPTIONS, remove_c_style_comments
from .json_transform import compact_json
from .yaml_transform import json_to_yaml, yaml_to_compact_json
from .kotlin import (
    KOTLIN_EXTENSIONS,
    _kotlin_available,
    get_kotlin_parser,
    remove_kotlin_comments,
    remove_kotlin_doc_comments,
)
from .python import (
    PYTHON_EXTENSIONS,
    python_spaces_to_tabs,
    python_tabs_to_spaces,
    remove_python_comments,
    remove_python_docstrings,
)
from .rust import remove_rust_doc_comments
from .whitespace import LEADING_WHITESPACE_RE, strip_is_unsafe

TRANSFORM_OPERATIONS = (
    "remove_comments",
    "remove_docs",
    "compact_json",
    "python_spaces_to_tabs",
    "python_tabs_to_spaces",
    "yaml_to_compact_json",
    "json_to_yaml",
    "strip_leading_whitespace",
)


def remove_comments_for_file(source: str, path: Path) -> str:
    """Select a comment-removal implementation from the file extension."""
    extension = path.suffix.lower()
    if extension in PYTHON_EXTENSIONS:
        return remove_python_comments(source, path)
    if extension in KOTLIN_EXTENSIONS:
        return remove_kotlin_comments(source, path)
    options = C_STYLE_COMMENT_OPTIONS.get(extension)
    if options is not None:
        return remove_c_style_comments(source, options)
    supported = sorted(PYTHON_EXTENSIONS | KOTLIN_EXTENSIONS | set(C_STYLE_COMMENT_OPTIONS))
    raise ValueError(
        f"no comment-removal rules for {path} (extension {extension or '<none>'}); "
        f"supported extensions: {', '.join(supported)}"
    )


def remove_docs_for_file(source: str, path: Path) -> str:
    """Remove Python docstrings and explicit documentation-comment forms."""
    extension = path.suffix.lower()
    if extension in PYTHON_EXTENSIONS:
        return remove_python_docstrings(source, path)
    if extension in KOTLIN_EXTENSIONS:
        return remove_kotlin_doc_comments(source, path)
    if extension == ".rs":
        return remove_rust_doc_comments(source)
    options = C_STYLE_COMMENT_OPTIONS.get(extension)
    if options is not None and extension != ".go":
        return remove_c_style_comments(source, options, doc_comments_only=True)
    if extension == ".go":
        raise ValueError(
            f"documentation-only removal is not implemented for {path}: "
            "Go uses ordinary // comments for documentation, so identifying them "
            "requires syntax-aware declaration analysis"
        )
    raise ValueError(
        f"documentation removal does not support extension {extension or '<none>'}: {path}"
    )


def operation_support_reason(path: Path, operation: str) -> str | None:
    """Return why an operation cannot run on *path*, or ``None`` if supported."""
    extension = path.suffix.lower()
    if operation == "remove_comments":
        if extension in PYTHON_EXTENSIONS or extension in C_STYLE_COMMENT_OPTIONS:
            return None
        if extension in KOTLIN_EXTENSIONS:
            if _kotlin_available():
                return None
            return (
                "Kotlin comment removal requires optional dependencies; run "
                "`uv sync --extra kotlin` in the project environment"
            )
        return f"comment removal does not support extension {extension or '<none>'}"
    if operation == "remove_docs":
        if extension in PYTHON_EXTENSIONS or extension == ".rs":
            return None
        if extension in KOTLIN_EXTENSIONS:
            if _kotlin_available():
                return None
            return (
                "Kotlin documentation removal requires optional dependencies; run "
                "`uv sync --extra kotlin` in the project environment"
            )
        if extension in C_STYLE_COMMENT_OPTIONS and extension != ".go":
            return None
        if extension == ".go":
            return (
                "Go uses ordinary // comments for documentation, so identifying "
                "them requires syntax-aware declaration analysis"
            )
        return f"documentation removal does not support extension {extension or '<none>'}"
    if operation == "compact_json":
        if extension == ".json":
            return None
        return f"JSON compaction requires a .json file, not {extension or '<none>'}"
    if operation == "yaml_to_compact_json":
        if extension in (".yaml", ".yml"):
            return None
        return f"YAML-to-JSON conversion requires a .yaml/.yml file, not {extension or '<none>'}"
    if operation == "json_to_yaml":
        if extension == ".json":
            return None
        return f"JSON-to-YAML conversion requires a .json file, not {extension or '<none>'}"
    if operation in ("python_spaces_to_tabs", "python_tabs_to_spaces"):
        if extension in PYTHON_EXTENSIONS:
            return None
        return f"Python indentation conversion requires a Python file, not {extension or '<none>'}"
    if operation == "strip_leading_whitespace":
        if not strip_is_unsafe(path):
            return None
        return f"leading-whitespace stripping is unsafe for this format ({path.name})"
    raise ValueError(f"unknown transform operation: {operation}")


def supported_transform_operations(path: Path) -> frozenset[str]:
    """Operations applicable to a file, excluding unavailable optional tooling."""
    return frozenset(
        operation
        for operation in TRANSFORM_OPERATIONS
        if operation_support_reason(path, operation) is None
    )


def apply_supported_operation(source: str, path: Path, operation: str) -> str:
    if operation == "remove_docs":
        return remove_docs_for_file(source, path)
    if operation == "remove_comments":
        return remove_comments_for_file(source, path)
    if operation == "compact_json":
        return compact_json(source, path)
    if operation == "yaml_to_compact_json":
        return yaml_to_compact_json(source, path)
    if operation == "json_to_yaml":
        return json_to_yaml(source, path)
    if operation == "python_spaces_to_tabs":
        return python_spaces_to_tabs(source, path)
    if operation == "python_tabs_to_spaces":
        return python_tabs_to_spaces(source, path)
    if operation == "strip_leading_whitespace":
        return LEADING_WHITESPACE_RE.sub("", source)
    raise ValueError(f"unknown transform operation: {operation}")


def validate_comment_support(files: Iterable[SourceFile]) -> None:
    """Fail early if any file lacks a remover; initialise Kotlin dependencies."""
    files = list(files)
    supported = PYTHON_EXTENSIONS | KOTLIN_EXTENSIONS | set(C_STYLE_COMMENT_OPTIONS)
    unsupported = sorted({item.extension for item in files if item.extension not in supported})
    if unsupported:
        raise ValueError(
            "comment removal does not support extension(s): "
            + ", ".join(ext or "<none>" for ext in unsupported)
        )
    if any(item.extension in KOTLIN_EXTENSIONS for item in files):
        get_kotlin_parser()


def validate_doc_support(files: Iterable[SourceFile]) -> None:
    """Fail early if documentation stripping is unsupported for a selected file."""
    files = list(files)
    supported = (
        PYTHON_EXTENSIONS | KOTLIN_EXTENSIONS | (set(C_STYLE_COMMENT_OPTIONS) - {".go"}) | {".rs"}
    )
    unsupported = sorted({item.extension for item in files if item.extension not in supported})
    if unsupported:
        raise ValueError(
            "documentation removal does not support extension(s): "
            + ", ".join(ext or "<none>" for ext in unsupported)
        )
    if any(item.extension in KOTLIN_EXTENSIONS for item in files):
        get_kotlin_parser()
