from __future__ import annotations

import logging
from pathlib import Path

from textual.widgets import Input

from sift.tui import SiftApp
from tests.helpers import engine_of


async def _ready(pilot) -> None:
    await pilot.pause(0.6)


async def _set_input(pilot, widget: Input, value: str) -> None:
    widget.value = value
    await pilot.pause(0.01)


def _messages(records: list[logging.LogRecord]) -> list[str]:
    return [record.getMessage() for record in records]


def _count(messages: list[str], marker: str) -> int:
    return sum(marker in message for message in messages)


async def test_view_filter_commits_emit_debug_phases(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        await _set_input(pilot, app.query_one("#view-filter", Input), "*.py")
        await pilot.pause(0.35)

        messages = _messages(trace_records)
        for phase in (
            "view_filter.parse",
            "view_filter.invalidate_view",
            "view_filter.rebuild_caches.loop",
            "view_filter.rebuild_caches.hierarchy",
            "view_filter.rebuild_caches.stats",
            "view_filter.rebuild_caches.counts",
            "view_filter.invalidate_views",
            "view_filter.active_rebuild",
            "view_filter.update_summary",
            "_commit_view_filter",
        ):
            assert _count(messages, f"PHASE BEGIN '{phase}'") == 1
        assert any(
            "'n_includes': 1" in message and "'n_excludes': 0" in message
            for message in messages
            if "PHASE END   'view_filter.parse'" in message
        )
        assert any("'caches': [" in message for message in messages if "invalidate_view" in message)


async def test_view_filter_debounce_trace_events(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        widget = app.query_one("#view-filter", Input)
        for value in ("a", "ab", "abc"):
            await _set_input(pilot, widget, value)
        await pilot.pause(0.35)

        messages = _messages(trace_records)
        assert _count(messages, "view_filter.debounce.schedule") == 3
        assert _count(messages, "view_filter.debounce.supersede") == 2
        assert _count(messages, "view_filter.debounce.fired") == 1


async def test_view_filter_single_commit_per_burst(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        widget = app.query_one("#view-filter", Input)
        for value in ("a", "ab", "abc", "abcd", "abcde"):
            await _set_input(pilot, widget, value)
        await pilot.pause(0.35)

        messages = _messages(trace_records)
        assert _count(messages, "view_filter.debounce.schedule") == 5
        assert _count(messages, "view_filter.debounce.supersede") == 4
        assert _count(messages, "PHASE BEGIN '_commit_view_filter'") == 1
        assert _count(messages, "view_filter.debounce.fired") == 1


async def test_view_filter_slow_typing_commits_each_change(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        widget = app.query_one("#view-filter", Input)
        for value in ("a", "ab", "abc"):
            await _set_input(pilot, widget, value)
            await pilot.pause(0.3)

        messages = _messages(trace_records)
        assert _count(messages, "view_filter.debounce.schedule") == 3
        assert _count(messages, "view_filter.debounce.supersede") == 0
        assert _count(messages, "view_filter.debounce.fired") == 3
        assert _count(messages, "PHASE BEGIN '_commit_view_filter'") == 3


async def test_view_filter_commit_contains_visible_counts(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        await _set_input(pilot, app.query_one("#view-filter", Input), "*.py")
        await pilot.pause(0.35)

        messages = _messages(trace_records)
        end = next(
            message for message in messages if "PHASE END   '_commit_view_filter'" in message
        )
        assert "'n_visible_before': 5" in end
        assert "'n_visible_after': 4" in end


async def test_view_filter_trace_only_when_enabled(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        logging.getLogger("sift").setLevel(logging.DEBUG)
        trace_records.clear()
        await _set_input(pilot, app.query_one("#view-filter", Input), "*.py")
        await pilot.pause(0.35)

        messages = _messages(trace_records)
        assert not any("view_filter.debounce.schedule" in message for message in messages)
        assert _count(messages, "PHASE BEGIN '_commit_view_filter'") == 1


async def test_view_filter_empty_expr_clears(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        widget = app.query_one("#view-filter", Input)
        await _set_input(pilot, widget, "*.py")
        await pilot.pause(0.35)
        assert len(engine_of(app).visible_files()) == 4

        trace_records.clear()
        await _set_input(pilot, widget, "")
        await pilot.pause(0.35)
        messages = _messages(trace_records)
        assert len(engine_of(app).visible_files()) == 5
        assert _count(messages, "PHASE BEGIN '_commit_view_filter'") == 1
        end = next(
            message for message in messages if "PHASE END   '_commit_view_filter'" in message
        )
        assert "'n_visible_before': 4" in end
        assert "'n_visible_after': 5" in end


async def test_selection_count_debounce_trace_events_and_commit(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _ready(pilot)
        trace_records.clear()
        widget = app.query_one("#selection-filter", Input)
        for value in ("s", "sr", "src"):
            await _set_input(pilot, widget, value)
        await pilot.pause(0.25)

        messages = _messages(trace_records)
        assert _count(messages, "selection_count.debounce.schedule") == 3
        assert _count(messages, "selection_count.debounce.supersede") == 2
        assert _count(messages, "selection_count.debounce.fired") == 1
        assert _count(messages, "PHASE BEGIN 'selection_count.commit'") == 1
        end = next(
            message for message in messages if "PHASE END   'selection_count.commit'" in message
        )
        assert "'n_matches': 0" in end
