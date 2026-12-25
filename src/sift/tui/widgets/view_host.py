"""Abstract ViewHost container, TabbedViewHost, and PanesViewHost implementations for SIFT TUI."""

from __future__ import annotations

from collections.abc import Iterable

from textual import on
from textual.app import ComposeResult
from textual.containers import Container
from textual.css.query import NoMatches
from textual.events import Focus
from textual.message import Message
from textual.widget import Widget
from textual.widgets import TabbedContent, TabPane


class ViewHost(Container):
    """Abstract base container hosting SIFT views (tabs or panes)."""

    class ViewActivated(Message):
        """Posted when a view becomes active or focused."""

        def __init__(self, view: Widget) -> None:
            self.view = view
            super().__init__()

    def iter_visible_views(self) -> Iterable[Widget]:
        """Return views currently visible on screen."""
        raise NotImplementedError

    def current_active_view(self) -> Widget | None:
        """Return the currently active/focused view widget."""
        raise NotImplementedError

    def focus_view(self, view: Widget) -> None:
        """Focus a specific view widget."""
        raise NotImplementedError

    def set_active_view(self, view: Widget) -> None:
        """Make a view active (tabs: switch tab; panes: focus pane)."""
        raise NotImplementedError

    def previous_view(self) -> Widget | None:
        """Return the previously active view widget (for toggle-back)."""
        raise NotImplementedError


class TabbedViewHost(ViewHost):
    """Tab-based implementation of ViewHost wrapping Textual TabbedContent."""

    def __init__(
        self,
        *,
        initial: str,
        view_specs: list[tuple[str, str, Widget]],
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._initial = initial
        self._specs = view_specs
        self._tab_to_widget: dict[str, Widget] = {
            tab_id: widget for tab_id, _, widget in view_specs
        }
        self._widget_to_tab: dict[Widget, str] = {
            widget: tab_id for tab_id, _, widget in view_specs
        }
        self._active_tab: str = initial
        self._previous_tab: str = initial

    def compose(self) -> ComposeResult:
        with TabbedContent(initial=self._initial, id="views-tabs"):
            for tab_id, title, widget in self._specs:
                with TabPane(title, id=tab_id):
                    yield widget

    def on_mount(self) -> None:
        try:
            tabs = self.query_one(TabbedContent)
            if tabs.active in self._tab_to_widget:
                self._active_tab = tabs.active
        except NoMatches:
            pass

    @on(TabbedContent.TabActivated)
    def _on_tab_activated(self, event: TabbedContent.TabActivated) -> None:
        if event.tabbed_content.id != "views-tabs":
            return
        tab_id = event.tab.id if event.tab else ""
        if tab_id in self._tab_to_widget:
            if tab_id != self._active_tab:
                self._previous_tab = self._active_tab
                self._active_tab = tab_id
            widget = self._tab_to_widget[tab_id]
            self.post_message(self.ViewActivated(widget))

    def iter_visible_views(self) -> Iterable[Widget]:
        widget = self._tab_to_widget.get(self._active_tab)
        if widget is not None:
            yield widget

    def current_active_view(self) -> Widget | None:
        return self._tab_to_widget.get(self._active_tab)

    def focus_view(self, view: Widget) -> None:
        self.set_active_view(view)
        view.focus()

    def set_active_view(self, view: Widget) -> None:
        tab_id = self._widget_to_tab.get(view)
        if tab_id:
            if tab_id != self._active_tab:
                self._previous_tab = self._active_tab
                self._active_tab = tab_id
            try:
                tabs = self.query_one(TabbedContent)
                tabs.active = tab_id
            except NoMatches:
                pass
            self.post_message(self.ViewActivated(view))
            view.focus()

    def previous_view(self) -> Widget | None:
        return self._tab_to_widget.get(self._previous_tab)


class PanesViewHost(ViewHost):
    """Multi-pane implementation of ViewHost displaying views side-by-side."""

    def __init__(
        self,
        *,
        view_specs: list[tuple[str, str, Widget]],
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._specs = view_specs
        self._widgets: list[Widget] = [widget for _, _, widget in view_specs]
        self._widget_set: set[Widget] = set(self._widgets)
        self._active_view: Widget | None = self._widgets[0] if self._widgets else None
        self._previous_view: Widget | None = self._widgets[0] if self._widgets else None

    def compose(self) -> ComposeResult:
        for _, _, widget in self._specs:
            yield widget

    @on(Focus)
    def _on_focus(self, event: Focus) -> None:
        target = getattr(event, "sender", None)
        pane = self._find_pane(target)
        if pane is not None and pane in self._widget_set and pane != self._active_view:
            self._previous_view = self._active_view
            self._active_view = pane
            self.post_message(self.ViewActivated(pane))

    def _find_pane(self, widget: Widget | None) -> Widget | None:
        curr: Widget | None = widget
        while curr is not None and curr != self:
            if curr in self._widget_set:
                return curr
            curr = curr.parent if isinstance(curr.parent, Widget) else None
        return None

    def iter_visible_views(self) -> Iterable[Widget]:
        yield from self._widgets

    def current_active_view(self) -> Widget | None:
        return self._active_view

    def focus_view(self, view: Widget) -> None:
        self.set_active_view(view)

    def set_active_view(self, view: Widget) -> None:
        if view in self._widget_set:
            if view != self._active_view:
                self._previous_view = self._active_view
                self._active_view = view
            view.focus()
            self.post_message(self.ViewActivated(view))

    def previous_view(self) -> Widget | None:
        return self._previous_view
