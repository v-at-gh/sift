from __future__ import annotations

from pathlib import Path

from textual.widgets import Checkbox, DataTable

from sift.tui import SiftApp
from sift.tui.screens import SettingsModalScreen
from sift.tui.screens.dialogs import ConfigViewerModalScreen, SettingButton
from sift.tui.widgets import ActionsPane, ExtensionsPane, FileTreeView


async def _wait_ready(pilot) -> None:
    for _ in range(20):
        await pilot.pause(0.05)


async def test_pane_bindings_and_comma_shortcuts_work(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        actions = app.query_one(ActionsPane)
        extensions = app.query_one(ExtensionsPane)

        await pilot.press("a")
        await pilot.pause()
        assert actions.is_hidden()
        await pilot.press("a")
        await pilot.pause()
        assert not actions.is_hidden()

        await pilot.press("e")
        await pilot.pause()
        assert extensions.is_hidden()
        await pilot.press("e")
        await pilot.pause()
        assert not extensions.is_hidden()

        assert app.engine is not None and app.engine.view is not None
        extension_table = extensions.query_one(DataTable)
        extension_table.focus()
        row_key, _ = extension_table.coordinate_to_cell_key(extension_table.cursor_coordinate)
        extension = getattr(row_key, "value", str(row_key)).removeprefix("ext:")
        was_enabled = app.engine.view.is_extension_enabled(extension)
        await pilot.press("X")
        await pilot.pause()
        assert app.engine.view.is_extension_enabled(extension) is not was_enabled
        await pilot.press("X")
        await pilot.pause()
        assert app.engine.view.is_extension_enabled(extension) is was_enabled

        await pilot.press("ctrl+comma")
        await pilot.pause()
        assert isinstance(app.screen, SettingsModalScreen)
        toggle_button = next(
            button for button in app.screen.query(SettingButton) if button.action_type == "toggle"
        )
        target_view = next(view for view in app.file_views if view.id == toggle_button.view_id)
        previous_spec = target_view.columns_spec
        await pilot.click(toggle_button, offset=(toggle_button.region.width // 2, 0))
        await pilot.pause()
        assert target_view.columns_spec != previous_spec
        await pilot.press("escape")
        await pilot.pause()

        await pilot.press("ctrl+shift+comma")
        await pilot.pause()
        assert isinstance(app.screen, ConfigViewerModalScreen)
        await pilot.press("escape")


async def test_checkbox_and_extension_row_clicks_take_effect(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        tree = app.query_one(FileTreeView)
        tree.focus()
        await pilot.press("x")
        await pilot.pause()

        checkbox = app.query_one("#remove-comments", Checkbox)
        assert not checkbox.disabled
        await pilot.click(checkbox)
        await pilot.pause()
        assert checkbox.value

        assert app.engine is not None and app.engine.view is not None
        extensions = app.query_one(ExtensionsPane)
        table = extensions.query_one(DataTable)
        row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
        extension = getattr(row_key, "value", str(row_key)).removeprefix("ext:")
        was_enabled = app.engine.view.is_extension_enabled(extension)

        await pilot.click(table)
        await pilot.pause()

        assert app.engine.view.is_extension_enabled(extension) is not was_enabled
