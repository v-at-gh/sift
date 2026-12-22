from pathlib import Path

import pytest
from textual.widgets import Input, Label

from sift.tui import SiftApp
from sift.tui.widgets import PreviewPane, ViewHost
from tests.helpers import engine_of


@pytest.mark.asyncio
async def test_app_starts_and_renders(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # after scan finishes
        for _ in range(20):
            await pilot.pause(0.05)
        # all tabs reachable without exception
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("2")
        await pilot.pause()
        await pilot.press("j")  # cursor moves in table
        await pilot.pause()


async def test_app_renders_and_switches_tabs(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        assert app.engine is not None
        for key in ("1", "2", "3", "4"):  # tree / table / preview / log
            await pilot.press(key)
            await pilot.pause(0.05)


async def test_preview_follows_cursor(sample_tree: Path, isolated_home: Path) -> None:
    from sift.tui.widgets import PreviewPane

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("2")  # table tab
        await pilot.pause()
        await pilot.press("down")
        await pilot.pause()
        await pilot.press("o")  # open preview
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        assert preview.target is not None


async def test_preview_from_each_tab(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    """Opening preview from tree and table must not raise."""
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        view_host = app.query_one(ViewHost)
        preview = app.query_one(PreviewPane)

        # From tree tab
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("enter")  # expand root
        await pilot.pause()
        await pilot.press("down")  # move to a child
        await pilot.pause()
        await pilot.press("o")
        await pilot.pause()
        assert view_host.current_active_view() == preview
        # If child is a file, preview has content; if dir, target is None but no crash
        assert view_host.current_active_view() == preview

        # Back to tree, then table
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("2")
        await pilot.pause()
        await pilot.press("o")
        await pilot.pause()
        assert view_host.current_active_view() == preview
        assert preview.target is not None  # cursor is on a file in table


async def test_tree_highlight_does_not_crash(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    """Cursor movement in tree fires RowHighlighted -> CurrentFileChanged."""
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("enter")  # expand
        await pilot.pause()
        # Move down several times; each fires RowHighlighted
        for _ in range(3):
            await pilot.press("down")
            await pilot.pause()
        # No exception = pass. Preview may be on file or empty (dir).


async def test_tui_cli_include_filters_scan(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    """CLI --include narrows the scan itself, not just the visible set."""
    from sift.config import SiftConfig, apply_scan_cli_overrides
    from sift.tui.app import SiftApp

    cfg = SiftConfig()
    apply_scan_cli_overrides(cfg, include=["*.txt"], exclude=None, exclude_dirs=None)
    app = SiftApp([sample_tree], config=cfg)
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        assert app.engine is not None
        assert all(f.extension == ".txt" for f in app.engine.files)
        assert len(app.engine.files) >= 1


async def test_filter_events_update_matches_and_selection(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        selection_filter = app.query_one("#selection-filter", Input)
        selection_filter.value = "*.py"
        await pilot.pause(0.2)
        assert str(app.query_one("#match-count", Label).render()) == "Matches: 4"

        selection_filter.focus()
        await pilot.press("enter")
        assert len(engine_of(app).selected_files()) == 4


async def test_w_toggles_preview_wrap_when_focused(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    from sift.tui.widgets import PreviewPane

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")  # tree
        await pilot.pause()
        await pilot.press("enter")  # expand
        await pilot.pause()
        await pilot.press("down")  # to a file
        await pilot.pause()
        await pilot.press("o")  # open preview
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        assert preview.soft_wrap is False
        await pilot.press("w")
        await pilot.pause()
        assert preview.soft_wrap is True
        await pilot.press("w")
        await pilot.pause()
        assert preview.soft_wrap is False


async def test_dump_ignores_disabled_checkbox(
    sample_tree: Path,
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    """Regression: disabled-but-checked must not be passed to write_dump."""
    from textual.widgets import Checkbox

    from sift.tui.widgets import ActionsPane

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        pane = app.query_one(ActionsPane)
        # Check "compact JSON" with no JSON files selected → disabled
        cb = pane.query_one("#compact-json", Checkbox)
        # force it checked and disabled (simulating a selection swap)
        cb.value = True
        cb.disabled = True

        # Select a .py file and build dump
        engine_of(app).apply_selection("replace", "*.py")
        # Dump options should have compact_json_files=False
        opts = app._build_effective_dump_options()
        assert opts.compact_json_files is False


async def test_tree_l_key_expands_directory(sample_tree: Path, isolated_home: Path) -> None:
    from sift.tui.widgets import FileTreeView

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        tree = app.query_one(FileTreeView)
        assert tree.row_count == 1
        await pilot.press("l")
        await pilot.pause()
        assert tree.row_count > 1


async def test_tree_h_key_collapses_directory(sample_tree: Path, isolated_home: Path) -> None:
    from sift.tui.widgets import FileTreeView

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        tree = app.query_one(FileTreeView)
        await pilot.press("l")
        await pilot.pause()
        assert tree.row_count > 1
        await pilot.press("h")
        await pilot.pause()
        assert tree.row_count == 1


async def test_tree_h_on_file_jumps_to_parent(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        await pilot.press("down")
        await pilot.pause()
        await pilot.press("h")
        await pilot.pause()


async def test_tree_shift_h_collapses_all(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        await pilot.press("H")
        await pilot.pause()


async def test_tree_enter_on_dir_expands(sample_tree: Path, isolated_home: Path) -> None:
    from sift.tui.widgets import FileTreeView

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        tree = app.query_one(FileTreeView)
        assert tree.row_count == 1
        await pilot.press("enter")
        await pilot.pause()
        assert tree.row_count > 1


async def test_tree_j_k_move_cursor(sample_tree: Path, isolated_home: Path) -> None:
    from sift.tui.widgets import FileTreeView

    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        tree = app.query_one(FileTreeView)
        r0 = tree.cursor_row
        await pilot.press("j")
        await pilot.pause()
        assert tree.cursor_row == r0 + 1
        await pilot.press("k")
        await pilot.pause()
        assert tree.cursor_row == r0


async def test_selection_x_on_file_toggles(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("l")
        await pilot.pause()
        await pilot.press("down")
        await pilot.pause()
        await pilot.press("x")
        await pilot.pause()
        eng = engine_of(app)
        assert eng.selection is not None
        assert eng.selection.selected_count() == 1
        await pilot.press("x")
        await pilot.pause()
        assert eng.selection.selected_count() == 0


async def test_selection_filter_replace_applies(sample_tree: Path, isolated_home: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        eng = engine_of(app)
        assert eng.selection is not None
        eng.apply_selection("replace", "*.py")
        assert eng.selection.selected_count() > 0


async def test_dump_only_selected_files(
    sample_tree: Path, isolated_home: Path, tmp_path: Path
) -> None:
    app = SiftApp([sample_tree])
    output = tmp_path / "dump.txt"
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        eng = engine_of(app)
        eng.apply_selection("replace", "a.py")
        selected = list(eng.selected_files())
        app._on_dump_path(output, selected)
        for _ in range(40):
            if output.exists():
                break
            await pilot.pause(0.05)
        assert output.exists()
        content = output.read_text(encoding="utf-8")
        assert "a.py" in content or "print('a')" in content
        assert "b.py" not in content
