"""Syntax highlighting language mapping for file extensions."""

from __future__ import annotations

LANG_MAP: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".pyw": "python",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".markdown": "markdown",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".css": "css",
    ".html": "html",
    ".htm": "html",
    ".sql": "sql",
    ".rs": "rust",
}


def language_for_extension(ext: str) -> str | None:
    """Return the syntax highlighting language for a given file extension, or None."""
    if not ext:
        return None
    normalized = ext.lower()
    if not normalized.startswith("."):
        normalized = f".{normalized}"
    return LANG_MAP.get(normalized)
