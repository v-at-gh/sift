from __future__ import annotations

from pathlib import Path

import pytest

from sift.tui import SiftApp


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
