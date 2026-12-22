from __future__ import annotations

from pathlib import Path
from typing import ClassVar

import pytest
from textual.app import App, ComposeResult

from sift.engine import ScanOptions, SiftEngine
from sift.tui import SiftApp
from sift.tui.widgets import FileView
from sift.tui.widgets.base import SiftDataTableView


class _CustomTestView(SiftDataTableView):
    COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = [
        ("Files", "name", None),
        ("Length", "length", 9),
    ]

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self.rebuild_called = False

    def rebuild(self, engine: SiftEngine) -> None:
        self.rebuild_called = True
        self._init_columns()
        self.add_row("test.py", "100 B", key="test-key")

    def refresh_markers(self, engine: SiftEngine) -> None:
        pass

    def current_file(self):
        return None

    def current_kind_and_item(self):
        return (None, None)


class _TestHost(App):
    def __init__(self, engine: SiftEngine) -> None:
        super().__init__()
        self.engine = engine
        self.file_views: list[FileView] = []

    def compose(self) -> ComposeResult:
        v = _CustomTestView(id="custom-view")
        self.file_views.append(v)
        yield v

    def on_mount(self) -> None:
        self.file_views[0].rebuild(self.engine)


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_base_current_key_empty(engine: SiftEngine) -> None:
    class _EmptyView(SiftDataTableView):
        COLUMNS: ClassVar[list[tuple[str, str, int | None]]] = [("Files", "name", None)]

        def rebuild(self, engine):
            pass

        def refresh_markers(self, engine):
            pass

        def current_file(self):
            return None

        def current_kind_and_item(self):
            return (None, None)

    class _HostEmpty(App):
        def compose(self) -> ComposeResult:
            yield _EmptyView(id="empty")

    app = _HostEmpty()
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(_EmptyView)
        assert view._current_key() is None


async def test_base_set_human_sizes(engine: SiftEngine) -> None:
    app = _TestHost(engine)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(_CustomTestView)
        view.set_human_sizes(True)
        assert view._human_sizes is True
        view.set_human_sizes(True)  # idempotent check


async def test_base_header_sort_helper(engine: SiftEngine) -> None:
    view = _CustomTestView(id="test")
    view._sort_column = "name"
    view._sort_reverse = False
    res1 = view._handle_sort_header("name", {"name", "length"}, {"length"})
    assert res1 is not None
    col, rev = res1
    assert col == "name"
    assert rev is True

    res2 = view._handle_sort_header("length", {"name", "length"}, {"length"})
    assert res2 is not None
    col2, rev2 = res2
    assert col2 == "length"
    assert rev2 is True


async def test_registry_iterates_all_views(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)
        # SiftApp composes tree, table, and selected views into file_views registry
        assert len(app.file_views) == 3
        for view in app.file_views:
            assert hasattr(view, "rebuild")
            assert hasattr(view, "refresh_markers")
