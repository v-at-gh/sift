from __future__ import annotations

from pathlib import Path

import pytest
from textual.css.query import NoMatches

from sift.config import LayoutConfig, SiftConfig
from sift.tui.app import SiftApp
from sift.tui.widgets import (
    FileTreeView,
    PanesViewHost,
    PreviewPane,
    TabbedViewHost,
)


@pytest.mark.asyncio
async def test_app_mounts_tabbed_host_by_default(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one(TabbedViewHost) is not None
        with pytest.raises(NoMatches):
            app.query_one(PanesViewHost)


@pytest.mark.asyncio
async def test_app_mounts_panes_host_when_configured(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one(PanesViewHost) is not None
        with pytest.raises(NoMatches):
            app.query_one(TabbedViewHost)


@pytest.mark.asyncio
async def test_panes_mode_mounts_tree_and_preview(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one("#file-tree", FileTreeView) is not None
        assert app.query_one("#preview-view", PreviewPane) is not None


@pytest.mark.asyncio
async def test_panes_mode_table_not_mounted(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        with pytest.raises(NoMatches):
            app.query_one("#file-table")


@pytest.mark.asyncio
async def test_panes_mode_horizontal_layout(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree")
        preview = app.query_one("#preview-view")
        assert tree.region.y == preview.region.y
        assert tree.region.x != preview.region.x


@pytest.mark.asyncio
async def test_action_show_table_in_panes_mode_no_crash(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("2")
        await pilot.pause()
        assert app.query_one(PanesViewHost).current_active_view() is not None


@pytest.mark.asyncio
async def test_action_show_log_in_panes_mode_no_crash(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()
        assert app.query_one(PanesViewHost).current_active_view() is not None


@pytest.mark.asyncio
async def test_action_next_view_in_panes_mode_cycles(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(PanesViewHost)
        tree = app.query_one("#file-tree")
        preview = app.query_one("#preview-view")
        host.set_active_view(tree)
        await pilot.pause()
        assert host.current_active_view() == tree
        await pilot.press("ctrl+tab")
        await pilot.pause()
        assert host.current_active_view() == preview
        await pilot.press("ctrl+tab")
        await pilot.pause()
        assert host.current_active_view() == tree
