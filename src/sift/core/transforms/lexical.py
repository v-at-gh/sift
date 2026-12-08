"""Quoted-literal scanning shared by language-specific lexers."""

from __future__ import annotations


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
