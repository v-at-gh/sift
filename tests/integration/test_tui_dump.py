from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Checkbox

from sift.markers import iter_dump_files
from sift.tui import SiftApp
from sift.tui.widgets import ActionsPane


@pytest.mark.asyncio
async def test_tui_writes_selected_files(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    app = SiftApp([sample_tree])
    output = tmp_path / "selected.sift.txt"

    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        assert app.engine is not None
        app.engine.apply_selection("replace", "*.py")
        selected = list(app.engine.selected_files())
        app._on_dump_path(output, selected)

        for _ in range(40):
            if output.exists():
                break
            await pilot.pause(0.05)

        assert output.exists()
        text = output.read_text(encoding="utf-8")
        assert "print('a')" in text
        assert "print('d')" in text


@pytest.mark.asyncio
async def test_tui_mixed_selection_applies_each_operation_to_supported_files(
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "sample.py").write_text(
        '"""module docs"""\n# remove me\nvalue = 1\n', encoding="utf-8"
    )
    (root / "sample.json").write_text(
        '{\n  "key": "keep  spaces"\n}\n', encoding="utf-8"
    )
    (root / "sample.txt").write_text("  plain text\n", encoding="utf-8")
    app = SiftApp([root])
    output = tmp_path / "mixed.sift.txt"

    async with app.run_test(size=(120, 40)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        assert app.engine is not None
        app.engine.apply_selection("replace", "*")
        app._refresh_selection_labels()
        pane = app.query_one(ActionsPane)
        operation_ids = (
            "#remove-comments",
            "#remove-docs",
            "#compact-json",
        )
        for checkbox_id in operation_ids:
            checkbox = pane.query_one(checkbox_id, Checkbox)
            assert checkbox.disabled is False
            checkbox.value = True
        assert pane.query_one("#remove-comments", Checkbox).label == "Comments (1/3)"
        assert pane.query_one("#compact-json", Checkbox).label == "JSON (1/3)"

        selected = list(app.engine.selected_files())
        app._on_dump_path(output, selected)
        for _ in range(40):
            if output.exists():
                break
            await pilot.pause(0.05)

        dumped = dict(iter_dump_files(output.read_text(encoding="utf-8")))
        assert "module docs" not in dumped["sample.py"]
        assert "remove me" not in dumped["sample.py"]
        assert '{"key":"keep  spaces"}' in dumped["sample.json"]
        assert dumped["sample.txt"] == "  plain text\n"
