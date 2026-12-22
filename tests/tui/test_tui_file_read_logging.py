from __future__ import annotations

import logging
from pathlib import Path

import pytest

from sift.core import SourceFile
from sift.logging_utils import TRACE
from sift.tui import SiftApp
from sift.tui.format import MAX_PREVIEW_SIZE
from sift.tui.widgets import PreviewPane


class TraceListHandler(logging.Handler):
    """Collector handler for capturing TRACE/DEBUG log records in tests."""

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


async def test_preview_load_emits_trace_records(
    tmp_path: Path, trace_collector: TraceListHandler
) -> None:
    f_path = tmp_path / "sample.py"
    f_path.write_text("print('hello')", encoding="utf-8")
    src = SourceFile(
        path=f_path, root=tmp_path, relative_path="sample.py", size=f_path.stat().st_size
    )

    pane = PreviewPane()
    pane.load(src)

    msgs = [r.getMessage() for r in trace_collector.records]
    assert any("PHASE BEGIN 'preview.load'" in m for m in msgs)
    assert any("PHASE BEGIN 'preview.is_binary'" in m for m in msgs)
    assert any("PHASE BEGIN 'preview.read_text'" in m for m in msgs)
    assert any("outcome=loaded" in m for m in msgs)


async def test_preview_load_binary_skips_read(
    tmp_path: Path, trace_collector: TraceListHandler
) -> None:
    f_path = tmp_path / "data.bin"
    f_path.write_bytes(b"\x00\x01\x02\x03binary")
    src = SourceFile(
        path=f_path, root=tmp_path, relative_path="data.bin", size=f_path.stat().st_size
    )

    pane = PreviewPane()
    pane.load(src)

    msgs = [r.getMessage() for r in trace_collector.records]
    assert any("outcome=skipped-binary" in m for m in msgs)
    assert not any("preview.read_text" in m for m in msgs)


async def test_preview_load_oversize_skips(
    tmp_path: Path, trace_collector: TraceListHandler
) -> None:
    f_path = tmp_path / "huge.txt"
    f_path.write_text("x", encoding="utf-8")
    # Simulate size larger than MAX_PREVIEW_SIZE
    src = SourceFile(
        path=f_path, root=tmp_path, relative_path="huge.txt", size=MAX_PREVIEW_SIZE + 100
    )

    pane = PreviewPane()
    pane.load(src)

    msgs = [r.getMessage() for r in trace_collector.records]
    assert any("outcome=skipped-size" in m for m in msgs)
    assert not any("preview.read_text" in m for m in msgs)


async def test_preview_load_error_outcome(
    tmp_path: Path, trace_collector: TraceListHandler
) -> None:
    f_path = tmp_path / "nonexistent.txt"
    src = SourceFile(path=f_path, root=tmp_path, relative_path="nonexistent.txt", size=10)

    pane = PreviewPane()
    pane.load(src)

    msgs = [r.getMessage() for r in trace_collector.records]
    assert any("outcome=error" in m for m in msgs)


async def test_scroll_emits_read_events(
    sample_tree: Path, isolated_home: Path, trace_collector: TraceListHandler
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        # Move to tree, expand, and scroll
        await pilot.press("1")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        trace_collector.records.clear()

        # Press j 3 times
        for _ in range(3):
            await pilot.press("j")
            await pilot.pause(0.05)

        msgs = [r.getMessage() for r in trace_collector.records]
        cfc_count = sum(1 for m in msgs if "PHASE BEGIN 'current_file_changed'" in m)
        load_count = sum(1 for m in msgs if "PHASE BEGIN 'preview.load'" in m)

        assert cfc_count > 0
        assert load_count == cfc_count
