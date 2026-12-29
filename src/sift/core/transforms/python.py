"""Python comment and docstring transformations."""

from __future__ import annotations

import ast
import io
import re
import tokenize
from pathlib import Path

from .common import blank_comment_byte_spans, blank_comment_spans

PYTHON_EXTENSIONS = {".py", ".pyi", ".pyw"}


def _parse_python(source: str, path: Path | None) -> ast.Module:
    filename = str(path) if path is not None else "<Python source>"
    try:
        return ast.parse(source, filename=filename)
    except SyntaxError as exc:
        label = f" in {path}" if path is not None else ""
        line = exc.lineno or 1
        column = exc.offset or 1
        raise ValueError(
            f"invalid Python syntax{label} at line {line}, column {column}: {exc.msg}"
        ) from exc


def remove_python_comments(source: str, path: Path | None = None) -> str:
    """Remove Python COMMENT tokens while preserving strings and source positions."""
    _parse_python(source, path)
    line_starts = [0]
    for line in source.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(line))

    spans: list[tuple[int, int]] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type != tokenize.COMMENT:
                continue
            start_row, start_col = token.start
            end_row, end_col = token.end
            # A Unix shebang is lexed as a Python COMMENT, but is operational
            # metadata for direct execution rather than prose to strip.
            if start_row == 1 and start_col == 0 and token.string.startswith("#!"):
                continue
            start = line_starts[start_row - 1] + start_col
            end = line_starts[end_row - 1] + end_col
            spans.append((start, end))
    except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
        label = f" in {path}" if path is not None else ""
        raise ValueError(f"cannot safely tokenize Python source{label}: {exc}") from exc
    return blank_comment_spans(source, spans)


def remove_python_docstrings(source: str, path: Path | None = None) -> str:
    """Blank module, class, and function docstrings without touching other strings."""
    tree = _parse_python(source, path)

    encoded_lines = source.encode("utf-8").splitlines(keepends=True)
    line_starts = [0]
    for line in encoded_lines:
        line_starts.append(line_starts[-1] + len(line))

    owners = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    spans: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, owners) or not node.body:
            continue
        first = node.body[0]
        if not (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
            and first.end_lineno is not None
            and first.end_col_offset is not None
        ):
            continue
        start = line_starts[first.lineno - 1] + first.col_offset
        end = line_starts[first.end_lineno - 1] + first.end_col_offset
        spans.append((start, end))
    return blank_comment_byte_spans(source, spans)


def _get_protected_multiline_lines(source: str, path: Path | None) -> set[int]:
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
        label = f" in {path}" if path is not None else ""
        raise ValueError(f"cannot safely tokenize Python source{label}: {exc}") from exc

    protected: list[int] = []
    fstring_middle_type = getattr(tokenize, "FSTRING_MIDDLE", -999)
    for token in tokens:
        if token.type in (tokenize.STRING, fstring_middle_type) and token.start[0] < token.end[0]:
            for line_no in range(token.start[0] + 1, token.end[0] + 1):
                protected.append(line_no)
    return set(protected)


def python_spaces_to_tabs(source: str, path: Path | None = None) -> str:
    """Convert groups of 4 leading spaces to tabs, preserving multiline string interiors."""
    if not source:
        return source
    has_bom = source.startswith("\ufeff")
    working = source[1:] if has_bom else source

    protected_lines = _get_protected_multiline_lines(working, path)
    lines = working.splitlines(keepends=True)
    out: list[str] = []
    for idx, line in enumerate(lines, 1):
        if idx in protected_lines:
            out.append(line)
        else:
            m = re.match(r"^( +)", line)
            if m:
                spaces = m.group(1)
                num_tabs = len(spaces) // 4
                rem_spaces = len(spaces) % 4
                new_prefix = "\t" * num_tabs + " " * rem_spaces
                out.append(new_prefix + line[len(spaces) :])
            else:
                out.append(line)
    result = "".join(out)
    return "\ufeff" + result if has_bom else result


def python_tabs_to_spaces(source: str, path: Path | None = None) -> str:
    """Convert leading tabs to 4 spaces each, preserving multiline string interiors."""
    if not source:
        return source
    has_bom = source.startswith("\ufeff")
    working = source[1:] if has_bom else source

    protected_lines = _get_protected_multiline_lines(working, path)
    lines = working.splitlines(keepends=True)
    out: list[str] = []
    for idx, line in enumerate(lines, 1):
        if idx in protected_lines:
            out.append(line)
        else:
            m = re.match(r"^(\t+)", line)
            if m:
                tabs = m.group(1)
                new_prefix = "    " * len(tabs)
                out.append(new_prefix + line[len(tabs) :])
            else:
                out.append(line)
    result = "".join(out)
    return "\ufeff" + result if has_bom else result
