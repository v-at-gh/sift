"""Strict JSON compaction."""

from __future__ import annotations

import json
from pathlib import Path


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
