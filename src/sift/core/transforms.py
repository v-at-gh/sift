"""Language-aware source transformations and text manipulation."""

from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path
from typing import Iterable

from .files import SourceFile

LEADING_WHITESPACE_RE = re.compile(r"^[^\S\r\n]+", re.MULTILINE)

PYTHON_EXTENSIONS = {".py", ".pyi", ".pyw"}
KOTLIN_EXTENSIONS = {".kt", ".kts"}
C_STYLE_COMMENT_OPTIONS: dict[str, dict[str, object]] = {}
for _extension in (".dart",):
    C_STYLE_COMMENT_OPTIONS[_extension] = {
        "nested_block_comments": False,
        "triple_quotes": {'"', "'"},
        "raw_triple_quotes": False,
        "raw_prefixes": True,
        "cpp_raw_strings": False,
        "backtick_mode": None,
    }
for _extension in (".java", ".c", ".h", ".cc", ".hh", ".cpp", ".hpp", ".cxx", ".hxx"):
    C_STYLE_COMMENT_OPTIONS[_extension] = {
        "nested_block_comments": False,
        "triple_quotes": {'"'} if _extension == ".java" else set(),
        "raw_triple_quotes": False,
        "raw_prefixes": False,
        "cpp_raw_strings": _extension in {".cc", ".hh", ".cpp", ".hpp", ".cxx", ".hxx"},
        "backtick_mode": None,
    }
C_STYLE_COMMENT_OPTIONS[".go"] = {
    "nested_block_comments": False,
    "triple_quotes": set(),
    "raw_triple_quotes": False,
    "raw_prefixes": False,
    "cpp_raw_strings": False,
    "backtick_mode": "raw",
}

STRIP_UNSAFE_EXTENSIONS = frozenset(
    {".py", ".pyi", ".pyw", ".yaml", ".yml", ".mk", ".md", ".markdown", ".rst"}
)
STRIP_UNSAFE_FILENAMES = frozenset({"makefile", "gnumakefile", "bsdmakefile"})


def strip_is_unsafe(path: Path) -> bool:
    if path.suffix.lower() in STRIP_UNSAFE_EXTENSIONS:
        return True
    return path.name.lower() in STRIP_UNSAFE_FILENAMES


def blank_comment_spans(source: str, spans: list[tuple[int, int]]) -> str:
    """Blank comment spans while preserving all line endings and source offsets."""
    chars = list(source)
    for start, end in spans:
        for index in range(start, end):
            if chars[index] not in "\r\n":
                chars[index] = "\t" if chars[index] == "\t" else " "
    return "".join(chars)


def remove_python_comments(source: str) -> str:
    """Remove Python COMMENT tokens while preserving strings and source positions."""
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
        raise ValueError(f"cannot safely tokenize Python source: {exc}") from exc
    return blank_comment_spans(source, spans)


