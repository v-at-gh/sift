"""Visibility queries and derived directory caches for :class:`SiftEngine`."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, cast

from .core import SourceFile
from .engine_selection import SelectionStats
from .logging_utils import log_phase

if TYPE_CHECKING:
    from .engine import SiftEngine
    from .filters import SelectionModel, ViewQuery

logger = logging.getLogger("sift.engine")


class ViewMixin:
    if TYPE_CHECKING:
        files: list[SourceFile]
        view: ViewQuery | None
        selection: SelectionModel | None
        _visible_cache: list[SourceFile] | None
        _files_under_cache: dict[Path, list[SourceFile]] | None
        _dir_counts: dict[Path, tuple[int, int]] | None
        _dir_sizes: dict[Path, int] | None
        _dirs_with_visible: set[Path] | None
        _dir_children: dict[Path, set[Path]] | None
        _dir_mtimes: dict[Path, int] | None
        _dir_ctimes: dict[Path, int] | None
        _selection_stats: SelectionStats | None
        _transform_support_cache: dict[str, frozenset[str]]

        def _require_scan(self, operation: str) -> SiftEngine: ...

    def _invalidate_view(self) -> None:
        with log_phase(
            "view_filter.invalidate_view",
            logger,
            {
                "caches": [
                    "_visible_cache",
                    "_files_under_cache",
                    "_dir_counts",
                    "_dir_sizes",
                    "_dirs_with_visible",
                    "_dir_children",
                    "_dir_mtimes",
                    "_dir_ctimes",
                    "_selection_stats",
                ]
            },
        ):
            self._visible_cache = None
            self._files_under_cache = None
            self._dir_counts = None
            self._dir_sizes = None
            self._dirs_with_visible = None
            self._dir_children = None
            self._dir_mtimes = None
            self._dir_ctimes = None
            self._selection_stats = None

    def _rebuild_view_caches(self) -> None:
        fields = {"total": len(self.files)}
        with log_phase("view_filter.rebuild_caches", logger, fields):
            with log_phase("view_filter.rebuild_caches.loop", logger, {"total": len(self.files)}):
                view = cast("ViewQuery", self.view)
                visible = [f for f in self.files if view.is_visible(f)]
            self._visible_cache = visible
            fields["n_visible"] = len(visible)

            files_under: dict[Path, list[SourceFile]] = {}
            dirs_with_visible: set[Path] = set()
            sizes: dict[Path, int] = {}
            mtimes: dict[Path, int] = {}
            ctimes: dict[Path, int] = {}
            counts: dict[Path, list[int]] = {}

            selection = cast("SelectionModel", self.selection)

            with log_phase("view_filter.rebuild_caches.hierarchy", logger):
                for source_file in visible:
                    selected = 1 if selection.is_selected(source_file) else 0
                    current = source_file.path.parent
                    while True:
                        files_under.setdefault(current, []).append(source_file)
                        dirs_with_visible.add(current)
                        sizes[current] = sizes.get(current, 0) + source_file.size
                        mtimes[current] = max(mtimes.get(current, 0), source_file.mtime_ns)
                        ctimes[current] = max(ctimes.get(current, 0), source_file.ctime_ns)

                        entry = counts.setdefault(current, [0, 0])
                        entry[0] += 1
                        entry[1] += selected

                        if current == source_file.root or current.parent == current:
                            break
                        current = current.parent

                self._files_under_cache = files_under
                self._dirs_with_visible = dirs_with_visible
                self._dir_sizes = sizes
                self._dir_mtimes = mtimes
                self._dir_ctimes = ctimes

                dir_children: dict[Path, set[Path]] = {}
                for directory in dirs_with_visible:
                    if directory.parent != directory:
                        dir_children.setdefault(directory.parent, set()).add(directory)
                self._dir_children = dir_children

            with log_phase("view_filter.rebuild_caches.counts", logger):
                self._dir_counts = cast(
                    dict[Path, tuple[int, int]],
                    {directory: tuple(values) for directory, values in counts.items()},
                )

            with log_phase("view_filter.rebuild_caches.stats", logger):
                self._selection_stats = SelectionStats(
                    visible, selection, getattr(self, "_transform_support_cache", None)
                )

    def selection_stats(self) -> SelectionStats:
        if getattr(self, "_selection_stats", None) is None:
            self.visible_files()
        return cast(SelectionStats, self._selection_stats)

    def _rebuild_dir_counts(self) -> None:
        """Recompute visible per-directory (total, selected) counts."""
        start = time.perf_counter()
        counts: dict[Path, list[int]] = {}
        visible_files = self._visible_cache or ()
        file_count = len(visible_files)
        selection = cast("SelectionModel", self.selection)
        for source_file in visible_files:
            selected = 1 if source_file.identity in selection.selected else 0
            current = source_file.path.parent
            while True:
                entry = counts.setdefault(current, [0, 0])
                entry[0] += 1
                entry[1] += selected
                if current == source_file.root or current.parent == current:
                    break
                current = current.parent
        self._dir_counts = cast(
            dict[Path, tuple[int, int]],
            {directory: tuple(values) for directory, values in counts.items()},
        )
        duration = (time.perf_counter() - start) * 1000.0
        logger.debug("_rebuild_dir_counts rebuilt for %d files in %.3f ms", file_count, duration)

    def set_view_patterns(self, expr: str) -> None:
        view = cast("ViewQuery", self._require_scan("set_view_patterns").view)
        view.set_patterns(expr)
        self._invalidate_view()

    def set_extension_visible(self, ext: str, visible: bool) -> None:
        view = cast("ViewQuery", self._require_scan("set_extension_visible").view)
        view.set_extension_enabled(ext, visible)
        self._invalidate_view()

    def visible_files(self) -> list[SourceFile]:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return cast(list[SourceFile], self._visible_cache)

    def visible_files_under(self, directory: Path) -> list[SourceFile]:
        self.visible_files()
        return cast(dict[Path, list[SourceFile]], self._files_under_cache).get(directory, [])

    def dir_counts(self, directory: Path) -> tuple[int, int]:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        elif self._dir_counts is None:
            self._rebuild_dir_counts()
        return cast(dict[Path, tuple[int, int]], self._dir_counts).get(directory, (0, 0))

    def dir_size(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return cast(dict[Path, int], self._dir_sizes).get(directory, 0)

    def dir_mtime(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return cast(dict[Path, int], self._dir_mtimes).get(directory, 0)

    def dir_ctime(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return cast(dict[Path, int], self._dir_ctimes).get(directory, 0)

    def has_visible_under(self, directory: Path) -> bool:
        self.visible_files()
        return directory in cast(set[Path], self._dirs_with_visible)

    def children_of(self, directory: Path) -> tuple[list[Path], list[SourceFile]]:
        """Return visible subdirectories and files directly under *directory*."""
        self.visible_files()
        dir_children = cast(dict[Path, set[Path]], self._dir_children)
        files_under = cast(dict[Path, list[SourceFile]], self._files_under_cache)
        subdirs = sorted(dir_children.get(directory, set()))
        files = [
            source_file
            for source_file in files_under.get(directory, [])
            if source_file.path.parent == directory
        ]
        return subdirs, files
