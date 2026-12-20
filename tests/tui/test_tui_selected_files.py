from __future__ import annotations

from pathlib import Path
import pytest

from sift.engine import SiftEngine
from sift.tui import SiftApp
from sift.tui.widgets import SelectedFilesView, PreviewPane


async def _wait_for_scan(app: SiftApp, pilot) -> None:
    for _ in range(40):
        await pilot.pause(0.05)
        if app.engine and app.engine.files:
            break


async def test_selected_files_view_populates_on_selection(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await _wait_for_scan(app, pilot)

        print("APP ENGINE ID:", id(app.engine), "SELECTION ID:", id(app.engine.selection))
        files = app.engine.files[:2]
        app.engine.set_files_selected(files, True)
        print("SELECTED IN APP.ENGINE:", app.engine.selection.selected)

        app.action_show_selected()
        await pilot.pause()

        view = app.query_one(SelectedFilesView)
        assert view.row_count == 2
        assert view._is_placeholder is False
