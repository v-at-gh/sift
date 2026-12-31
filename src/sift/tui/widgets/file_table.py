"""Paginated, sortable list of visible files."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.message import Message
from textual.widgets import DataTable

from sift.logging_utils import log_phase

from ...core import SourceFile
from ...engine import SiftEngine
from ..format import (
    file_marker,
    format_datetime,
    format_size,
    styled_pin_row,
)
from ..messages import FileToggleRequested
from .base import SiftDataTableView, get_pin_marker

logger = logging.getLogger("sift.tui")

MAX_TABLE_ROWS = 1000


class FileTableView(SiftDataTableView):
    """Sortable file list with pagination and cursor preservation."""

    COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = [
        ("Files", "name", None),
        ("Length", "length", 15),
        ("Modified", "mtime", 17),
        ("Changed", "ctime", 17),
    ]

    class SortChanged(Message):
        """Sort column or direction changed; rebuild is the app's job."""

        def __init__(self, column: str, reverse: bool) -> None:
            self.column = column
            self.reverse = reverse
            super().__init__()

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._row_to_file: dict[str, SourceFile] = {}
        self._index_of: dict[str, int] = {}
        self._hidden_count: int = 0
        self._pending_cursor: tuple[int, int] | None = None

    # --- public API ---

    @property
    def hidden_count(self) -> int:
        """Files beyond MAX_TABLE_ROWS not currently shown."""
        return self._hidden_count

    def rebuild(self, engine: SiftEngine) -> None:
        """Rebuild rows from engine state; preserve cursor by identity."""
        self._engine = engine
        prev_key = self._current_key()
        prev_row = self.cursor_row if self.row_count else 0
        prev_scroll = self.scroll_y

        self._init_columns()

        self._row_to_file.clear()
        self._index_of.clear()

        visible = list(engine.visible_files())

        def sort_key(file: SourceFile) -> tuple[int | str, ...]:
            path_key = (str(file.root).casefold(), file.relative_path.casefold())
            if self._sort_column == "length":
                return (file.size, *path_key)
            if self._sort_column == "mtime":
                return (file.mtime_ns, *path_key)
            if self._sort_column == "ctime":
                return (file.ctime_ns, *path_key)
            return path_key

        visible.sort(key=sort_key, reverse=self._sort_reverse)

        to_show = visible[:MAX_TABLE_ROWS]
        self._hidden_count = len(visible) - len(to_show)

        pins = getattr(self.app, "pins", None)
        for idx, f in enumerate(to_show):
            selection = engine.selection
            selected = selection.is_selected(f) if selection is not None else False
            pinned = pins.contains(f.identity) if pins is not None else False
            pin_char = get_pin_marker(self, pinned)
            row_label = styled_pin_row(
                file_marker(selected),
                pin_char,
                engine.get_display_path(f),
                "bold" if selected else "dim",
            )
            col_map = {
                "name": row_label,
                "length": Text(format_size(f.size, self._human_sizes), justify="right"),
                "mtime": Text(format_datetime(f.mtime_ns), justify="right"),
                "ctime": Text(format_datetime(f.ctime_ns), justify="right"),
            }
            cells = [col_map[k] for _, k, _ in self._columns_spec if k in col_map]
            self.add_row(*cells, key=f.identity)
            self._row_to_file[f.identity] = f
            self._index_of[f.identity] = idx

        if self.row_count == 0:
            return

        if prev_key is not None and prev_key in self._index_of:
            target = self._index_of[prev_key]
        else:
            target = min(prev_row, self.row_count - 1)

        viewport_offset = int(max(0, prev_row - prev_scroll))
        self._pending_cursor = (target, viewport_offset)
        self.call_after_refresh(self._apply_cursor)

    def current_file(self) -> SourceFile | None:
        key = self._current_key()
        return self._row_to_file.get(key) if key else None

    def current_kind_and_item(self) -> tuple[str | None, Path | SourceFile | None]:
        f = self.current_file()
        return ("file", f) if f else (None, None)

    def refresh_markers(self, engine: SiftEngine) -> None:
        pins = getattr(self.app, "pins", None)
        update_count = 0
        with (
            log_phase("table.refresh_markers.batch", logger, {"rows": len(self._row_to_file)}),
            self._update_scope(),
        ):
            with log_phase("table.refresh_markers.loop", logger):
                for row_key, f in self._row_to_file.items():
                    selection = engine.selection
                    selected = selection.is_selected(f) if selection is not None else False
                    pinned = pins.contains(f.identity) if pins is not None else False
                    pin_char = get_pin_marker(self, pinned)
                    path_str = (
                        self._engine.get_display_path(f)
                        if self._engine is not None
                        else f.relative_path
                    )
                    row = styled_pin_row(
                        file_marker(selected),
                        pin_char,
                        path_str,
                        "bold" if selected else "dim",
                    )
                    self.update_cell(row_key, "name", row)
                    update_count += 1
            logger.debug("table.refresh_markers update_cell count: %d", update_count)

    def _iter_length_cells(self) -> Iterable[tuple[str, int]]:
        return ((k, f.size) for k, f in self._row_to_file.items())

    def apply_sort(self, column: str) -> None:
        res = self._handle_sort_header(
            column,
            {"name", "length", "mtime", "ctime"},
            {"length", "mtime", "ctime"},
        )
        if res is not None:
            col, rev = res
            self.post_message(self.SortChanged(col, rev))

    # --- events ---

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table is not self:
            return
        f = self.current_file()
        if f is not None:
            self.post_message(FileToggleRequested(f))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.data_table is not self:
            return
        column_key = str(event.column_key.value) if event.column_key else ""
        self.apply_sort(column_key)

    # --- private ---

    def _apply_cursor(self) -> None:
        pending = self._pending_cursor
        self._pending_cursor = None
        if pending is None:
            return
        target, viewport_offset = pending
        if target >= self.row_count:
            target = max(0, self.row_count - 1)
        max_scroll = max(0, self.virtual_size.height - self.size.height)
        try:
            self.scroll_to(
                y=min(max(0, target - viewport_offset), max_scroll),
                animate=False,
            )
            self.move_cursor(row=target, column=0, animate=False, scroll=False)
        except Exception:  # noqa: BLE001, S110 -- cursor sync is best-effort during row updates
            pass
