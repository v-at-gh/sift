"""Ordered transformation pipeline for file content."""

from __future__ import annotations

from pathlib import Path

from .dispatch import remove_comments_for_file, remove_docs_for_file
from .json_transform import compact_json
from .whitespace import LEADING_WHITESPACE_RE, strip_is_unsafe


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
