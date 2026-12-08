"""Kotlin transformations backed by the optional Tree-sitter grammar."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .common import blank_comment_byte_spans

_KOTLIN_PARSER: Any | None = None


KOTLIN_EXTENSIONS = {".kt", ".kts"}


def _kotlin_available() -> bool:
    """True if the optional kotlin tree-sitter dependency is importable."""
    try:
        import tree_sitter_kotlin  # noqa: F401
        import tree_sitter  # noqa: F401
    except ImportError:
        return False
    return True


def get_kotlin_parser():
    """Return a cached Tree-sitter Kotlin parser or an actionable install error."""
    global _KOTLIN_PARSER
    if _KOTLIN_PARSER is not None:
        return _KOTLIN_PARSER
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_kotlin
    except ImportError as exc:
        raise ValueError(
            "Kotlin comment removal requires optional dependencies; run "
            "`uv sync --extra kotlin` in the project environment"
        ) from exc

    language = Language(tree_sitter_kotlin.language())
    try:
        _KOTLIN_PARSER = Parser(language)
    except TypeError:
        _KOTLIN_PARSER = Parser()
        _KOTLIN_PARSER.set_language(language)
    return _KOTLIN_PARSER


def _kotlin_syntax_error(encoded: bytes, root, path: Path | None) -> ValueError:
    nodes = [root]
    errors = []
    while nodes:
        node = nodes.pop()
        if node.is_error or node.is_missing:
            errors.append(node)
        nodes.extend(reversed(node.children))

    error = min(
        errors or [root],
        key=lambda node: (node.start_byte, node.end_byte - node.start_byte),
    )
    line = error.start_point.row + 1
    column = error.start_point.column + 1
    token = encoded[error.start_byte : error.end_byte].decode("utf-8").strip()
    if error.is_missing:
        detail = f"expected {error.type}"
    elif token:
        detail = f"unexpected token {token[:32]!r}"
    else:
        detail = "unexpected syntax"
    label = f" in {path}" if path is not None else ""
    return ValueError(
        f"invalid Kotlin syntax{label} at line {line}, column {column}: {detail}"
    )


def _kotlin_comment_spans(
    source: str,
    path: Path | None = None,
    *,
    doc_comments_only: bool = False,
) -> list[tuple[int, int]]:
    """Use Tree-sitter to locate Kotlin comments in an isolated file."""
    parser = get_kotlin_parser()
    encoded = source.encode("utf-8")
    tree = parser.parse(encoded)
    if tree.root_node.has_error:
        raise _kotlin_syntax_error(encoded, tree.root_node, path)

    spans: list[tuple[int, int]] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if "comment" in node.type.lower():
            comment = encoded[node.start_byte : node.end_byte]
            is_doc_comment = comment.startswith((b"/**", b"///", b"//!"))
            if not doc_comments_only or is_doc_comment:
                spans.append((node.start_byte, node.end_byte))
        else:
            stack.extend(reversed(node.children))
    return spans


def remove_kotlin_comments(source: str, path: Path | None = None) -> str:
    """Remove Kotlin comments using Tree-sitter's grammar."""
    return blank_comment_byte_spans(source, _kotlin_comment_spans(source, path))


def remove_kotlin_doc_comments(source: str, path: Path | None = None) -> str:
    """Remove KDoc comments while leaving ordinary Kotlin comments untouched."""
    return blank_comment_byte_spans(
        source, _kotlin_comment_spans(source, path, doc_comments_only=True)
    )
