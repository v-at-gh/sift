from __future__ import annotations

from pathlib import Path
import pytest
from rich.text import Text
from textual.app import App, ComposeResult
from textual.coordinate import Coordinate
from textual.widgets.data_table import ColumnKey

from sift.engine import ScanOptions, SiftEngine
from sift.tui.widgets import FileTableView, FileTreeView, SelectedFilesView


class _TableHost(App):
    def __init__(self, engine: SiftEngine, view_cls) -> None:
        super().__init__()
        self.engine = engine
        self.view_cls = view_cls

    def compose(self) -> ComposeResult:
        yield self.view_cls(id="view")

    def on_mount(self) -> None:
        self.query_one(self.view_cls).rebuild(self.engine)


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_length_column_right_aligned(engine: SiftEngine) -> None:
    app = _TableHost(engine, FileTableView)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(FileTableView)
        cell = view.get_cell_at(Coordinate(0, 1))  # length column
        assert isinstance(cell, Text)
        assert cell.justify == "right"


async def test_modified_column_right_aligned(engine: SiftEngine) -> None:
    app = _TableHost(engine, FileTableView)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(FileTableView)
        cell = view.get_cell_at(Coordinate(0, 2))  # mtime column
        assert isinstance(cell, Text)
        assert cell.justify == "right"


async def test_name_column_left_aligned(engine: SiftEngine) -> None:
    app = _TableHost(engine, FileTableView)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(FileTableView)
        cell = view.get_cell_at(Coordinate(0, 0))  # name column
        assert isinstance(cell, Text)
        assert cell.justify in (None, "left")


async def test_columns_stable_on_tree_expand(engine: SiftEngine, sample_tree: Path) -> None:
    app = _TableHost(engine, FileTreeView)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(FileTreeView)
        length_col = view.columns[ColumnKey("length")]
        w_before = length_col.width

        # Expand a directory
        subdirs, _ = engine.children_of(sample_tree)
        if subdirs:
            view._expanded.add(subdirs[0])
            view.rebuild(engine)
            await pilot.pause()
            w_after = length_col.width
            assert w_before == w_after


async def test_name_column_flexes_on_resize(engine: SiftEngine) -> None:
    app = _TableHost(engine, FileTableView)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        view = app.query_one(FileTableView)
        name_col_w1 = view.columns[ColumnKey("name")].width

        await pilot.resize_terminal(120, 30)
        await pilot.pause()
        name_col_w2 = view.columns[ColumnKey("name")].width
        assert name_col_w2 > name_col_w1


async def test_selected_files_columns_aligned(engine: SiftEngine) -> None:
    app = _TableHost(engine, SelectedFilesView)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = app.query_one(SelectedFilesView)
        # Even if empty/placeholder, check columns exist
        assert ColumnKey("length") in view.columns
        assert ColumnKey("mtime") in view.columns
