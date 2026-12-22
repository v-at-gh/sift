"""Selection operations and selection-dependent cache invalidation."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, cast

from .core import SourceFile
from .core.transforms import TRANSFORM_OPERATIONS, supported_transform_operations
from .filters import SelectionModel
from .logging_utils import log_phase

if TYPE_CHECKING:
    from .engine import SiftEngine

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
        self.total_selected: int = 0
        self.extension_transform_support: dict[str, frozenset[str]] = {}
        self._sample_file_for_ext: dict[str, SourceFile] = {}

        for f in visible_files:
            ext = f.extension
            if ext not in self._sample_file_for_ext:
                self._sample_file_for_ext[ext] = f
            self.total_visible_by_ext[ext] = self.total_visible_by_ext.get(ext, 0) + 1
            if selection.is_selected(f):
                self.total_selected += 1
                self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) + 1

    def update_single(
        self, f: SourceFile, selected: bool, cache: dict[str, frozenset[str]] | None = None
    ) -> None:
        ext = f.extension
        if selected:
            self.total_selected += 1
            self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) + 1
        else:
            self.total_selected -= 1
            self.selected_by_ext[ext] = self.selected_by_ext.get(ext, 0) - 1

    def update_bulk(
        self,
        files: list[SourceFile],
        selected: bool,
        cache: dict[str, frozenset[str]] | None = None,
    ) -> None:
        for f in files:
            self.update_single(f, selected)

    def set_all_selected(self, selected: bool) -> None:
        if selected:
            self.selected_by_ext = dict(self.total_visible_by_ext)
            self.total_selected = sum(self.total_visible_by_ext.values())
        else:
            self.selected_by_ext = {ext: 0 for ext in self.total_visible_by_ext}
            self.total_selected = 0

    def ext_counts(self) -> dict[str, tuple[int, int]]:
        res = {}
        all_exts = set(self.total_visible_by_ext.keys()) | set(self.selected_by_ext.keys())
        for ext in all_exts:
            tot = self.total_visible_by_ext.get(ext, 0)
            sel = self.selected_by_ext.get(ext, 0)
            res[ext] = (tot, sel)
        return res

    def transform_counts_dict(self) -> dict[str, tuple[int, int]]:
        counts = {op: 0 for op in TRANSFORM_OPERATIONS}
        for ext, sel_count in self.selected_by_ext.items():
            if sel_count <= 0:
                continue
            ops = self.extension_transform_support.get(ext)
            if ops is None:
                sample = self._sample_file_for_ext.get(ext)
                if sample is not None:
                    ops = supported_transform_operations(sample.path)
                else:
                    ops = frozenset()
                self.extension_transform_support[ext] = ops
            for op in ops:
                counts[op] += sel_count
        return {op: (counts.get(op, 0), self.total_selected) for op in TRANSFORM_OPERATIONS}


class SelectionMixin:
    if TYPE_CHECKING:
        selection: SelectionModel | None
        _dir_counts: dict[Path, tuple[int, int]] | None
        _selection_stats: SelectionStats | None

        def _require_scan(self, operation: str) -> SiftEngine: ...

        def _invalidate_view(self) -> None: ...

        def visible_files(self) -> list[SourceFile]: ...

    def _invalidate_selection_counts(self) -> None:
        self._dir_counts = None

    def toggle_file(self, source_file: SourceFile) -> None:
        engine = self._require_scan("toggle_file")
        selection = cast(SelectionModel, engine.selection)
        was_selected = selection.is_selected(source_file)
        selection.toggle_file(source_file)
        new_selected = selection.is_selected(source_file)
        logger.debug("toggle_file path=%s -> selected=%s", source_file.relative_path, new_selected)
        if getattr(self, "_selection_stats", None) is not None:
            cast(SelectionStats, self._selection_stats).update_single(source_file, new_selected)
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
        selection = cast(SelectionModel, engine.selection)
        files_list = list(files)
        if not files_list:
            return

        have_stats = getattr(self, "_selection_stats", None) is not None
        have_dir_counts = self._dir_counts is not None

        changed_files = []
        delta_val = 1 if selected else -1

        visible_count = len(self.visible_files()) if have_stats else 0
        current_selected_count = len(selection.selected)
        is_full_select = (
            selected and current_selected_count == 0 and len(files_list) == visible_count
        )
        is_full_deselect = (
            not selected
            and current_selected_count == len(files_list)
            and len(files_list) == visible_count
        )
        is_full_bulk = is_full_select or is_full_deselect

        with log_phase(
            "set_files_selected.filter_stats",
            logger,
            {"n_files": len(files_list), "bulk": is_full_bulk},
        ):
            if is_full_bulk and have_stats:
                changed_files = files_list
                if selected:
                    cast(SelectionStats, self._selection_stats).set_all_selected(True)
                else:
                    cast(SelectionStats, self._selection_stats).set_all_selected(False)
            else:
                for f in files_list:
                    if selection.is_selected(f) != selected:
                        changed_files.append(f)
                        if have_stats:
                            cast(SelectionStats, self._selection_stats).update_single(f, selected)

        if not changed_files:
            return

        with log_phase(
            "set_files_selected.selection_mutate", logger, {"changed": len(changed_files)}
        ):
            selection.set_files_selected(changed_files, selected)

        if have_dir_counts:
            dir_counts = cast(dict[Path, tuple[int, int]], self._dir_counts)
            with log_phase(
                "set_files_selected.dir_counts_apply", logger, {"changed_files": len(changed_files)}
            ):
                deltas: dict[Path, int] = {}
                for f in changed_files:
                    for anc in f.ancestors:
                        deltas[anc] = deltas.get(anc, 0) + delta_val

                for current, net_delta in deltas.items():
                    if current in dir_counts:
                        tot, sel = dir_counts[current]
                        dir_counts[current] = (tot, sel + net_delta)
        else:
            self._invalidate_selection_counts()
        logger.debug("set_files_selected n=%d -> selected=%s", len(files_list), selected)

    def apply_selection(self, mode: str, expr: str) -> int:
        selection = cast(
            SelectionModel,
            self._require_scan("apply_selection").selection,
        )
        n = selection.apply_pattern(mode, expr)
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
        selection = cast(
            SelectionModel,
            self._require_scan("set_file_selected").selection,
        )
        selection.set_files_selected(
            [source_file],
            selected,
        )
        self._invalidate_selection_counts()

    def selected_files(self) -> list[SourceFile]:
        if self.selection is None:
            return []
        return self.selection.selected_files()
