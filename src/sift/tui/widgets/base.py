"""Base DataTable view and FileView protocol for SIFT TUI widgets."""

from __future__ import annotations

import os
from collections.abc import Iterable
from contextlib import AbstractContextManager, nullcontext, suppress
from pathlib import Path
from typing import Any, ClassVar, Protocol, runtime_checkable

from rich.text import Text
from textual.events import Resize
from textual.widgets import DataTable
from textual.widgets.data_table import ColumnKey

from ...core import SourceFile
from ...engine import SiftEngine
from ..format import format_size
from ..messages import CurrentFileChanged


def get_pin_marker(widget: Any, pinned: bool) -> str:
    if not pinned:
        return " "
    try:
        from ...config import resolve_pin_marker

        cfg = widget.app._config
        return resolve_pin_marker(cfg.ui)
    except Exception:  # noqa: BLE001
        return "⚑"


@runtime_checkable
class FileView(Protocol):
    @property
    def id(self) -> str | None: ...

    COLUMNS: ClassVar[list[tuple[str, str, int | None]]]

    @property
    def columns_spec(self) -> list[tuple[str, str, int | None]]: ...

    def rebuild(self, engine: SiftEngine) -> None: ...

    def refresh_markers(self, engine: SiftEngine) -> None: ...

    def set_human_sizes(self, human: bool) -> None: ...

    def set_columns(self, spec: list[tuple[str, str, int | None]]) -> None: ...

    def focus(self, scroll_visible: bool = ...) -> Any: ...

    def current_file(self) -> SourceFile | None: ...

    def current_kind_and_item(self) -> tuple[str | None, Path | SourceFile | None]: ...


def validate_column_spec(
    default_columns: list[tuple[str, str, int | None]],
    requested_keys: list[str],
) -> list[tuple[str, str, int | None]]:
    """Validate requested column keys against default columns; fall back to default if invalid or missing 'name'."""
    if not requested_keys or "name" not in requested_keys:
        return list(default_columns)
    default_map = {key: (label, key, width) for label, key, width in default_columns}
    spec = []
    for k in requested_keys:
        if k in default_map:
            spec.append(default_map[k])
        else:
            return list(default_columns)
    return spec


class SiftDataTableView(DataTable):
    """Base DataTable view hosting shared initialization, cursor, size, and sort helpers."""

    COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = []

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(
            id=id,
            cursor_type="row",
            show_row_labels=False,
        )
        self._columns_created = False
        self._columns_spec = list(self.COLUMNS)
        self._human_sizes = False
        self._sort_column: str = "name"
        self._sort_reverse: bool = False
        self._engine: SiftEngine | None = None

    @property
    def columns_spec(self) -> list[tuple[str, str, int | None]]:
        """Read-only copy of active column specification."""
        return list(self._columns_spec)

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
            for label, key, width in self._columns_spec:
                w: int | None
                if key == "length":
                    w = length_width
                elif key == "name" and width is None:
                    w = 50
                else:
                    w = width
                self.add_column(label, key=key, width=w)
            self._columns_created = True
        else:
            with suppress(KeyError):
                self.columns[ColumnKey("length")].width = length_width
        self._update_name_width()

    def on_resize(self, event: Resize) -> None:
        self.call_after_refresh(self._update_name_width)

    def _update_name_width(self) -> None:
        if not self.columns:
            return
        other_width = sum(
            int(col.width or 0) for key, col in self.columns.items() if key.value != "name"
        )
        padding = len(self.columns) * 2
        scrollbar_space = self.scrollbar_size_vertical if self.max_scroll_y > 0 else 0
        new_name_width = max(20, self.size.width - other_width - padding - scrollbar_space)
        with suppress(KeyError, Exception):
            name_col = self.columns.get(ColumnKey("name"))
            if name_col is not None:
                name_col.width = new_name_width

    def set_columns(self, spec: list[tuple[str, str, int | None]]) -> None:
        self._columns_spec = list(spec)
        self._columns_created = False

    def current_file(self) -> SourceFile | None:
        return None

    def _iter_length_cells(self) -> Iterable[tuple[str, int]]:
        return ()

    def set_human_sizes(self, human: bool) -> None:
        if human == self._human_sizes:
            return
        self._human_sizes = human
        length_width = 15 if not human else 9
        with suppress(KeyError):
            self.columns[ColumnKey("length")].width = length_width
        for row_key, size in self._iter_length_cells():
            self.update_cell(row_key, "length", Text(format_size(size, human), justify="right"))

    def _current_key(self) -> str | None:
        if self.row_count == 0:
            return None
        try:
            rk, _ = self.coordinate_to_cell_key(self.cursor_coordinate)
        except Exception:  # noqa: BLE001 -- the cursor can become stale during a row rebuild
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

    def _update_scope(self) -> AbstractContextManager[None]:
        """Batch UI refreshes when available; fall back to no-op."""
        if os.environ.get("SIFT_DISABLE_BATCH", "").strip().lower() in {"1", "true", "yes", "on"}:
            return nullcontext()
        try:
            return self.app.batch_update()
        except (AttributeError, RuntimeError):
            return nullcontext()
