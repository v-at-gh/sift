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
        _files_by_dir: dict[Path, list[SourceFile]] | None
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
                    "_files_by_dir",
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
            self._files_by_dir = None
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

            with log_phase("view_filter.rebuild_caches.hierarchy", logger):
                with log_phase("view_filter.rebuild_caches.hierarchy.files_by_dir", logger):
                    files_by_dir: dict[Path, list[SourceFile]] = {}
                    dirs_set: set[Path] = set()

                    for source_file in visible:
                        p = source_file.path.parent
                        files_by_dir.setdefault(p, []).append(source_file)
                        current = p
                        root = source_file.root
                        while True:
                            dirs_set.add(current)
                            if current == root or current.parent == current:
                                break
                            current = current.parent

                with log_phase("view_filter.rebuild_caches.hierarchy.dir_children", logger):
                    dir_children: dict[Path, set[Path]] = {}
                    for d in dirs_set:
                        parent = d.parent
                        if parent != d:
                            dir_children.setdefault(parent, set()).add(d)

                with log_phase(
                    "view_filter.rebuild_caches.hierarchy.sort", logger, {"dirs": len(dirs_set)}
                ):
                    sorted_dirs = sorted(dirs_set, key=lambda pt: len(pt.parts), reverse=True)

                with log_phase(
                    "view_filter.rebuild_caches.hierarchy.aggregate",
                    logger,
                    {"dirs": len(sorted_dirs)},
                ):
                    sizes: dict[Path, int] = {}
                    mtimes: dict[Path, int] = {}
                    ctimes: dict[Path, int] = {}
                    counts: dict[Path, tuple[int, int]] = {}

                    selection = cast("SelectionModel", self.selection)

                    for d in sorted_dirs:
                        own_files = files_by_dir.get(d, [])
                        total_size = sum(f.size for f in own_files)
                        max_mtime = max((f.mtime_ns for f in own_files), default=0)
                        max_ctime = max((f.ctime_ns for f in own_files), default=0)
                        tot_count = len(own_files)
                        sel_count = sum(1 for f in own_files if selection.is_selected(f))

                        for child in dir_children.get(d, ()):
                            total_size += sizes.get(child, 0)
                            max_mtime = max(max_mtime, mtimes.get(child, 0))
                            max_ctime = max(max_ctime, ctimes.get(child, 0))
                            c_tot, c_sel = counts.get(child, (0, 0))
                            tot_count += c_tot
                            sel_count += c_sel

                        sizes[d] = total_size
                        mtimes[d] = max_mtime
                        ctimes[d] = max_ctime
                        counts[d] = (tot_count, sel_count)

                self._files_by_dir = files_by_dir
                self._files_under_cache = None
                self._dirs_with_visible = dirs_set
                self._dir_sizes = sizes
                self._dir_mtimes = mtimes
                self._dir_ctimes = ctimes
                self._dir_counts = counts
                self._dir_children = dir_children

            with log_phase("view_filter.rebuild_caches.counts", logger):
                pass

            with log_phase("view_filter.rebuild_caches.stats", logger):
                selection = cast("SelectionModel", self.selection)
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
        self.visible_files()
        files_by_dir = cast(dict[Path, list[SourceFile]], self._files_by_dir)
        dir_children = cast(dict[Path, set[Path]], self._dir_children)
        dirs_set = cast(set[Path], self._dirs_with_visible)
        sorted_dirs = sorted(dirs_set, key=lambda pt: len(pt.parts), reverse=True)
        selection = cast("SelectionModel", self.selection)

        counts_map: dict[Path, tuple[int, int]] = {}
        for d in sorted_dirs:
            own_files = files_by_dir.get(d, [])
            tot_count = len(own_files)
            sel_count = sum(1 for f in own_files if selection.is_selected(f))

            for child in dir_children.get(d, ()):
                c_tot, c_sel = counts_map.get(child, (0, 0))
                tot_count += c_tot
                sel_count += c_sel

            counts_map[d] = (tot_count, sel_count)

        self._dir_counts = counts_map
        duration = (time.perf_counter() - start) * 1000.0
        logger.debug(
            "_rebuild_dir_counts rebuilt for %d files in %.3f ms", len(self.files), duration
        )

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
        if self._files_under_cache is None:
            self._files_under_cache = {}
        if directory not in self._files_under_cache:
            res: list[SourceFile] = []
            stack = [directory]
            files_by_dir = cast(dict[Path, list[SourceFile]], self._files_by_dir)
            dir_children = cast(dict[Path, set[Path]], self._dir_children)
            while stack:
                curr = stack.pop()
                res.extend(files_by_dir.get(curr, []))
                stack.extend(dir_children.get(curr, ()))
            self._files_under_cache[directory] = res
        return self._files_under_cache[directory]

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
        files_by_dir = cast(dict[Path, list[SourceFile]], self._files_by_dir)
        subdirs = sorted(dir_children.get(directory, set()))
        files = files_by_dir.get(directory, [])
        return subdirs, files