def remove_python_docstrings(source: str) -> str:
    """Blank module, class, and function docstrings without touching other strings."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(f"cannot safely locate Python docstrings: {exc}") from exc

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


def blank_comment_byte_spans(source: str, spans: list[tuple[int, int]]) -> str:
    """Blank UTF-8 byte spans, preserving byte offsets and line endings."""
    encoded = bytearray(source.encode("utf-8"))
    for start, end in spans:
        for index in range(start, end):
            if encoded[index] not in (0x0A, 0x0D, 0x09):
                encoded[index] = 0x20
    return encoded.decode("utf-8")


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
        label = str(path) if path is not None else "Kotlin source"
        print(
            f"warning: Tree-sitter reported syntax errors in {label}; "
            "comment extraction may be incomplete",
            file=sys.stderr,
        )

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


def _skip_rust_raw_string(source: str, start: int) -> int | None:
    """Skip a Rust raw/raw-byte string beginning at *start*, if present."""
    if start > 0 and (source[start - 1].isalnum() or source[start - 1] == "_"):
        return None
    prefix = next(
        (candidate for candidate in ("br", "r") if source.startswith(candidate, start)),
        None,
    )
    if prefix is None:
        return None
    quote = start + len(prefix)
    while quote < len(source) and source[quote] == "#":
        quote += 1
    if quote >= len(source) or source[quote] != '"':
        return None
    terminator = '"' + "#" * (quote - start - len(prefix))
    closing = source.find(terminator, quote + 1)
    return len(source) if closing == -1 else closing + len(terminator)


def _skip_rust_char_literal(source: str, start: int) -> int | None:
    """Skip a Rust char literal, while not mistaking lifetimes like `'a` for one."""
    if start + 2 >= len(source) or source[start] != "'":
        return None
    i = start + 1
    if source[i] in "\r\n":
        return None
    if source[i] == "\\":
        i += 1
        if i >= len(source) or source[i] in "\r\n":
            return None
        if source[i] == "x":
            i += 3  # x plus two hexadecimal digits
        elif source[i] == "u" and i + 1 < len(source) and source[i + 1] == "{":
            close_brace = source.find("}", i + 2)
            if close_brace == -1:
                return None
            i = close_brace + 1
        else:
            i += 1
    else:
        i += 1
    if i < len(source) and source[i] == "'":
        return i + 1
    return None


def remove_rust_doc_comments(source: str) -> str:
    """Remove Rustdoc comments without changing ordinary comments or string literals."""
    chars = list(source)
    i = 0
    length = len(source)

    while i < length:
        raw_end = _skip_rust_raw_string(source, i)
        if raw_end is not None:
            i = raw_end
            continue

        ch = source[i]
        if ch == '"':
            i = _skip_quoted_literal(source, i, triple_quotes=set())
            continue
        if ch == "'":
            char_end = _skip_rust_char_literal(source, i)
            if char_end is not None:
                i = char_end
                continue

        if source.startswith("//", i):
            start = i
            is_doc_comment = (
                source.startswith("///", start) and not source.startswith("////", start)
            ) or source.startswith("//!", start)
            while i < length and source[i] not in "\r\n":
                i += 1
            if is_doc_comment:
                for index in range(start, i):
                    chars[index] = "\t" if source[index] == "\t" else " "
            continue

        if source.startswith("/*", i):
            start = i
            is_doc_comment = (
                source.startswith("/**", start) and not source.startswith("/***", start)
            ) or source.startswith("/*!", start)
            i += 2
            depth = 1
            while i < length and depth:
                if source.startswith("/*", i):
                    depth += 1
                    i += 2
                elif source.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
            if is_doc_comment:
                for index in range(start, i):
                    if chars[index] not in "\r\n":
                        chars[index] = "\t" if chars[index] == "\t" else " "
            continue
        i += 1

    return "".join(chars)


def _skip_quoted_literal(
    source: str,
    quote_index: int,
    *,
    triple_quotes: set[str],
    raw: bool = False,
    raw_triple_quotes: bool = False,
    backtick_mode: str | None = None,
) -> int:
    """Return index after a quoted literal, or len(source) if unterminated."""
    quote = source[quote_index]
    if quote == "`":
        i = quote_index + 1
        while i < len(source):
            if backtick_mode == "escaped" and source[i] == "\\":
                i += 2
                continue
            if source[i] == "`":
                return i + 1
            i += 1
        return len(source)

    is_triple = quote in triple_quotes and source.startswith(quote * 3, quote_index)
    delimiter = quote * (3 if is_triple else 1)
    i = quote_index + len(delimiter)
    while i < len(source):
        if source.startswith(delimiter, i):
            return i + len(delimiter)
        if not raw and not (is_triple and raw_triple_quotes) and source[i] == "\\":
            i += 2
            continue
        i += 1
    return len(source)


def _skip_cpp_raw_string(source: str, start: int) -> int | None:
    """Skip a C++ raw string literal beginning at a valid R-prefixed token."""
    prefixes = ('u8R"', 'uR"', 'UR"', 'LR"', 'R"')
    prefix = next((item for item in prefixes if source.startswith(item, start)), None)
    if prefix is None or (
        start > 0 and (source[start - 1].isalnum() or source[start - 1] == "_")
    ):
        return None
    quote_index = start + len(prefix) - 1
    open_paren = source.find("(", quote_index + 1, min(len(source), quote_index + 19))
    if open_paren == -1:
        return None
    delimiter = source[quote_index + 1 : open_paren]
    if len(delimiter) > 16 or any(ch.isspace() or ch in "()\\" for ch in delimiter):
        return None
    terminator = ")" + delimiter + '"'
    close = source.find(terminator, open_paren + 1)
    return len(source) if close == -1 else close + len(terminator)


def remove_c_style_comments(
    source: str,
    options: dict[str, object],
    *,
    doc_comments_only: bool = False,
) -> str:
    """Remove comments outside quoted literals, optionally doc-style comments only."""
    chars = list(source)
    i = 0
    length = len(source)
    nested_block_comments = bool(options["nested_block_comments"])
    triple_quotes = options["triple_quotes"]
    raw_prefixes = bool(options["raw_prefixes"])
    backtick_mode = options["backtick_mode"]
    raw_triple_quotes = bool(options.get("raw_triple_quotes", False))

    while i < length:
        ch = source[i]
        if bool(options.get("cpp_raw_strings", False)):
            raw_end = _skip_cpp_raw_string(source, i)
            if raw_end is not None:
                i = raw_end
                continue
        if (
            raw_prefixes
            and ch in "rR"
            and i + 1 < length
            and source[i + 1] in "'\""
            and (i == 0 or not (source[i - 1].isalnum() or source[i - 1] == "_"))
        ):
            i = _skip_quoted_literal(
                source,
                i + 1,
                triple_quotes=triple_quotes,
                raw=True,  # type: ignore[arg-type]
                raw_triple_quotes=raw_triple_quotes,
            )
            continue
        if ch in "'\"`":
            i = _skip_quoted_literal(
                source,
                i,
                triple_quotes=triple_quotes,  # type: ignore[arg-type]
                raw=False,
                raw_triple_quotes=raw_triple_quotes,
                backtick_mode=backtick_mode if ch == "`" else None,  # type: ignore[arg-type]
            )
            continue
        if source.startswith("//", i):
            start = i
            is_doc_comment = source.startswith(("///", "//!"), start)
            while i < length and source[i] not in "\r\n":
                i += 1
            if not doc_comments_only or is_doc_comment:
                for index in range(start, i):
                    chars[index] = "\t" if source[index] == "\t" else " "
            continue
        if source.startswith("/*", i):
            start = i
            is_doc_comment = source.startswith(("/**", "/*!"), start)
            i += 2
            depth = 1
            while i < length and depth:
                if nested_block_comments and source.startswith("/*", i):
                    depth += 1
                    i += 2
                elif source.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
            if not doc_comments_only or is_doc_comment:
                for index in range(start, i):
                    if chars[index] not in "\r\n":
                        chars[index] = "\t" if chars[index] == "\t" else " "
            continue
        i += 1
    return "".join(chars)


def remove_comments_for_file(source: str, path: Path) -> str:
    """Select a comment-removal implementation from the file extension."""
    extension = path.suffix.lower()
    if extension in PYTHON_EXTENSIONS:
        return remove_python_comments(source)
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
        return remove_python_docstrings(source)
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


def _reject_json_constant(value: str) -> None:
    """Reject JavaScript-style NaN/Infinity values accepted by Python's decoder."""
    raise ValueError(f"non-standard JSON constant: {value}")


