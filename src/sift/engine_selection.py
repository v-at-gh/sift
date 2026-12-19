"""Selection operations and selection-dependent cache invalidation."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from pathlib import Path

from .core import SourceFile

logger = logging.getLogger(__name__)


class SelectionMixin:
    def _invalidate_selection_counts(self) -> None:
        self._dir_counts = None

    def toggle_file(self, source_file: SourceFile) -> None:
        engine = self._require_scan("toggle_file")
        was_selected = engine.selection.is_selected(source_file)
        engine.selection.toggle_file(source_file)
        new_selected = engine.selection.is_selected(source_file)
        logger.debug("toggle_file path=%s -> selected=%s", source_file.relative_path, new_selected)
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
        deltas: dict[Path, int] = {}
        for f in files_list:
            currently_selected = engine.selection.is_selected(f)
            if selected and not currently_selected:
                engine.selection.set_files_selected([f], True)
                current = f.path.parent
                while True:
                    deltas[current] = deltas.get(current, 0) + 1
                    if current == f.root or current.parent == current:
                        break
                    current = current.parent
            elif not selected and currently_selected:
                engine.selection.set_files_selected([f], False)
                current = f.path.parent
                while True:
                    deltas[current] = deltas.get(current, 0) - 1
                    if current == f.root or current.parent == current:
                        break
                    current = current.parent

        if self._dir_counts is not None:
            for current, delta in deltas.items():
                if current in self._dir_counts:
                    tot, sel = self._dir_counts[current]
                    self._dir_counts[current] = (tot, sel + delta)
        else:
            self._invalidate_selection_counts()
        logger.debug("set_files_selected n=%d -> selected=%s", len(files_list), selected)

    def apply_selection(self, mode: str, expr: str) -> int:
        n = self._require_scan("apply_selection").selection.apply_pattern(mode, expr)
        self._invalidate_selection_counts()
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
