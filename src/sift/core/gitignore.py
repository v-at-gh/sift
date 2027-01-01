"""Hierarchical .gitignore support for file scanning using pathspec."""

from __future__ import annotations

import logging
from pathlib import Path

import pathspec

from ..logging_utils import trace

logger = logging.getLogger("sift.core")


class GitIgnoreFilter:
    """Hierarchical .gitignore matcher for a scan walk.

    Loads .gitignore files lazily and caches pathspec specs per directory.
    Follows gitignore semantics (root + nested, with negation and overrides).
    """

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self._specs: dict[Path, pathspec.PathSpec] = {}
        self._missing: set[Path] = set()
        self._loaded_count = 0
        self._load_gitignore(self.root)
        if self._loaded_count > 0:
            logger.debug("Loaded %d .gitignore files for root %s", self._loaded_count, self.root)

    def _load_gitignore(self, dir_path: Path) -> None:
        if dir_path in self._missing or dir_path in self._specs:
            return
        gi_path = dir_path / ".gitignore"
        if gi_path.is_file():
            try:
                lines = gi_path.read_text(encoding="utf-8").splitlines()
                self._specs[dir_path] = pathspec.PathSpec.from_lines("gitignore", lines)
                self._loaded_count += 1
                trace(logger, "Loaded .gitignore at %s", gi_path)
            except Exception as exc:  # noqa: BLE001
                trace(logger, "Failed to load .gitignore at %s: %s", gi_path, exc)
                self._missing.add(dir_path)
        else:
            self._missing.add(dir_path)

    def match(self, path: Path, *, is_dir: bool = False) -> bool:
        """Return True if path is ignored by any active .gitignore.

        Evaluates specs from root down to the path's directory, allowing
        nested .gitignore files and negation rules (!) to take effect.
        """
        abs_path = path.resolve() if path.is_absolute() else (self.root / path).resolve()

        # Collect ancestor directories from root down to parent (or path if is_dir)
        current = abs_path if is_dir else abs_path.parent
        ancestors = []
        while True:
            if current >= self.root:
                ancestors.append(current)
            if current == self.root:
                break
            parent = current.parent
            if parent == current:
                break
            current = parent
        ancestors.reverse()

        ignored = False
        for dir_path in ancestors:
            if dir_path not in self._specs and dir_path not in self._missing:
                self._load_gitignore(dir_path)
            if dir_path in self._specs:
                spec = self._specs[dir_path]
                try:
                    rel_path = abs_path.relative_to(dir_path)
                except ValueError:
                    continue
                rel_str = str(rel_path)
                for pattern in spec.patterns:
                    matched = pattern.match_file(rel_str) or (
                        is_dir and pattern.match_file(rel_str + "/")
                    )
                    if matched:
                        ignored = pattern.include

        return ignored
