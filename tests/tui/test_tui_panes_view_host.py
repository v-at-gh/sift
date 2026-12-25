from __future__ import annotations

import pytest
from textual.app import App, ComposeResult
from textual.widget import Widget
from textual.widgets import Input, Static

from sift.tui.widgets.view_host import PanesViewHost, ViewHost


class _HostApp(App):
    def __init__(self, host: PanesViewHost) -> None:
        super().__init__()
        self.host = host
        self.activated: list[Widget] = []

    def compose(self) -> ComposeResult:
        yield Input(id="filter-input")
        yield self.host

    def on_view_host_view_activated(self, msg: ViewHost.ViewActivated) -> None:
        self.activated.append(msg.view)


def test_panes_view_host_iter_visible_empty() -> None:
    host = PanesViewHost(view_specs=[])
    assert list(host.iter_visible_views()) == []
    assert host.current_active_view() is None


def test_panes_view_host_iter_visible_n() -> None:
    w1 = Static("View 1", id="v1")
    w2 = Static("View 2", id="v2")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
            ("v2", "View 2", w2),
        ]
    )
    views = list(host.iter_visible_views())
    assert views == [w1, w2]


@pytest.mark.asyncio
async def test_panes_view_host_focus_view() -> None:
    w1 = Static("View 1", id="v1")
    w2 = Static("View 2", id="v2")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
            ("v2", "View 2", w2),
        ]
    )
    app = _HostApp(host)
    async with app.run_test() as pilot:
        await pilot.pause()
        host.focus_view(w2)
        assert host.current_active_view() == w2


@pytest.mark.asyncio
async def test_panes_view_host_previous_view() -> None:
    w1 = Static("View 1", id="v1")
    w2 = Static("View 2", id="v2")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
            ("v2", "View 2", w2),
        ]
    )
    app = _HostApp(host)
    async with app.run_test() as pilot:
        await pilot.pause()
        host.focus_view(w1)
        host.focus_view(w2)
        assert host.previous_view() == w1


def test_panes_view_host_initial_no_active() -> None:
    w1 = Static("View 1", id="v1")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
        ]
    )
    assert host.current_active_view() == w1


@pytest.mark.asyncio
async def test_panes_view_host_view_activated_message() -> None:
    w1 = Static("View 1", id="v1")
    w2 = Static("View 2", id="v2")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
            ("v2", "View 2", w2),
        ]
    )
    app = _HostApp(host)
    async with app.run_test() as pilot:
        await pilot.pause()
        host.focus_view(w2)
        await pilot.pause()
        assert w2 in app.activated


@pytest.mark.asyncio
async def test_panes_view_host_focus_sticky_in_input() -> None:
    w1 = Static("View 1", id="v1")
    w2 = Static("View 2", id="v2")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
            ("v2", "View 2", w2),
        ]
    )
    app = _HostApp(host)
    async with app.run_test() as pilot:
        await pilot.pause()
        host.focus_view(w1)
        assert host.current_active_view() == w1

        app.query_one("#filter-input", Input).focus()
        await pilot.pause()

        assert host.current_active_view() == w1


@pytest.mark.asyncio
async def test_panes_view_host_edge_one_pane() -> None:
    w1 = Static("View 1", id="v1")
    host = PanesViewHost(
        view_specs=[
            ("v1", "View 1", w1),
        ]
    )
    app = _HostApp(host)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert list(host.iter_visible_views()) == [w1]
        assert host.current_active_view() == w1
