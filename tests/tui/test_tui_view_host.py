from __future__ import annotations

from pathlib import Path
import pytest
from textual.app import App, ComposeResult
from textual.widgets import Static

from sift.tui.widgets import TabbedViewHost, ViewHost


async def test_viewhost_methods() -> None:
    view1 = Static("View 1", id="v1")
    view2 = Static("View 2", id="v2")

    class _HostApp(App):
        def compose(self) -> ComposeResult:
            yield TabbedViewHost(
                initial="v1-tab",
                view_specs=[
                    ("v1-tab", "Tab 1", view1),
                    ("v2-tab", "Tab 2", view2),
                ],
                id="views",
            )

    app = _HostApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        vh = app.query_one(TabbedViewHost)

        # current_active_view
        assert vh.current_active_view() == view1

        # iter_visible_views
        assert list(vh.iter_visible_views()) == [view1]

        # set_active_view
        vh.set_active_view(view2)
        await pilot.pause()
        assert vh.current_active_view() == view2
        assert list(vh.iter_visible_views()) == [view2]

        # previous_view
        assert vh.previous_view() == view1

        # focus_view
        vh.focus_view(view1)
        await pilot.pause()
        assert vh.current_active_view() == view1
        assert vh.previous_view() == view2
