"""Filesystem scanning and cache lifecycle for :class:`SiftEngine`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .cache import Cache
from .core import SourceFile, collect_files
from .filters import SelectionModel, ViewQuery

if TYPE_CHECKING:
    from pathlib import Path

    from .engine import ScanOptions


class ScanMixin:
    if TYPE_CHECKING:
        roots: list[Path]
        use_cache: bool
        cache_path: Path | None
        files: list[SourceFile]
        view: ViewQuery | None
        selection: SelectionModel | None

    def scan(self, options: ScanOptions) -> list[SourceFile]:
        cache = None
        if self.use_cache:
            try:
                cache = Cache(self.cache_path)
                cache.begin_scan()
            except (OSError, RuntimeError):
                cache = None
        try:
            self.files = collect_files(
                self.roots,
                include_patterns=options.include_patterns,
                exclude_patterns=options.exclude_patterns,
                exclude_dir_patterns=options.exclude_dir_patterns,
                cache=cache,
                respect_gitignore=options.respect_gitignore,
            )
            if cache is not None:
                cache.prune()
                cache.commit()
        finally:
            if cache is not None:
                cache.close()
        self.view = ViewQuery.from_files(self.files)
        self.selection = SelectionModel(self.files)
        return self.files
