from __future__ import annotations

from pathlib import Path

from sift.config import SiftConfig, UiConfig
from sift.tui import SiftApp


async def test_app_applies_theme(sample_tree: Path) -> None:
    config = SiftConfig(ui=UiConfig(theme="textual-light"))
    app = SiftApp([sample_tree], config=config)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.theme == "textual-light"


async def test_theme_actions(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        app.action_theme_light()
        await pilot.pause()
        assert app.theme == "textual-light"
        app.action_theme_dark()
        await pilot.pause()
        assert app.theme == "textual-dark"
