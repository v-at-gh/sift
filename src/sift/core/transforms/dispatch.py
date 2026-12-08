"""Language and format dispatch for comments and documentation."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .c_style import C_STYLE_COMMENT_OPTIONS, remove_c_style_comments
from ..files import SourceFile
from .kotlin import (
    KOTLIN_EXTENSIONS,
    get_kotlin_parser,
    remove_kotlin_comments,
    remove_kotlin_doc_comments,
)
from .python import PYTHON_EXTENSIONS, remove_python_comments, remove_python_docstrings
from .rust import remove_rust_doc_comments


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
    supported = sorted(
        PYTHON_EXTENSIONS | KOTLIN_EXTENSIONS | set(C_STYLE_COMMENT_OPTIONS)
    )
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


def validate_comment_support(files: Iterable[SourceFile]) -> None:
    """Fail early if any file lacks a remover; initialise Kotlin dependencies."""
    files = list(files)
    supported = PYTHON_EXTENSIONS | KOTLIN_EXTENSIONS | set(C_STYLE_COMMENT_OPTIONS)
    unsupported = sorted(
        {item.extension for item in files if item.extension not in supported}
    )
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
        PYTHON_EXTENSIONS
        | KOTLIN_EXTENSIONS
        | (set(C_STYLE_COMMENT_OPTIONS) - {".go"})
        | {".rs"}
    )
    unsupported = sorted(
        {item.extension for item in files if item.extension not in supported}
    )
    if unsupported:
        raise ValueError(
            "documentation removal does not support extension(s): "
            + ", ".join(ext or "<none>" for ext in unsupported)
        )
    if any(item.extension in KOTLIN_EXTENSIONS for item in files):
        get_kotlin_parser()
