"""Base DataTable view and FileView protocol for SIFT TUI widgets."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol, runtime_checkable

from textual.widgets import DataTable

from ...core import SourceFile
from ...engine import SiftEngine
from ..format import format_size
from ..messages import CurrentFileChanged


@runtime_checkable
class FileView(Protocol):
    id: str | None

    def rebuild(self, engine: SiftEngine) -> None:
        ...

    def refresh_markers(self, engine: SiftEngine) -> None:
        ...

    def set_human_sizes(self, human: bool) -> None:
        ...

    def current_file(self) -> SourceFile | None:
        ...

    def current_kind_and_item(self) -> tuple[str | None, Path | SourceFile | None]:
        ...


class SiftDataTableView(DataTable):
    """Base DataTable view hosting shared initialization, cursor, size, and sort helpers."""

    COLUMNS: list[tuple[str, str, int | None]] = []

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(
            id=id,
            cursor_type="row",
            show_row_labels=False,
        )
        self._columns_created = False
        self._human_sizes = False
        self._sort_column: str = "name"
        self._sort_reverse: bool = False
        self._engine: SiftEngine | None = None

    @property
    def sort_column(self) -> str:
        return self._sort_column

    @property
    def sort_reverse(self) -> bool:
        return self._sort_reverse

    def _init_columns(self) -> None:
        length_width = 15 if not self._human_sizes else 9
        self.clear(columns=not self._columns_created)
        if not self._columns_created:
            for label, key, width in self.COLUMNS:
                w = width if key != "length" else length_width
                self.add_column(label, key=key, width=w)
            self._columns_created = True
        else:
            try:
                self.columns["length"].width = length_width
            except Exception:
                pass

    def _iter_length_cells(self) -> Iterable[tuple[str, int]]:
        return ()

    def set_human_sizes(self, human: bool) -> None:
        if human == self._human_sizes:
            return
        self._human_sizes = human
        length_width = 15 if not human else 9
        try:
            self.columns["length"].width = length_width
        except Exception:
            pass
        for row_key, size in self._iter_length_cells():
            self.update_cell(row_key, "length", format_size(size, human))

    def _current_key(self) -> str | None:
        if self.row_count == 0:
            return None
        try:
            rk, _ = self.coordinate_to_cell_key(self.cursor_coordinate)
        except Exception:
            return None
        return getattr(rk, "value", str(rk))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table is not self:
            return
        self.post_message(CurrentFileChanged(self.current_file()))

    def _handle_sort_header(
        self,
        column_key: str,
        valid_columns: set[str],
        default_reverse_cols: set[str],
    ) -> tuple[str, bool] | None:
        if column_key not in valid_columns:
            return None
        if column_key == self._sort_column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = column_key
            self._sort_reverse = column_key in default_reverse_cols
        return self._sort_column, self._sort_reverse
