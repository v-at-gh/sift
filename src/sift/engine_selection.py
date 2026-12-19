"""Selection operations and selection-dependent cache invalidation."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from pathlib import Path

from .core import SourceFile
from .core.transforms import TRANSFORM_OPERATIONS, supported_transform_operations
from .filters import SelectionModel
from .logging_utils import log_phase

logger = logging.getLogger(__name__)


class SelectionStats:
    def __init__(
        self,
        visible_files: list[SourceFile],
        selection: SelectionModel,
        cache: dict[str, frozenset[str]] | None = None,
    ) -> None:
        self.total_visible_by_ext: dict[str, int] = {}
        self.selected_by_ext: dict[str, int] = {}
        self.transform_counts: dict[str, int] = {op: 0 for op in TRANSFORM_OPERATIONS}
        self.total_selected: int = 0

        cache = cache if cache is not None else {}
        for f in visible_files:
            ext = f.extension
            self.total_visible_by_ext[ext] = self.total_visible_by_ext.get(ext, 0) + 1
            if selection.is_selected(f):
                self.total_selected += 1
                self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) + 1
                ops = cache.get(f.identity)
                if ops is None:
                    ops = supported_transform_operations(f.path)
                    cache[f.identity] = ops
                for op in ops:
                    self.transform_counts[op] += 1

    def update_single(self, f: SourceFile, selected: bool, cache: dict[str, frozenset[str]]) -> None:
        ext = f.extension
        if selected:
            self.total_selected += 1
            self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) + 1
            ops = cache.get(f.identity)
            if ops is None:
                ops = supported_transform_operations(f.path)
                cache[f.identity] = ops
            for op in ops:
                self.transform_counts[op] += 1
        else:
            self.total_selected -= 1
            self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) - 1
            ops = cache.get(f.identity)
            if ops is None:
                ops = supported_transform_operations(f.path)
                cache[f.identity] = ops
            for op in ops:
                self.transform_counts[op] -= 1

    def update_bulk(self, files: list[SourceFile], selected: bool, cache: dict[str, frozenset[str]]) -> None:
        for f in files:
            self.update_single(f, selected, cache)

    def ext_counts(self) -> dict[str, tuple[int, int]]:
        res = {}
        all_exts = set(self.total_visible_by_ext.keys()) | set(self.selected_by_ext.keys())
        for ext in all_exts:
            tot = self.total_visible_by_ext.get(ext, 0)
            sel = self.selected_by_ext.get(ext, 0)
            res[ext] = (tot, sel)
        return res

    def transform_counts_dict(self) -> dict[str, tuple[int, int]]:
        return {op: (self.transform_counts.get(op, 0), self.total_selected) for op in TRANSFORM_OPERATIONS}


class SelectionMixin:
    def _invalidate_selection_counts(self) -> None:
        self._dir_counts = None

    def toggle_file(self, source_file: SourceFile) -> None:
        engine = self._require_scan("toggle_file")
        was_selected = engine.selection.is_selected(source_file)
        engine.selection.toggle_file(source_file)
        new_selected = engine.selection.is_selected(source_file)
        logger.debug("toggle_file path=%s -> selected=%s", source_file.relative_path, new_selected)
        if getattr(self, "_selection_stats", None) is not None:
            cache = getattr(self, "_transform_support_cache", None)
            if cache is None:
                cache = {}
                self._transform_support_cache = cache
            self._selection_stats.update_single(source_file, new_selected, cache)
        if self._dir_counts is not None:
            delta = 1 if not was_selected else -1
            current = source_file.path.parent
            while True:
                if current in self._dir_counts:
                    tot, sel = self._dir_counts[current]
                    self._dir_counts[current] = (tot, sel + delta)
                if current == source_file.root or current.parent == current:
                    break
                current = current.parent
        else:
            self._invalidate_selection_counts()

    def set_files_selected(
        self,
        files: Iterable[SourceFile],
        selected: bool,
    ) -> None:
        engine = self._require_scan("set_files_selected")
        files_list = list(files)
        if not files_list:
            return

        have_stats = getattr(self, "_selection_stats", None) is not None
        have_dir_counts = self._dir_counts is not None

        changed_files = []
        by_dir: dict[tuple[Path, Path], int] = {}
        delta_val = 1 if selected else -1
        cache = getattr(self, "_transform_support_cache", None)
        if have_stats and cache is None:
            cache = {}
            self._transform_support_cache = cache

        cache_hits = 0
        cache_misses = 0

        with log_phase("set_files_selected.filter_stats", logger, {"n_files": len(files_list)}):
            for f in files_list:
                if engine.selection.is_selected(f) != selected:
                    changed_files.append(f)
                    if have_stats:
                        ops = cache.get(f.identity)
                        if ops is None:
                            cache_misses += 1
                        else:
                            cache_hits += 1
                        self._selection_stats.update_single(f, selected, cache)
                    if have_dir_counts:
                        parent = f.path.parent
                        key = (parent, f.root)
                        by_dir[key] = by_dir.get(key, 0) + 1

        logger.debug("set_files_selected cache stats: hits=%d misses=%d", cache_hits, cache_misses)

        if not changed_files:
            return

        with log_phase("set_files_selected.selection_mutate", logger, {"changed": len(changed_files)}):
            engine.selection.set_files_selected(changed_files, selected)

        if have_dir_counts:
            with log_phase("set_files_selected.dir_counts_apply", logger, {"unique_parents": len(by_dir)}):
                deltas: dict[Path, int] = {}
                for (parent, root), count in by_dir.items():
                    delta = count * delta_val
                    current = parent
                    while True:
                        deltas[current] = deltas.get(current, 0) + delta
                        if current == root or current.parent == current:
                            break
                        current = current.parent

                for current, net_delta in deltas.items():
                    if current in self._dir_counts:
                        tot, sel = self._dir_counts[current]
                        self._dir_counts[current] = (tot, sel + net_delta)
        else:
            self._invalidate_selection_counts()
        logger.debug("set_files_selected n=%d -> selected=%s", len(files_list), selected)

    def apply_selection(self, mode: str, expr: str) -> int:
        n = self._require_scan("apply_selection").selection.apply_pattern(mode, expr)
        self._invalidate_selection_counts()
        if hasattr(self, "_invalidate_view"):
            self._invalidate_view()
        logger.debug("apply_selection mode=%s pattern=%s -> %d files", mode, expr, n)
        return n

    def count_selection_matches(self, expr: str) -> int:
        if self.selection is None:
            return 0
        return self.selection.count_matches(expr)

    def set_file_selected(self, source_file: SourceFile, selected: bool) -> None:
        self._require_scan("set_file_selected").selection.set_files_selected(
            [source_file],
            selected,
        )
        self._invalidate_selection_counts()

    def selected_files(self) -> list[SourceFile]:
        if self.selection is None:
            return []
        return self.selection.selected_files()
