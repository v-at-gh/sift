from __future__ import annotations

import logging
from pathlib import Path

import pytest

from sift.logging_utils import TRACE
from sift.tui import SiftApp


class TraceListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=TRACE)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def trace_collector():
    logger = logging.getLogger("sift")
    old_level = logger.level
    logger.setLevel(TRACE)
    handler = TraceListHandler()
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)
    logger.setLevel(old_level)


async def test_tree_rebuild_and_expand_phases(
    sample_tree: Path, isolated_home: Path, trace_collector: TraceListHandler
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        # Focus tree view (press 1)
        await pilot.press("1")
        await pilot.pause()

        trace_collector.records.clear()

        # Expand current dir
        await pilot.press("enter")
        await pilot.pause()

        msgs = [r.getMessage() for r in trace_collector.records]
        assert any("PHASE BEGIN 'tree.rebuild'" in m for m in msgs)
        assert any("tree.rebuild.walk" in m for m in msgs)
        assert any("tree.rebuild.dir_queries" in m for m in msgs)


async def test_expand_all_and_collapse_all_phases(
    sample_tree: Path, isolated_home: Path, trace_collector: TraceListHandler
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        # Focus tree view (press 1)
        await pilot.press("1")
        await pilot.pause()

        trace_collector.records.clear()

        # Press L for expand_all
        await pilot.press("L")
        await pilot.pause()

        msgs = [r.getMessage() for r in trace_collector.records]
        assert any("PHASE BEGIN 'tree.expand_all'" in m for m in msgs)
        assert any("tree.expand_all.collect_dirs" in m for m in msgs)
        assert any("tree.expand_all.rebuild" in m for m in msgs)

        trace_collector.records.clear()

        # Press H for collapse_all
        await pilot.press("H")
        await pilot.pause()

        msgs2 = [r.getMessage() for r in trace_collector.records]
        assert any("PHASE BEGIN 'tree.collapse_all'" in m for m in msgs2)


async def test_tree_row_cap_enforced(
    sample_tree: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sift.tui.widgets import FileTreeView, file_tree

    monkeypatch.setattr(file_tree, "MAX_TREE_ROWS", 2)
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        tree = app.query_one(FileTreeView)
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("L")
        await pilot.pause()

        assert tree.row_count <= 2
        assert tree.hidden_count >= 0
