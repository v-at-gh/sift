from __future__ import annotations

import logging
from pathlib import Path

from sift.tui import SiftApp
from sift.tui.screens.dialogs import DumpModalScreen, SettingButton
from sift.tui.widgets import FileTreeView


async def _wait_ready(pilot) -> None:
    for _ in range(20):
        await pilot.pause(0.05)


async def test_action_dispatch_emits_trace_with_focused_widget(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        app.query_one(FileTreeView).focus()
        trace_records.clear()

        await pilot.press("x")
        await pilot.pause()

        messages = [record.getMessage() for record in trace_records]
        assert any(
            "action.dispatch name=toggle_current focused=file-tree:FileTreeView" in message
            for message in messages
        )
        assert not any(message.startswith("key.unbound key=x") for message in messages)


async def test_button_press_emits_trace_for_app_and_modal_buttons(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        assert app.engine is not None
        app.engine.apply_selection("replace", "*.py")
        app._refresh_selection_labels()
        trace_records.clear()

        await pilot.click("#dump-btn")
        await pilot.pause()
        assert isinstance(app.screen, DumpModalScreen)
        await pilot.click("#dump-cancel")
        await pilot.pause()

        await pilot.press("ctrl+comma")
        await pilot.pause()
        toggle_button = next(
            button for button in app.screen.query(SettingButton) if button.action_type == "toggle"
        )
        await pilot.click(toggle_button, offset=(toggle_button.region.width // 2, 0))
        await pilot.pause()
        await pilot.click("#settings-cancel")
        await pilot.pause()

        messages = [record.getMessage() for record in trace_records]
        assert any("button.pressed id=dump-btn class=Button" in message for message in messages)
        assert any("button.pressed id=dump-cancel class=Button" in message for message in messages)
        assert any(
            "button.pressed id=settings-cancel class=SettingButton" in message
            for message in messages
        )
        assert any("button.pressed id=- class=SettingButton" in message for message in messages)


async def test_unbound_key_emits_trace(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        app.query_one(FileTreeView).focus()
        trace_records.clear()

        await pilot.press("?")
        await pilot.pause()

        messages = [record.getMessage() for record in trace_records]
        assert any(message.startswith("key.unbound key=") for message in messages)


async def test_control_trace_is_disabled_at_debug_level(
    sample_tree: Path,
    isolated_home: Path,
    trace_records: list[logging.LogRecord],
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(120, 40)) as pilot:
        await _wait_ready(pilot)
        logging.getLogger("sift").setLevel(logging.DEBUG)
        trace_records.clear()

        await pilot.press("x")
        await pilot.pause()
        await pilot.click("#dump-btn")
        await pilot.pause()

        messages = [record.getMessage() for record in trace_records]
        assert not any(
            message.startswith(("action.dispatch", "button.pressed", "key.unbound"))
            for message in messages
        )
