from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import RichLog, Static

from sift.config import LayoutConfig, SiftConfig
from sift.tui.app import SiftApp
from sift.tui.screens import LogModalScreen
from sift.tui.widgets import LogPane, ViewHost


@pytest.mark.asyncio
async def test_log_buffer_accumulates_from_log_message(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        app._log_message("test message", "info")
        assert len(app._log_messages) > 0
        msgs = [m.message for m in app._log_messages]
        assert "test message" in msgs


@pytest.mark.asyncio
async def test_log_message_reaches_logpane_in_tabs_mode(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        app._log_message("custom info message", "info")
        await pilot.press("5")
        await pilot.pause()
        log_pane = app.query_one(LogPane)
        lines_str = " ".join(str(line) for line in log_pane.lines)
        assert "custom info message" in lines_str


@pytest.mark.asyncio
async def test_log_modal_opens_in_panes_mode(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()
        assert isinstance(app.screen, LogModalScreen)


@pytest.mark.asyncio
async def test_log_modal_shows_buffer_content(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        app._log_message("hello panes log", "warn")
        await pilot.press("5")
        await pilot.pause()
        assert isinstance(app.screen, LogModalScreen)
        rich_log = app.screen.query_one("#log-modal-content", RichLog)
        assert any("hello panes log" in str(line) for line in rich_log.lines)


@pytest.mark.asyncio
async def test_log_modal_escape_closes(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()
        assert isinstance(app.screen, LogModalScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, LogModalScreen)


@pytest.mark.asyncio
async def test_log_modal_empty_state(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        app._log_messages.clear()
        await pilot.press("5")
        await pilot.pause()
        assert isinstance(app.screen, LogModalScreen)
        assert app.screen.query_one("#log-modal-empty", Static) is not None


@pytest.mark.asyncio
async def test_log_buffer_persists_across_modal_open_close(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        app._log_message("first message", "info")
        await pilot.press("5")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()

        app._log_message("second message", "error")
        await pilot.press("5")
        await pilot.pause()

        rich_log = app.screen.query_one("#log-modal-content", RichLog)
        lines_str = " ".join(str(line) for line in rich_log.lines)
        assert "first message" in lines_str
        assert "second message" in lines_str


@pytest.mark.asyncio
async def test_tabs_mode_still_switches_to_log_tab(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()
        assert not isinstance(app.screen, LogModalScreen)
        assert app.query_one(ViewHost).current_active_view() == app.query_one(LogPane)
