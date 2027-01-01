from __future__ import annotations

from pathlib import Path

import pytest

from sift.config import SiftConfig
from sift.core import SourceFile
from sift.tui.app import SiftApp
from sift.tui.syntax import language_for_extension
from sift.tui.widgets import PreviewPane


def _sf(path: Path, size: int = 10) -> SourceFile:
    return SourceFile(
        path=path,
        root=path.parent,
        relative_path=path.name,
        size=size,
    )


def test_language_for_python_ext() -> None:
    assert language_for_extension(".py") == "python"
    assert language_for_extension(".pyi") == "python"
    assert language_for_extension(".pyw") == "python"


def test_language_for_json_yaml_toml() -> None:
    assert language_for_extension(".json") == "json"
    assert language_for_extension(".yaml") == "yaml"
    assert language_for_extension(".yml") == "yaml"
    assert language_for_extension(".toml") == "toml"


def test_language_for_unknown_ext() -> None:
    assert language_for_extension(".xyz") is None
    assert language_for_extension("") is None


@pytest.mark.asyncio
async def test_preview_language_set_on_load(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    py_file = tmp_path / "sample.py"
    py_file.write_text("def hello(): pass\n", encoding="utf-8")
    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(py_file, size=py_file.stat().st_size))
        await pilot.pause()
        assert preview.language == "python"


@pytest.mark.asyncio
async def test_preview_language_updates_on_file_change(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    py_file = tmp_path / "sample.py"
    py_file.write_text("def hello(): pass\n", encoding="utf-8")
    json_file = tmp_path / "data.json"
    json_file.write_text('{"key": "val"}\n', encoding="utf-8")

    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(py_file, size=py_file.stat().st_size))
        await pilot.pause()
        assert preview.language == "python"

        preview.load(_sf(json_file, size=json_file.stat().st_size))
        await pilot.pause()
        assert preview.language == "json"


@pytest.mark.asyncio
async def test_syntax_highlight_disabled_by_config(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    py_file = tmp_path / "sample.py"
    py_file.write_text("def hello(): pass\n", encoding="utf-8")

    cfg = SiftConfig()
    cfg.ui.syntax_highlight = False
    app = SiftApp([tmp_path], config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(py_file, size=py_file.stat().st_size))
        await pilot.pause()
        assert preview.language is None


@pytest.mark.asyncio
async def test_unknown_extension_plain_preview(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("plain text\n", encoding="utf-8")

    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(txt_file, size=txt_file.stat().st_size))
        await pilot.pause()
        assert preview.language is None


@pytest.mark.asyncio
async def test_toggle_highlight_command(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    py_file = tmp_path / "sample.py"
    py_file.write_text("def hello(): pass\n", encoding="utf-8")

    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(py_file, size=py_file.stat().st_size))
        await pilot.pause()
        assert preview.language == "python"

        # Toggle syntax highlighting off via action
        app.action_toggle_highlight()
        await pilot.pause()
        assert preview.language is None

        # Toggle back on
        app.action_toggle_highlight()
        await pilot.pause()
        assert preview.language == "python"


@pytest.mark.asyncio
async def test_binary_file_still_marked_not_highlighted(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    bin_file = tmp_path / "data.bin"
    bin_file.write_bytes(b"\x00\x01\x02\x03binary")

    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(bin_file, size=bin_file.stat().st_size))
        await pilot.pause()
        assert preview.language is None
        assert "Binary file" in preview.text


@pytest.mark.asyncio
async def test_large_file_does_not_crash(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    big_file = tmp_path / "big.py"
    big_file.write_text("x = 1\n" * 5000, encoding="utf-8")

    app = SiftApp([tmp_path])
    async with app.run_test() as pilot:
        await pilot.pause()
        preview = app.query_one(PreviewPane)
        preview.load(_sf(big_file, size=big_file.stat().st_size))
        await pilot.pause()
        assert preview.language == "python"
        assert len(preview.text) > 0