def compact_json(source: str, path: Path | None = None) -> str:
    """Remove JSON insignificant whitespace without reserializing values.

    Parsing first validates strict JSON. The character pass then removes only
    whitespace outside strings, preserving number lexemes, key order, duplicate
    keys, escape spelling, and all string contents.
    """
    try:
        json.loads(
            source,
            parse_int=str,
            parse_float=str,
            parse_constant=_reject_json_constant,
        )
    except json.JSONDecodeError as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(
            f"invalid JSON{location} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    except ValueError as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(f"invalid JSON{location}: {exc}") from exc

    output: list[str] = []
    in_string = False
    escaped = False
    for char in source:
        if in_string:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            output.append(char)
        elif char not in " \t\r\n":
            output.append(char)

    # Keep one original terminal newline (if present) for friendly text-file
    # behavior and clean separation from the following dump marker.
    if source.endswith("\r\n"):
        output.append("\r\n")
    elif source.endswith("\n"):
        output.append("\n")
    elif source.endswith("\r"):
        output.append("\r")
    return "".join(output)


def prepare_content(
    source: str,
    path: Path,
    *,
    remove_comments: bool = False,
    remove_docs: bool = False,
    compact_json_files: bool = False,
    strip_leading_whitespace: bool = False,
) -> str:
    """Apply content transformations without coupling them to an argument parser."""
    if remove_docs:
        source = remove_docs_for_file(source, path)
    if remove_comments:
        source = remove_comments_for_file(source, path)
    if compact_json_files and path.suffix.lower() == ".json":
        source = compact_json(source, path)
    if strip_leading_whitespace and not strip_is_unsafe(path):
        source = LEADING_WHITESPACE_RE.sub("", source)
    return source
