"""Rustdoc comment transformation."""

from __future__ import annotations

from .lexical import _skip_quoted_literal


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
