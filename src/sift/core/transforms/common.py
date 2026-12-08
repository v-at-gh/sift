"""Shared source-span utilities for transformation modules."""

from __future__ import annotations


def blank_comment_spans(source: str, spans: list[tuple[int, int]]) -> str:
    """Blank comment spans while preserving all line endings and source offsets."""
    chars = list(source)
    for start, end in spans:
        for index in range(start, end):
            if chars[index] not in "\r\n":
                chars[index] = "\t" if chars[index] == "\t" else " "
    return "".join(chars)


def blank_comment_byte_spans(source: str, spans: list[tuple[int, int]]) -> str:
    """Blank UTF-8 byte spans, preserving byte offsets and line endings."""
    encoded = bytearray(source.encode("utf-8"))
    for start, end in spans:
        for index in range(start, end):
            if encoded[index] not in (0x0A, 0x0D, 0x09):
                encoded[index] = 0x20
    return encoded.decode("utf-8")
