from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import TabbedContent

from sift.config import LayoutConfig, SiftConfig
from sift.tui.app import SiftApp
from sift.tui.widgets import (
    FileTableView,
    FileTreeView,
    PanesViewHost,
    PreviewPane,
    TabbedViewHost,
)


@pytest.mark.asyncio
async def test_panes_focus_visual_active(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        tree.focus()
        await pilot.pause()
        assert "focus-within" in tree.pseudo_classes
        assert "focus-within" not in preview.pseudo_classes


@pytest.mark.asyncio
async def test_panes_focus_visual_changes_on_focus(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        preview.focus()
        await pilot.pause()
        assert "focus-within" in preview.pseudo_classes
        assert "focus-within" not in tree.pseudo_classes


@pytest.mark.asyncio
async def test_panes_number_key_1_focuses_first_pane(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(PanesViewHost)
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        host.set_active_view(preview)
        await pilot.pause()
        assert host.current_active_view() == preview
        await pilot.press("1")
        await pilot.pause()
        assert host.current_active_view() == tree


@pytest.mark.asyncio
async def test_panes_number_key_2_focuses_second_pane(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(PanesViewHost)
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        host.set_active_view(tree)
        await pilot.pause()
        assert host.current_active_view() == tree
        await pilot.press("2")
        await pilot.pause()
        assert host.current_active_view() == preview


@pytest.mark.asyncio
async def test_panes_number_key_4_noop(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(PanesViewHost)
        tree = app.query_one("#file-tree", FileTreeView)
        host.set_active_view(tree)
        await pilot.pause()
        await pilot.press("4")
        await pilot.pause()
        assert host.current_active_view() == tree


@pytest.mark.asyncio
async def test_panes_ctrl_tab_cycles(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(PanesViewHost)
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        host.set_active_view(tree)
        await pilot.pause()
        await pilot.press("ctrl+tab")
        await pilot.pause()
        assert host.current_active_view() == preview
        await pilot.press("ctrl+tab")
        await pilot.pause()
        assert host.current_active_view() == tree


@pytest.mark.asyncio
async def test_panes_h_in_preview_no_crash(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one("#preview-view", PreviewPane)
        preview.focus()
        await pilot.pause()
        await pilot.press("h")
        await pilot.pause()
        assert app.focused == preview


@pytest.mark.asyncio
async def test_tabs_mode_unchanged(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        await pilot.pause()
        host = app.query_one(TabbedViewHost)
        tree = app.query_one("#file-tree", FileTreeView)
        table = app.query_one("#file-table", FileTableView)
        preview = app.query_one("#preview-view", PreviewPane)

        await pilot.press("1")
        await pilot.pause()
        assert host.current_active_view() == tree

        await pilot.press("2")
        await pilot.pause()
        assert host.current_active_view() == table

        await pilot.press("4")
        await pilot.pause()
        assert host.current_active_view() == preview

        # TabbedContent handles tabs; PanesViewHost CSS rules do not apply
        assert app.query_one(TabbedContent).active == "preview-tab"
