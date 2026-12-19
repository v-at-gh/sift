from __future__ import annotations

from pathlib import Path
import pytest
from textual.widgets import TabbedContent

from sift.engine import ScanOptions, SiftEngine
from sift.tui import SiftApp
from sift.tui.widgets import FileTableView, FileTreeView


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_refresh_only_active_view(engine: SiftEngine) -> None:
    app = SiftApp(roots=[engine.roots[0]])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()

        tree_view = app.query_one(FileTreeView)
        table_view = app.query_one(FileTableView)

        tree_refr_count = 0
        table_refr_count = 0

        orig_tree_rm = tree_view.refresh_markers
        orig_table_rm = table_view.refresh_markers

        def spy_tree_rm(eng):
            nonlocal tree_refr_count
            tree_refr_count += 1
            return orig_tree_rm(eng)

        def spy_table_rm(eng):
            nonlocal table_refr_count
            table_refr_count += 1
            return orig_table_rm(eng)

        tree_view.refresh_markers = spy_tree_rm
        table_view.refresh_markers = spy_table_rm

        # Tree tab is active initially
        assert app.query_one("#views", TabbedContent).active == "tree-tab"

        # Toggle current file
        tree_view.move_cursor(row=0, column=0)
        await pilot.press("x")
        await pilot.pause()

        # Tree (active) should be refreshed; Table (inactive) should NOT be refreshed (marked dirty instead)
        assert tree_refr_count == 1
        assert table_refr_count == 0

        # Now switch to table tab
        app.query_one("#views", TabbedContent).active = "table-tab"
        await pilot.pause()

        # Table should now reflect selection and rebuild via _handle_tab_activated
        assert table_view.row_count > 0


async def test_refresh_markers_uses_batch_update(engine: SiftEngine) -> None:
    app = SiftApp(roots=[engine.roots[0]])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()

        tree_view = app.query_one(FileTreeView)
        table_view = app.query_one(FileTableView)

        scope_enter_count = 0
        orig_update_scope = table_view._update_scope

        class DummyContext:
            def __enter__(self):
                nonlocal scope_enter_count
                scope_enter_count += 1
                return self
            def __exit__(self, exc_type, exc_val, exc_tb):
                pass

        def spy_update_scope():
            return DummyContext()

        table_view._update_scope = spy_update_scope
        tree_view._update_scope = spy_update_scope

        table_view.refresh_markers(app.engine)
        assert scope_enter_count >= 1

        scope_enter_count = 0
        tree_view.refresh_markers(app.engine)
        assert scope_enter_count >= 1


async def test_dir_counts_recomputed_once_per_refresh(engine: SiftEngine) -> None:
    app = SiftApp(roots=[engine.roots[0]])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()

        tree_view = app.query_one(FileTreeView)
        # Expand all subdirs
        for root in engine.roots:
            subdirs, _ = engine.children_of(root)
            tree_view._expanded.add(root)
            for sd in subdirs:
                tree_view._expanded.add(sd)
        tree_view.rebuild(engine)
        await pilot.pause()

        rebuild_count = 0
        orig_rebuild_dir_counts = engine._rebuild_dir_counts

        def spy_rebuild_counts():
            nonlocal rebuild_count
            rebuild_count += 1
            return orig_rebuild_dir_counts()

        engine._rebuild_dir_counts = spy_rebuild_counts

        # Invalidate counts to force recompute on next access
        engine._invalidate_selection_counts()

        # Call refresh_markers which calls engine.dir_counts for directory rows
        tree_view.refresh_markers(engine)

        # Assert _rebuild_dir_counts was called exactly once despite multiple directory rows in tree
        assert rebuild_count == 1


async def test_update_scope_respects_disable_env(engine: SiftEngine, monkeypatch: pytest.MonkeyPatch) -> None:
    app = SiftApp(roots=[engine.roots[0]])
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree_view = app.query_one(FileTreeView)
        monkeypatch.setenv("SIFT_DISABLE_BATCH", "1")
        ctx = tree_view._update_scope()
        assert ctx.__enter__() is None
