"""YAML to compact JSON and JSON to YAML transformations."""

from __future__ import annotations

import json
from pathlib import Path

import yaml


def yaml_to_compact_json(source: str, path: Path | None = None) -> str:
    """Convert YAML source to compact JSON."""
    if not source.strip():
        return source
    has_trailing_nl = source.endswith("\n")
    try:
        data = yaml.safe_load(source)
    except yaml.YAMLError as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(f"invalid YAML{location}: {exc}") from exc

    try:
        json_str = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(f"YAML contains non-JSON-serializable data{location}: {exc}") from exc

    if has_trailing_nl and not json_str.endswith("\n"):
        json_str += "\n"
    elif not has_trailing_nl and json_str.endswith("\n"):
        json_str = json_str.rstrip("\r\n")
    return json_str


def json_to_yaml(source: str, path: Path | None = None) -> str:
    """Convert JSON source to block-style YAML."""
    if not source.strip():
        return source
    has_trailing_nl = source.endswith("\n")
    try:
        data = json.loads(source)
    except json.JSONDecodeError as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(
            f"invalid JSON{location} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc

    try:
        yaml_str = yaml.safe_dump(
            data,
            sort_keys=False,
            default_flow_style=False,
            allow_unicode=True,
            width=1000000,
        )
    except yaml.YAMLError as exc:
        location = f" in {path}" if path is not None else ""
        raise ValueError(f"cannot serialize to YAML{location}: {exc}") from exc

    if not has_trailing_nl and yaml_str.endswith("\n"):
        yaml_str = yaml_str.rstrip("\r\n")
    elif has_trailing_nl and not yaml_str.endswith("\n"):
        yaml_str += "\n"
    return yaml_str
