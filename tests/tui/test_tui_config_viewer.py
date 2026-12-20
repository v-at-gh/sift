from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Button, Input, TextArea

from sift.engine import ScanOptions, SiftEngine
from sift.tui import SiftApp
from sift.tui.screens import ConfigViewerModalScreen


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_config_viewer_opens(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        app.action_open_config_viewer()
        await pilot.pause()

        assert isinstance(app.screen, ConfigViewerModalScreen)


async def test_config_viewer_shows_effective_config(
    engine: SiftEngine,
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    siftrc = isolated_home / ".config" / "sift" / "siftrc.toml"
    siftrc.parent.mkdir(parents=True, exist_ok=True)
    siftrc.write_text(
        '[views.table]\ncolumns = ["name", "mtime"]\n',
        encoding="utf-8",
    )

    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = ConfigViewerModalScreen()
        app.push_screen(screen)
        await pilot.pause()

        textarea = screen.query_one(TextArea)
        content = textarea.text
        assert "mtime" in content
        assert "table" in content


async def test_config_viewer_shows_defaults_when_no_files(
    engine: SiftEngine,
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = ConfigViewerModalScreen()
        app.push_screen(screen)
        await pilot.pause()

        textarea = screen.query_one(TextArea)
        content = textarea.text
        assert len(content) > 0


async def test_config_viewer_read_only(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = ConfigViewerModalScreen()
        app.push_screen(screen)
        await pilot.pause()

        inputs = list(screen.query(Input))
        assert len(inputs) == 0

        textarea = screen.query_one(TextArea)
        assert textarea.read_only is True


async def test_config_viewer_close_actions(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = ConfigViewerModalScreen()
        app.push_screen(screen)
        await pilot.pause()

        close_btn = screen.query_one("#config-close", Button)
        await pilot.click(close_btn)
        await pilot.pause()
        assert app.screen != screen

        screen2 = ConfigViewerModalScreen()
        app.push_screen(screen2)
        await pilot.pause()
        screen2.action_close()
        await pilot.pause()
        assert app.screen != screen2
