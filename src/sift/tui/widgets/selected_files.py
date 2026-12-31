"""Selected files view listing all currently selected files across the index."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.widgets import DataTable

from ...core import SourceFile
from ...engine import SiftEngine
from ..format import file_marker, format_datetime, format_size, styled_pin_row
from ..messages import FileToggleRequested
from .base import SiftDataTableView, get_pin_marker


class SelectedFilesView(SiftDataTableView):
    """DataTable view listing all currently selected files across the index."""

    COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = [
        ("Files", "name", None),
        ("Length", "length", 15),
        ("Modified", "mtime", 17),
    ]

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._row_to_file: dict[str, SourceFile] = {}
        self._index_of: dict[str, int] = {}
        self._pending_cursor: tuple[int, int] | None = None
        self._is_placeholder: bool = False

    def rebuild(self, engine: SiftEngine) -> None:
        """Rebuild rows from engine state; preserve cursor by identity."""
        self._engine = engine
        prev_key = self._current_key()
        prev_row = self.cursor_row if self.row_count else 0
        prev_scroll = self.scroll_y

        self._init_columns()
        self._row_to_file.clear()
        self._index_of.clear()

        files = list(engine.selected_files())

        if not files:
            self._is_placeholder = True
            placeholder_text = Text("(no files selected)", style="dim italic")
            self.add_row(
                placeholder_text,
                Text("", justify="right"),
                Text("", justify="right"),
                key="__placeholder__",
            )
            return

        self._is_placeholder = False

        def sort_key(file: SourceFile) -> tuple[int | str, ...]:
            display_path = engine.get_display_path(file).casefold()
            if self._sort_column == "length":
                return (file.size, display_path)
            if self._sort_column == "mtime":
                return (file.mtime_ns, display_path)
            return (display_path,)

        files.sort(key=sort_key, reverse=self._sort_reverse)

        pins = getattr(self.app, "pins", None)
        with self._update_scope():
            for idx, f in enumerate(files):
                disp_path = engine.get_display_path(f)
                marker = file_marker(True)
                pinned = pins.contains(f.identity) if pins is not None else False
                pin_char = get_pin_marker(self, pinned)
                row_label = styled_pin_row(marker, pin_char, disp_path, "bold")
                col_map = {
                    "name": row_label,
                    "length": Text(format_size(f.size, self._human_sizes), justify="right"),
                    "mtime": Text(format_datetime(f.mtime_ns), justify="right"),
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

    def refresh_markers(self, engine: SiftEngine) -> None:
        self.rebuild(engine)

    def _iter_length_cells(self) -> Iterable[tuple[str, int]]:
        return ((k, f.size) for k, f in self._row_to_file.items())

    def current_file(self) -> SourceFile | None:
        key = self._current_key()
        if not key or key == "__placeholder__":
            return None
        return self._row_to_file.get(key)

    def current_kind_and_item(self) -> tuple[str | None, Path | SourceFile | None]:
        f = self.current_file()
        return ("file", f) if f is not None else (None, None)

    def toggle_current(self) -> None:
        f = self.current_file()
        if f is not None:
            self.post_message(FileToggleRequested(f))

    def apply_sort(self, column: str) -> None:
        res = self._handle_sort_header(
            column,
            {"name", "length", "mtime"},
            {"length", "mtime"},
        )
        if res is not None and self._engine is not None:
            self.rebuild(self._engine)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table is not self:
            return
        self.toggle_current()

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.data_table is not self:
            return
        column_key = str(event.column_key.value) if event.column_key else ""
        self.apply_sort(column_key)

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
