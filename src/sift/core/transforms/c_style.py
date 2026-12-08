"""Comment scanning for C-style languages and their literal syntaxes."""

from __future__ import annotations

from .lexical import _skip_quoted_literal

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
