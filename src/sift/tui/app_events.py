"""View refresh, filtering, and status coordination for :class:`SiftApp`."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from textual.css.query import NoMatches
from textual.timer import Timer
from textual.widgets import Input, Label, Static

from sift.logging_utils import log_phase, trace

from ..pins import MAX_PINS

from .widgets import (
    ActionsPane,
    ExtensionsPane,
    PreviewPane,
    SelectedFilesView,
    ViewHost,
)
from .widgets.base import FileView
from .widgets.file_table import MAX_TABLE_ROWS

logger = logging.getLogger("sift.tui")

if TYPE_CHECKING:
    from ..engine import SiftEngine
    from ..pins import PinnedFiles
    from .widgets.base import FileView

VIEW_FILTER_DEBOUNCE = 0.25
SELECTION_COUNT_DEBOUNCE = 0.15


class EventLogicMixin:
    if TYPE_CHECKING:
        engine: SiftEngine | None
        pins: PinnedFiles
        file_views: list[FileView]
        _dirty_views: set[str]

        def query_one(self, *args: Any, **kwargs: Any) -> Any: ...

        def set_timer(self, *args: Any, **kwargs: Any) -> Timer: ...

        def call_after_refresh(self, *args: Any, **kwargs: Any) -> Any: ...

        def _apply_selection(self, mode: str) -> None: ...

        def _build_dump(self) -> None: ...

        def _focus_active_view(self) -> None: ...

    _view_filter_pending: str | None
    _selection_filter_pending: str | None
    _view_filter_timer: Timer | None
    _match_count_timer: Timer | None

    def _refresh_selection_labels(self) -> None:
        if self.engine is None:
            return
        view_host = self.query_one(ViewHost)
        active_view = view_host.current_active_view()
        with log_phase("refresh_selection_labels", logger):
            for view in self.file_views:
                key = (view.id or "").removeprefix("file-")
                if view == active_view:
                    with log_phase(f"view.refresh_markers({key})", logger):
                        view.refresh_markers(self.engine)
                else:
                    self._dirty_views.add(key)
            with log_phase("extensions_rebuild", logger):
                self.query_one(ExtensionsPane).rebuild(self.engine)
            with log_phase("update_summary", logger):
                self._update_summary()
            with log_phase("actions_set_support", logger):
                self.query_one(ActionsPane).set_support(self.engine.transform_support())

    def _invalidate_views(self) -> None:
        with log_phase(
            "view_filter.invalidate_views", logger, {"dirty_count": len(self.file_views)}
        ):
            self._dirty_views = {(v.id or "").removeprefix("file-") for v in self.file_views}
            self._rebuild_active_view()

    def _rebuild_active_view(self) -> None:
        if self.engine is None:
            return
        view_host = self.query_one(ViewHost)
        active_view = view_host.current_active_view()
        for view in self.file_views:
            key = (view.id or "").removeprefix("file-")
            if view == active_view and (
                key in self._dirty_views or isinstance(view, SelectedFilesView)
            ):
                with log_phase("view_filter.active_rebuild", logger, {"view": key}):
                    if isinstance(view, FileView):
                        view.rebuild(self.engine)
                self._dirty_views.discard(key)

    def _handle_view_activated(self, event: ViewHost.ViewActivated) -> None:
        if self.engine is None:
            return
        view = event.view
        if view and view.id:
            key = (view.id or "").removeprefix("file-")
            if key in self._dirty_views or isinstance(view, SelectedFilesView):
                if isinstance(view, FileView):
                    view.rebuild(self.engine)
                self._dirty_views.discard(key)
        self.call_after_refresh(self._focus_active_view)

    def _handle_filter_changed(self, event: Input.Changed) -> None:
        if self.engine is None:
            return
        if event.input.id == "view-filter":
            prev_val = getattr(self, "_view_filter_pending", None)
            self._view_filter_pending = event.value
            if self._view_filter_timer is not None:
                self._view_filter_timer.stop()
                if prev_val is not None and prev_val != event.value:
                    trace(
                        logger,
                        "view_filter.debounce.supersede prev=%r new=%r",
                        prev_val if len(prev_val) <= 80 else f"{prev_val[:77]}...",
                        event.value if len(event.value) <= 80 else f"{event.value[:77]}...",
                    )
            expr = event.value if len(event.value) <= 80 else f"{event.value[:77]}..."
            trace(
                logger,
                "view_filter.debounce.schedule expr=%r delay_ms=%d",
                expr,
                int(VIEW_FILTER_DEBOUNCE * 1000),
            )
            self._view_filter_timer = self.set_timer(
                VIEW_FILTER_DEBOUNCE,
                self._commit_view_filter,
            )
        elif event.input.id == "selection-filter":
            prev_val = getattr(self, "_selection_filter_pending", None)
            self._selection_filter_pending = event.value
            if self._match_count_timer is not None:
                self._match_count_timer.stop()
                if prev_val is not None and prev_val != event.value:
                    trace(
                        logger,
                        "selection_count.debounce.supersede prev=%r new=%r",
                        prev_val if len(prev_val) <= 80 else f"{prev_val[:77]}...",
                        event.value if len(event.value) <= 80 else f"{event.value[:77]}...",
                    )
            expr = event.value if len(event.value) <= 80 else f"{event.value[:77]}..."
            trace(
                logger,
                "selection_count.debounce.schedule expr=%r delay_ms=%d",
                expr,
                int(SELECTION_COUNT_DEBOUNCE * 1000),
            )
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
        expr_for_log = expr if len(expr) <= 80 else f"{expr[:77]}..."
        trace(logger, "view_filter.debounce.fired expr=%r", expr_for_log)
        fields: dict[str, str | int] = {"expr": expr_for_log}
        with log_phase("_commit_view_filter", logger, fields):
            n_before = len(self.engine.visible_files())
            fields["n_visible_before"] = n_before
            self.engine.set_view_patterns(expr)
            self._invalidate_views()
            with log_phase("view_filter.update_summary", logger):
                self._update_summary()
            n_after = len(self.engine.visible_files())
            fields["n_visible_after"] = n_after

    def _commit_match_count(self) -> None:
        if self.engine is None:
            return
        try:
            expr = self.query_one("#selection-filter", Input).value
        except NoMatches:
            expr = ""
        self._selection_filter_pending = None
        expr_for_log = expr if len(expr) <= 80 else f"{expr[:77]}..."
        trace(logger, "selection_count.debounce.fired expr=%r", expr_for_log)
        fields: dict[str, str | int] = {"expr": expr_for_log}
        with log_phase("selection_count.commit", logger, fields):
            count = self.engine.count_selection_matches(expr)
            fields["n_matches"] = count
        label = f"Matches: {count}" if expr else "Matches: —"
        self.query_one("#match-count", Label).update(label)

    def _update_summary(self) -> None:
        if self.engine is None:
            return
        d = len(self.engine.files)
        v = len(self.engine.visible_files())
        s = (
            self.engine.selection_stats().total_selected
            if hasattr(self.engine, "selection_stats")
            else len(self.engine.selected_files())
        )
        try:
            expr = self.query_one("#selection-filter", Input).value
        except NoMatches:
            expr = ""
        matches = self.engine.count_selection_matches(expr) if expr else "—"
        visible_label = f"{v}"
        if v > MAX_TABLE_ROWS:
            visible_label += f" (showing {MAX_TABLE_ROWS})"
        current = self.query_one(PreviewPane).target
        path = f" · {current.path}" if current else ""
        pins = getattr(self, "pins", None)
        pinned_count = len(pins.ordered()) if pins is not None else 0
        pinned_str = f" · Pinned: {pinned_count}/{MAX_PINS}" if pinned_count > 0 else ""
        self.query_one("#status", Static).update(
            f"Discovered: {d} · Visible: {visible_label} · Matches: {matches} · Selected: {s}{pinned_str}{path}"
        )
