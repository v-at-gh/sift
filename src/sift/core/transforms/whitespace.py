"""Whitespace transformation policy and safety rules."""

from __future__ import annotations

import re
from pathlib import Path

LEADING_WHITESPACE_RE = re.compile(r"^[^\S\r\n]+", re.MULTILINE)

STRIP_UNSAFE_EXTENSIONS = frozenset(
    {".py", ".pyi", ".pyw", ".yaml", ".yml", ".mk", ".md", ".markdown", ".rst"}
)

STRIP_UNSAFE_FILENAMES = frozenset({"makefile", "gnumakefile", "bsdmakefile"})


def strip_is_unsafe(path: Path) -> bool:
    if path.suffix.lower() in STRIP_UNSAFE_EXTENSIONS:
        return True
    return path.name.lower() in STRIP_UNSAFE_FILENAMES
