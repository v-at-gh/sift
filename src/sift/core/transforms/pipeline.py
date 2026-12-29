"""Ordered transformation pipeline for file content."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .dispatch import apply_supported_operation, operation_support_reason


def prepare_content(
    source: str,
    path: Path,
    *,
    remove_comments: bool = False,
    remove_docs: bool = False,
    compact_json_files: bool = False,
    python_spaces_to_tabs: bool = False,
    python_tabs_to_spaces: bool = False,
    yaml_to_compact_json: bool = False,
    json_to_yaml: bool = False,
    strip_leading_whitespace: bool = False,
    on_unsupported: Callable[[str, str], None] | None = None,
) -> str:
    """Apply requested operations that are supported for this file."""
    requested = (
        ("remove_docs", remove_docs),
        ("remove_comments", remove_comments),
        ("python_spaces_to_tabs", python_spaces_to_tabs),
        ("python_tabs_to_spaces", python_tabs_to_spaces),
        ("yaml_to_compact_json", yaml_to_compact_json),
        ("json_to_yaml", json_to_yaml),
        ("compact_json", compact_json_files),
        ("strip_leading_whitespace", strip_leading_whitespace),
    )
    for operation, enabled in requested:
        if not enabled:
            continue
        if operation == "compact_json" and json_to_yaml and path.suffix.lower() == ".json":
            continue
        reason = operation_support_reason(path, operation)
        if reason is not None:
            if on_unsupported is not None:
                on_unsupported(operation, reason)
            continue
        source = apply_supported_operation(source, path, operation)
    return source
