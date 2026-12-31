from __future__ import annotations

from pathlib import Path

import pytest

from sift.config import LayoutConfig, SiftConfig
from sift.tui.app import SiftApp
from sift.tui.widgets import FileTreeView, PreviewPane


@pytest.mark.asyncio
async def test_preview_stays_empty_on_empty_dir(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    app = SiftApp([empty_dir])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        assert preview.text == ""
        assert preview.target is None

        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()
        tree.move_cursor(row=0, column=0, animate=False, scroll=False)
        await pilot.pause()
        assert preview.text == ""
        assert preview.target is None


@pytest.mark.asyncio
async def test_preview_keeps_file_on_directory_cursor(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        tree.focus()
        await pilot.pause()

        await pilot.press("enter")
        await pilot.pause()

        # Find a file row
        file_row = None
        for r in range(tree.row_count):
            tree.move_cursor(row=r, column=0, animate=False, scroll=False)
            kind, _ = tree.current_kind_and_item()
            if kind == "file":
                file_row = r
                break

        assert file_row is not None
        tree.move_cursor(row=file_row, column=0, animate=False, scroll=False)
        await pilot.pause()

        assert preview.target is not None
        target_file = preview.target
        content = preview.text

        # Find a directory row
        dir_row = None
        for r in range(tree.row_count):
            tree.move_cursor(row=r, column=0, animate=False, scroll=False)
            _, item = tree.current_kind_and_item()
            if isinstance(item, Path) and item.is_dir():
                dir_row = r
                break

        assert dir_row is not None
        tree.move_cursor(row=dir_row, column=0, animate=False, scroll=False)
        await pilot.pause()

        # Preview should keep showing the previous file
        assert preview.target == target_file
        assert preview.text == content


@pytest.mark.asyncio
async def test_preview_updates_on_new_file(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig(layout=LayoutConfig(mode="panes"))
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        preview = app.query_one("#preview-view", PreviewPane)
        tree.focus()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        file_rows = []
        for r in range(tree.row_count):
            tree.move_cursor(row=r, column=0, animate=False, scroll=False)
            kind, _ = tree.current_kind_and_item()
            if kind == "file":
                file_rows.append(r)

        assert len(file_rows) >= 2
        tree.move_cursor(row=file_rows[0], column=0, animate=False, scroll=False)
        await pilot.pause()
        target_1 = preview.target

        tree.move_cursor(row=file_rows[1], column=0, animate=False, scroll=False)
        await pilot.pause()
        target_2 = preview.target

        assert target_1 != target_2
        assert preview.target is not None
