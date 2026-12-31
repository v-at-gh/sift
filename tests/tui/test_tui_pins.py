from __future__ import annotations

from pathlib import Path

import pytest
from textual.coordinate import Coordinate
from textual.widgets import DataTable, Static
from textual.widgets import Input
from textual.widgets.data_table import ColumnKey

from sift.config import SiftConfig
from sift.tui.app import SiftApp
from sift.tui.screens import PinnedFilesModalScreen
from sift.tui.widgets import FileTableView, FileTreeView


async def _pin_first_file(app: SiftApp, pilot) -> FileTreeView:
    tree = app.query_one("#file-tree", FileTreeView)
    tree.focus()
    await pilot.pause()
    await pilot.press("enter")
    await pilot.pause()
    tree.move_cursor(row=1, column=0, animate=False, scroll=False)
    await pilot.pause()
    await pilot.press("p")
    await pilot.pause()
    assert len(app.pins.ordered()) == 1
    return tree


def _tree_name_cell(tree: FileTreeView, row: int) -> str:
    return str(tree.get_cell_at(Coordinate(row, 0)))


@pytest.mark.asyncio
async def test_p_key_pins_cursor_file_and_updates_marker(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()

        # Expand root
        await pilot.press("enter")
        await pilot.pause()

        # Move cursor to a file row
        tree.move_cursor(row=1, column=0, animate=False, scroll=False)
        await pilot.pause()

        assert len(app.pins.ordered()) == 0

        # Press 'p' to pin
        await pilot.press("p")
        await pilot.pause()

        assert len(app.pins.ordered()) == 1
        assert "Pinned:" in str(app.query_one("#status", Static).render())


@pytest.mark.asyncio
async def test_p_key_on_directory_noop(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()

        # Row 0 is root directory
        tree.move_cursor(row=0, column=0, animate=False, scroll=False)
        await pilot.pause()

        await pilot.press("p")
        await pilot.pause()

        assert len(app.pins.ordered()) == 0


@pytest.mark.asyncio
async def test_P_opens_pinned_modal(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("P")
        await pilot.pause()

        assert isinstance(app.screen, PinnedFilesModalScreen)


@pytest.mark.asyncio
async def test_pinned_modal_empty_and_listed(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()

        # Open pins modal when empty
        app.action_show_pins()
        await pilot.pause()
        assert isinstance(app.screen, PinnedFilesModalScreen)
        assert app.screen.query_one("#pins-modal-empty", Static) is not None
        await pilot.press("escape")
        await pilot.pause()

        # Pin a file
        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        tree.move_cursor(row=1, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("p")
        await pilot.pause()

        # Open pins modal again
        app.action_show_pins()
        await pilot.pause()
        assert isinstance(app.screen, PinnedFilesModalScreen)
        table = app.screen.query_one("#pins-table", DataTable)
        assert table.row_count == 1

        # Unpin via 'u' key in modal
        await pilot.press("u")
        await pilot.pause()
        # Modal dismisses when empty
        assert not isinstance(app.screen, PinnedFilesModalScreen)
        assert len(app.pins.ordered()) == 0


@pytest.mark.asyncio
async def test_pin_marker_uses_config(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    cfg = SiftConfig()
    cfg.ui.pin_marker = "★"
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        tree.move_cursor(row=1, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("p")
        await pilot.pause()

        # Check cell text contains '★'
        cell_content = tree.get_cell_at((1, 0))
        assert "★" in str(cell_content)


@pytest.mark.asyncio
async def test_pin_marker_persists_after_tree_expand(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)

        tree.move_cursor(row=0, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert tree.row_count == 1

        await pilot.press("enter")
        await pilot.pause()
        assert "⚑" in _tree_name_cell(tree, 1)


@pytest.mark.asyncio
async def test_pin_marker_persists_after_tree_collapse(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)

        tree.move_cursor(row=0, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert tree.row_count == 1

        await pilot.press("enter")
        await pilot.pause()
        assert "⚑" in _tree_name_cell(tree, 1)


@pytest.mark.asyncio
async def test_pin_marker_persists_after_filter_change(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)
        view_filter = app.query_one("#view-filter", Input)
        view_filter.value = "*.py"
        await pilot.pause(0.35)

        assert "⚑" in _tree_name_cell(tree, 1)


@pytest.mark.asyncio
async def test_pin_marker_persists_after_tab_switch(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)

        app.action_show_table()
        await pilot.pause()
        table = app.query_one("#file-table", FileTableView)
        assert "⚑" in str(table.get_cell_at((0, 0)))

        app.action_show_tree()
        await pilot.pause()
        assert "⚑" in _tree_name_cell(tree, 1)


@pytest.mark.asyncio
async def test_pin_marker_is_suffix(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)
        cell = _tree_name_cell(tree, 1)

        assert "○ " in cell
        assert cell.endswith("⚑")
        assert "○⚑" not in cell

        tree.move_cursor(row=1, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("p")
        await pilot.pause()
        assert "⚑" not in _tree_name_cell(tree, 1)


@pytest.mark.asyncio
async def test_pin_suffix_columns_stable(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = await _pin_first_file(app, pilot)
        length_width = tree.columns[ColumnKey("length")].width
        mtime_width = tree.columns[ColumnKey("mtime")].width

        tree.move_cursor(row=1, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("p")
        await pilot.pause()

        assert tree.columns[ColumnKey("length")].width == length_width
        assert tree.columns[ColumnKey("mtime")].width == mtime_width


@pytest.mark.asyncio
async def test_pin_marker_long_filename(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    long_name = f"{'x' * 200}.py"
    (sample_tree / long_name).write_text("print('long')\n", encoding="utf-8")
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        tree = app.query_one("#file-tree", FileTreeView)
        tree.focus()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        target_row = next(
            row for row in range(tree.row_count) if long_name in _tree_name_cell(tree, row)
        )
        tree.move_cursor(row=target_row, column=0, animate=False, scroll=False)
        await pilot.pause()
        await pilot.press("p")
        await pilot.pause()

        assert "⚑" in _tree_name_cell(tree, target_row)


@pytest.mark.asyncio
async def test_command_palette_has_pin_actions(
    isolated_home: Path,
    sample_tree: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        cmds = app._collect_commands()
        names = [c.name for c in cmds]
        assert "pin_file" in names
        assert "show_pins" in names
