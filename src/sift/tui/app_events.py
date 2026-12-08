"""View refresh, filtering, and status coordination for :class:`SiftApp`."""

from __future__ import annotations

from textual.widgets import Input, Label, Static, TabbedContent

from .widgets import (
    ActionsPane,
    ExtensionsPane,
    FileTableView,
    FileTreeView,
    PreviewPane,
)
from .widgets.file_table import MAX_TABLE_ROWS

VIEW_FILTER_DEBOUNCE = 0.25
SELECTION_COUNT_DEBOUNCE = 0.15


class EventLogicMixin:
    def _refresh_selection_labels(self) -> None:
        if self.engine is None:
            return
        self.query_one(FileTableView).refresh_markers(self.engine.selection)
        self.query_one(FileTreeView).refresh_markers(self.engine)
        self.query_one(ExtensionsPane).rebuild(self.engine)
        self._update_summary()
        self.query_one(ActionsPane).set_support(self.engine.transform_support())

    def _invalidate_views(self) -> None:
        self._dirty_views = {"tree", "table"}
        self._rebuild_active_view()

    def _rebuild_active_view(self) -> None:
        if self.engine is None:
            return
        tabs = self.query_one("#views", TabbedContent)
        if tabs.active == "tree-tab" and "tree" in self._dirty_views:
            self.query_one(FileTreeView).rebuild(self.engine)
            self._dirty_views.discard("tree")
        elif tabs.active == "table-tab" and "table" in self._dirty_views:
            self.query_one(FileTableView).rebuild(self.engine)
            self._dirty_views.discard("table")

    def _handle_tab_activated(self, event: TabbedContent.TabActivated) -> None:
        if event.tabbed_content.id != "views" or self.engine is None:
            return
        tab_id = event.tab.id if event.tab else ""
        if tab_id == "tree-tab" and "tree" in self._dirty_views:
            self.query_one(FileTreeView).rebuild(self.engine)
            self._dirty_views.discard("tree")
        elif tab_id == "table-tab" and "table" in self._dirty_views:
            self.query_one(FileTableView).rebuild(self.engine)
            self._dirty_views.discard("table")
        self.call_after_refresh(self._focus_active_view)

    def _handle_filter_changed(self, event: Input.Changed) -> None:
        if self.engine is None:
            return
        if event.input.id == "view-filter":
            self._view_filter_pending = event.value
            if self._view_filter_timer is not None:
                self._view_filter_timer.stop()
            self._view_filter_timer = self.set_timer(
                VIEW_FILTER_DEBOUNCE,
                self._commit_view_filter,
            )
        elif event.input.id == "selection-filter":
            if self._match_count_timer is not None:
                self._match_count_timer.stop()
            self._match_count_timer = self.set_timer(
                SELECTION_COUNT_DEBOUNCE,
                self._commit_match_count,
            )

    def _handle_filter_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "selection-filter":
            self._apply_selection("replace")
        elif event.input.id == "output-path":
            self._build_dump()

    def _commit_view_filter(self) -> None:
        expr = self._view_filter_pending
        self._view_filter_pending = None
        if expr is None or self.engine is None:
            return
        self.engine.set_view_patterns(expr)
        self._invalidate_views()
        self._update_summary()

    def _commit_match_count(self) -> None:
        if self.engine is None:
            return
        expr = self.query_one("#selection-filter", Input).value
        count = self.engine.count_selection_matches(expr)
        label = f"Matches: {count}" if expr else "Matches: —"
        self.query_one("#match-count", Label).update(label)

    def _update_summary(self) -> None:
        if self.engine is None:
            return
        d = len(self.engine.files)
        v = len(self.engine.visible_files())
        s = len(self.engine.selected_files())
        expr = self.query_one("#selection-filter", Input).value
        matches = self.engine.count_selection_matches(expr) if expr else "—"
        visible_label = f"{v}"
        if v > MAX_TABLE_ROWS:
            visible_label += f" (showing {MAX_TABLE_ROWS})"
        current = self.query_one(PreviewPane).target
        path = f" · {current.path}" if current else ""
        self.query_one("#status", Static).update(
            f"Discovered: {d} · Visible: {visible_label} · "
            f"Matches: {matches} · Selected: {s}{path}"
        )
