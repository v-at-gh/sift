"""Visibility queries and derived directory caches for :class:`SiftEngine`."""

from __future__ import annotations

from pathlib import Path
import logging
import time

from .core import SourceFile
from .engine_selection import SelectionStats
from .logging_utils import log_phase

logger = logging.getLogger("sift.engine")


class ViewMixin:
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
                visible = [f for f in self.files if self.view.is_visible(f)]
            self._visible_cache = visible
            fields["n_visible"] = len(visible)

            with log_phase("view_filter.rebuild_caches.hierarchy", logger):
                files_under: dict[Path, list[SourceFile]] = {}
                dirs_with_visible: set[Path] = set()
                sizes: dict[Path, int] = {}
                mtimes: dict[Path, int] = {}
                ctimes: dict[Path, int] = {}

                for source_file in visible:
                    current = source_file.path.parent
                    while True:
                        files_under.setdefault(current, []).append(source_file)
                        dirs_with_visible.add(current)
                        sizes[current] = sizes.get(current, 0) + source_file.size
                        mtimes[current] = max(mtimes.get(current, 0), source_file.mtime_ns)
                        ctimes[current] = max(ctimes.get(current, 0), source_file.ctime_ns)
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

            with log_phase("view_filter.rebuild_caches.stats", logger):
                self._selection_stats = SelectionStats(visible, self.selection, getattr(self, "_transform_support_cache", None))

            with log_phase("view_filter.rebuild_caches.counts", logger):
                self._rebuild_dir_counts()

    def selection_stats(self) -> SelectionStats:
        if getattr(self, "_selection_stats", None) is None:
            self.visible_files()
        return self._selection_stats

    def _rebuild_dir_counts(self) -> None:
        """Recompute visible per-directory (total, selected) counts."""
        start = time.perf_counter()
        counts: dict[Path, list[int]] = {}
        visible_files = self._visible_cache or ()
        file_count = len(visible_files)
        for source_file in visible_files:
            selected = 1 if source_file.identity in self.selection.selected else 0
            current = source_file.path.parent
            while True:
                entry = counts.setdefault(current, [0, 0])
                entry[0] += 1
                entry[1] += selected
                if current == source_file.root or current.parent == current:
                    break
                current = current.parent
        self._dir_counts = {
            directory: tuple(values) for directory, values in counts.items()
        }
        duration = (time.perf_counter() - start) * 1000.0
        logger.debug("_rebuild_dir_counts rebuilt for %d files in %.3f ms", file_count, duration)

    def set_view_patterns(self, expr: str) -> None:
        self._require_scan("set_view_patterns").view.set_patterns(expr)
        self._invalidate_view()

    def set_extension_visible(self, ext: str, visible: bool) -> None:
        self._require_scan("set_extension_visible").view.set_extension_enabled(
            ext, visible
        )
        self._invalidate_view()

    def visible_files(self) -> list[SourceFile]:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return self._visible_cache

    def visible_files_under(self, directory: Path) -> list[SourceFile]:
        self.visible_files()
        return self._files_under_cache.get(directory, [])

    def dir_counts(self, directory: Path) -> tuple[int, int]:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        elif self._dir_counts is None:
            self._rebuild_dir_counts()
        return self._dir_counts.get(directory, (0, 0))

    def dir_size(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return self._dir_sizes.get(directory, 0)

    def dir_mtime(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return self._dir_mtimes.get(directory, 0)

    def dir_ctime(self, directory: Path) -> int:
        if self._visible_cache is None:
            self._rebuild_view_caches()
        return self._dir_ctimes.get(directory, 0)

    def has_visible_under(self, directory: Path) -> bool:
        self.visible_files()
        return directory in self._dirs_with_visible

    def children_of(self, directory: Path) -> tuple[list[Path], list[SourceFile]]:
        """Return visible subdirectories and files directly under *directory*."""
        self.visible_files()
        subdirs = sorted(self._dir_children.get(directory, set()))
        files = [
            source_file
            for source_file in self._files_under_cache.get(directory, [])
            if source_file.path.parent == directory
        ]
        return subdirs, files
