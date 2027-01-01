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
