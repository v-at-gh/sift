from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from textual.widgets import Input, OptionList

from sift.engine import ScanOptions, SiftEngine
from sift.tui import SiftApp
from sift.tui.screens import CommandPaletteScreen


@pytest.fixture
def engine(sample_tree: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_palette_opens_on_colon(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        await pilot.press("colon")
        await pilot.pause()

        assert isinstance(app.screen, CommandPaletteScreen)


async def test_palette_lists_actions(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        await pilot.press("colon")
        await pilot.pause()

        assert isinstance(app.screen, CommandPaletteScreen)
        options_widget = app.screen.query_one("#command-options", OptionList)
        assert options_widget.option_count > 0

        option_ids = [
            options_widget.get_option_at_index(i).id for i in range(options_widget.option_count)
        ]
        assert "toggle_current" in option_ids
        assert "quit_app" in option_ids
        assert "open_settings" in option_ids


async def test_palette_filters_by_prefix(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        await pilot.press("colon")
        await pilot.pause()

        assert isinstance(app.screen, CommandPaletteScreen)
        await pilot.press("t", "o", "g")
        await pilot.pause()

        options_widget = app.screen.query_one("#command-options", OptionList)
        option_ids = [
            options_widget.get_option_at_index(i).id for i in range(options_widget.option_count)
        ]
        assert len(option_ids) > 0
        assert "toggle_current" in option_ids


async def test_palette_enter_runs_action(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        mock_handler = MagicMock()
        app.action_open_settings = mock_handler  # type: ignore[method-assign]

        await pilot.press("colon")
        await pilot.pause()

        await pilot.press("o", "p", "e", "n", "_", "s")
        await pilot.pause()

        await pilot.press("enter")
        await pilot.pause()

        mock_handler.assert_called_once()


async def test_palette_escape_closes(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        await pilot.press("colon")
        await pilot.pause()

        assert isinstance(app.screen, CommandPaletteScreen)
        await pilot.press("escape")
        await pilot.pause()

        assert not isinstance(app.screen, CommandPaletteScreen)


async def test_palette_not_opened_in_input(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        view_filter = app.query_one("#view-filter", Input)
        view_filter.focus()
        await pilot.pause()

        await pilot.press("colon")
        await pilot.pause()

        assert not isinstance(app.screen, CommandPaletteScreen)
        assert ":" in view_filter.value


async def test_palette_navigation_keys(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        await pilot.press("colon")
        await pilot.pause()

        assert isinstance(app.screen, CommandPaletteScreen)
        options = app.screen.query_one("#command-options", OptionList)
        assert options.highlighted == 0

        await pilot.press("down")
        await pilot.pause()

        assert options.highlighted == 1

        await pilot.press("up")
        await pilot.pause()

        assert options.highlighted == 0
