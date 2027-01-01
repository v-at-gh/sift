"""Flat DataTable rendering a hierarchical file tree.

Uses a DataTable instead of Textual's Tree widget so that the Length column
is a real column (per-row width, right-aligned) and so that row keys can be
stable — both are requirements of cursor preservation across rebuilds.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import ClassVar, cast

from rich.text import Text
from textual.binding import Binding
from textual.widgets import DataTable

from sift.logging_utils import log_phase

from ...core import SourceFile
from ...engine import SiftEngine
from ..format import (
    file_marker,
    format_datetime,
    format_size,
    selection_marker,
    selection_style,
)
from ..messages import (
    DirectoryToggleRequested,
    FileToggleRequested,
)
from .base import SiftDataTableView, get_pin_marker

logger = logging.getLogger("sift.tui")

MAX_TREE_ROWS = 5000


def _tree_sort_key(engine: SiftEngine, column: str):
    """Compose a sort key closure for entries under a directory."""

    def key(entry: tuple[str, Path | SourceFile]) -> tuple:
        _kind, item = entry
        if column == "length":
            primary = engine.dir_size(item) if isinstance(item, Path) else item.size
        elif column == "mtime":
            primary = engine.dir_mtime(item) if isinstance(item, Path) else item.mtime_ns
        else:
            return (0, _entry_name(item))
        return (primary, _entry_name(item))

    return key


def _entry_name(item: Path | SourceFile) -> str:
    if isinstance(item, Path):
        return item.name.casefold()
    return item.path.name.casefold()


class FileTreeView(SiftDataTableView):
    """Hierarchical file view with per-row Length column.

    Expansion state lives inside the widget (a set of directories), so
    (un)collapsing is a rebuild — which is cheap once ``_update_scope``
    batches row mutations into a single refresh.

    File/directory toggles are posted as domain messages; the widget
    never mutates the engine itself.
    """

    COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = [
        ("Files", "name", None),
        ("Length", "length", 15),
        ("Modified", "mtime", 17),
    ]

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("enter", "select_cursor", "Select", show=False),
    ]

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._expanded: set[Path] = set()
        self._row_keys: dict[str, tuple[str, Path | SourceFile]] = {}
        self._row_prefixes: dict[str, str] = {}
        self._row_sizes: dict[str, int] = {}
        self._index_of: dict[str, int] = {}
        self._hidden_count: int = 0

    @property
    def hidden_count(self) -> int:
        return self._hidden_count

    def _render_file_name(
        self,
        prefix: str,
        source_file: SourceFile,
        selected: bool,
        pinned: bool,
    ) -> Text:
        text = Text()
        text.append(prefix, style="dim")
        text.append(file_marker(selected), style="bold" if selected else "dim")
        text.append(f" {source_file.path.name}", style="bold" if selected else "dim")
        pin_char = get_pin_marker(self, pinned)
        if pin_char:
            text.append(f" {pin_char}", style="bold" if pinned else "dim")
        return text

    # --- public API ---

    def rebuild(
        self,
        engine: SiftEngine,
        *,
        cursor_target_key: str | None = None,
    ) -> None:
        self._engine = engine
        prev_key = cursor_target_key if cursor_target_key is not None else self._current_key()
        prev_row = self.cursor_row if self.row_count else 0
        prev_scroll = self.scroll_y

        rows: list[tuple[str, Text, str, int, int, tuple[str, Path | SourceFile]]] = []

        class TracedEngine:
            def __init__(self, eng: SiftEngine) -> None:
                self._eng = eng
                self.children_of_calls = 0
                self.dir_counts_calls = 0
                self.dir_size_calls = 0
                self.dir_mtime_calls = 0

            def children_of(self, d: Path):
                self.children_of_calls += 1
                return self._eng.children_of(d)

            def dir_counts(self, d: Path):
                self.dir_counts_calls += 1
                return self._eng.dir_counts(d)

            def dir_size(self, d: Path):
                self.dir_size_calls += 1
                return self._eng.dir_size(d)

            def dir_mtime(self, d: Path):
                self.dir_mtime_calls += 1
                return self._eng.dir_mtime(d)

            def __getattr__(self, name: str):
                return getattr(self._eng, name)

        traced_engine = TracedEngine(engine)

        with log_phase("tree.rebuild", logger, {"rows_hint": len(self._expanded)}):
            with log_phase("tree.rebuild.walk", logger):

                def emit(full_prefix: str, d: Path) -> None:
                    key = f"dir:{d}"
                    total, selected = traced_engine.dir_counts(d)
                    size = traced_engine.dir_size(d)
                    mtime = traced_engine.dir_mtime(d)
                    style = selection_style(selected, total)
                    text = Text()
                    text.append(full_prefix, style="dim")
                    text.append(selection_marker(selected, total), style=style)
                    text.append(f" {d.name or str(d)}/", style=style)
                    rows.append((key, text, full_prefix, size, mtime, ("dir", d)))

                def emit_file(full_prefix: str, f: SourceFile) -> None:
                    key = f"file:{f.identity}"
                    selection = traced_engine.selection
                    selected = selection.is_selected(f) if selection is not None else False
                    pins = getattr(self.app, "pins", None)
                    pinned = pins.contains(f.identity) if pins is not None else False
                    text = self._render_file_name(full_prefix, f, selected, pinned)
                    rows.append((key, text, full_prefix, f.size, f.mtime_ns, ("file", f)))

                def walk(directory: Path, ancestors: list[bool]) -> None:
                    subdirs, files = traced_engine.children_of(directory)
                    entries = [("dir", x) for x in subdirs] + [("file", x) for x in files]
                    with log_phase("tree.rebuild.sort", logger, {"entries": len(entries)}):
                        entries.sort(
                            key=_tree_sort_key(cast(SiftEngine, traced_engine), self._sort_column),
                            reverse=self._sort_reverse,
                        )
                    for i, (kind, item) in enumerate(entries):
                        is_last = i == len(entries) - 1
                        ancestor_prefix = "".join(" " if last else "│" for last in ancestors)
                        branch = "└" if is_last else "├"
                        full_prefix = ancestor_prefix + branch
                        if isinstance(item, Path):
                            emit(full_prefix, item)
                            if item in self._expanded:
                                walk(item, [*ancestors, is_last])
                        else:
                            emit_file(full_prefix, item)

                for root in traced_engine.roots:
                    emit("", root)
                    if root in self._expanded:
                        walk(root, ancestors=[])

            with log_phase("tree.rebuild.dir_queries", logger):
                logger.debug(
                    "tree.rebuild.dir_queries stats: children_of=%d, dir_counts=%d, dir_sizes=%d, dir_mtimes=%d",
                    traced_engine.children_of_calls,
                    traced_engine.dir_counts_calls,
                    traced_engine.dir_size_calls,
                    traced_engine.dir_mtime_calls,
                )

            with log_phase("tree.rebuild.rows", logger, {"rows": len(rows)}):
                total_rows = len(rows)
                self._hidden_count = max(0, total_rows - MAX_TREE_ROWS)
                if total_rows > MAX_TREE_ROWS:
                    rows = rows[:MAX_TREE_ROWS]

                self._row_keys.clear()
                self._row_prefixes.clear()
                self._row_sizes.clear()

                self._index_of = {rows[i][0]: i for i in range(len(rows))}
                if prev_key is not None and prev_key in self._index_of:
                    target = self._index_of[prev_key]
                else:
                    target = min(prev_row, max(0, len(rows) - 1))
                viewport_offset = max(0, prev_row - prev_scroll)

                with self._update_scope():
                    self._init_columns()
                    for key, label, prefix, size, mtime, kind_item in rows:
                        col_map = {
                            "name": label,
                            "length": Text(format_size(size, self._human_sizes), justify="right"),
                            "mtime": Text(format_datetime(mtime), justify="right"),
                        }
                        cells = [col_map[k] for _, k, _ in self._columns_spec if k in col_map]
                        self.add_row(*cells, key=key)
                        self._row_prefixes[key] = prefix
                        self._row_sizes[key] = size
                        self._row_keys[key] = kind_item

            with log_phase("tree.rebuild.cursor", logger):
                if self.row_count > 0:
                    clamped = min(target, self.row_count - 1)
                    max_scroll = max(0, self.virtual_size.height - self.size.height)
                    try:
                        self.move_cursor(row=clamped, column=0, animate=False, scroll=False)
                        self.scroll_to(
                            y=min(max(0, clamped - viewport_offset), max_scroll), animate=False
                        )
                    except Exception:  # noqa: BLE001, S110 -- cursor sync is best-effort during row updates
                        pass

    def refresh_markers(self, engine: SiftEngine) -> None:
        pins = getattr(self.app, "pins", None)
        update_count = 0
        dir_counts_count = 0
        file_count = 0
        dir_count = 0
        with (
            log_phase("tree.refresh_markers.batch", logger, {"rows": len(self._row_keys)}),
            self._update_scope(),
        ):
            with log_phase("tree.refresh_markers.loop", logger):
                for key, (kind, item) in self._row_keys.items():
                    prefix = self._row_prefixes.get(key, "")
                    if isinstance(item, SourceFile):
                        selection = engine.selection
                        selected = selection.is_selected(item) if selection is not None else False
                        pinned = pins.contains(item.identity) if pins is not None else False
                        text = self._render_file_name(prefix, item, selected, pinned)
                        self.update_cell(key, "name", text)
                        file_count += 1
                    else:
                        dir_total, dir_selected = engine.dir_counts(item)
                        dir_counts_count += 1
                        style = selection_style(dir_selected, dir_total)
                        text = Text()
                        text.append(prefix, style="dim")
                        text.append(selection_marker(dir_selected, dir_total), style=style)
                        text.append("  ", style=style)
                        text.append(f"{item.name or str(item)}/", style=style)
                        self.update_cell(key, "name", text)
                        dir_count += 1
                    update_count += 1
            logger.debug(
                "tree.refresh_markers stats: updates=%d, files=%d, dirs=%d, dir_counts_calls=%d",
                update_count,
                file_count,
                dir_count,
                dir_counts_count,
            )

    def _iter_length_cells(self) -> Iterable[tuple[str, int]]:
        return self._row_sizes.items()

    def current_key(self) -> str | None:
        return self._current_key()

    def current_kind_and_item(self) -> tuple[str | None, Path | SourceFile | None]:
        key = self._current_key()
        if not key:
            return None, None
        return self._row_keys.get(key, (None, None))

    def current_file(self) -> SourceFile | None:
        _kind, item = self.current_kind_and_item()
        return item if isinstance(item, SourceFile) else None

    def current_extension(self) -> str | None:
        f = self.current_file()
        return f.extension if f else None

    def toggle_current(self) -> None:
        """Post the appropriate toggle for the current row (x key)."""
        _kind, item = self.current_kind_and_item()
        if isinstance(item, SourceFile):
            self.post_message(FileToggleRequested(item))
        elif isinstance(item, Path):
            self.post_message(DirectoryToggleRequested(item))

    def collapse_current(self) -> None:
        """Vim-tree ``h``: collapse dir, or jump to parent for file/leaf."""
        if self._engine is None:
            return
        kind, item = self.current_kind_and_item()
        if isinstance(item, Path) and item in self._expanded:
            with log_phase("tree.collapse_current", logger, {"dir": str(item)}):
                self._expanded.remove(item)
                self.rebuild(self._engine)
            return
        if item is None:
            return
        parent_key = self._parent_dir_key(kind, item)
        if parent_key is None:
            return
        idx = self._index_of.get(parent_key)
        if idx is None:
            return
        self.move_cursor(row=idx, column=0, animate=False, scroll=True)

    def collapse_to_root(self) -> None:
        """Collapse every expanded directory; cursor goes to the first root."""
        if self._engine is None or not self._engine.roots:
            return
        with log_phase("tree.collapse_all", logger, {"expanded_before": len(self._expanded)}):
            self._expanded.clear()
            self.rebuild(
                self._engine,
                cursor_target_key=f"dir:{self._engine.roots[0]}",
            )

    def expand_all(self) -> None:
        """Expand every visible directory recursively."""
        if self._engine is None:
            return
        with log_phase("tree.expand_all", logger):
            with log_phase("tree.expand_all.collect_dirs", logger):
                dirs_visible = getattr(self._engine, "_dirs_with_visible", None)
                if dirs_visible is not None:
                    dirs = list(dirs_visible)
                else:
                    dirs = []
                    stack = list(self._engine.roots)
                    while stack:
                        d = stack.pop()
                        subdirs, _ = self._engine.children_of(d)
                        for sd in subdirs:
                            dirs.append(sd)
                            stack.append(sd)
                logger.debug("tree.expand_all.collect_dirs: %d dirs", len(dirs))
            self._expanded.update(dirs)
            self._expanded.update(self._engine.roots)
            with log_phase(
                "tree.expand_all.rebuild", logger, {"expanded_dirs": len(self._expanded)}
            ):
                self.rebuild(self._engine)

        with suppress(Exception):
            if self._hidden_count > 0:
                self.app.notify(
                    f"Expanded all: showing {MAX_TREE_ROWS} rows ({self._hidden_count} hidden due to row cap)",
                    timeout=4,
                )
            else:
                self.app.notify(f"Expanded all: {self.row_count} rows", timeout=2)

    def expand_current(self) -> None:
        """Expand current directory if collapsed (l key)."""
        if self._engine is None:
            return
        _kind, item = self.current_kind_and_item()
        if isinstance(item, Path) and item not in self._expanded:
            with log_phase("tree.expand_current", logger, {"dir": str(item)}):
                self._expanded.add(item)
                self.rebuild(self._engine)

    def _parent_dir_key(self, kind: str | None, item: Path | SourceFile | None) -> str | None:
        if self._engine is None or item is None:
            return None
        if isinstance(item, SourceFile):
            parent = item.path.parent
        elif isinstance(item, Path):
            parent = item.parent
        else:
            return None
        for root in self._engine.roots:
            if parent == root or parent.is_relative_to(root):
                return f"dir:{parent}"
        return None

    # --- events ---

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Enter (or double-click): expand/collapse directory, toggle file."""
        if event.data_table is not self:
            return
        _kind, item = self.current_kind_and_item()
        if isinstance(item, Path):
            if item in self._expanded:
                self._expanded.remove(item)
            else:
                self._expanded.add(item)
            if self._engine is not None:
                self.rebuild(self._engine)
        elif isinstance(item, SourceFile):
            self.post_message(FileToggleRequested(item))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.data_table is not self:
            return
        column_key = str(event.column_key.value) if event.column_key else ""
        res = self._handle_sort_header(
            column_key,
            {"name", "length", "mtime"},
            {"length", "mtime"},
        )
        if res is not None and self._engine is not None:
            self.rebuild(self._engine)
