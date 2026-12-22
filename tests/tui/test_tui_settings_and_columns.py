from __future__ import annotations

from pathlib import Path

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Button

from sift.config import load_config
from sift.engine import ScanOptions, SiftEngine
from sift.tui import SiftApp
from sift.tui.screens import SettingsModalScreen
from sift.tui.screens.dialogs import SettingButton
from sift.tui.widgets import FileTableView
from sift.tui.widgets.base import FileView, validate_column_spec


def test_validate_column_spec_valid() -> None:
    defaults = [("Files", "name", None), ("Length", "length", 15), ("Modified", "mtime", 17)]
    requested = ["name", "mtime"]
    spec = validate_column_spec(defaults, requested)
    assert len(spec) == 2
    assert spec[0][1] == "name"
    assert spec[1][1] == "mtime"


def test_validate_column_spec_missing_name_falls_back() -> None:
    defaults = [("Files", "name", None), ("Length", "length", 15)]
    requested = ["length"]
    spec = validate_column_spec(defaults, requested)
    assert spec == defaults


def test_validate_column_spec_unknown_key_falls_back() -> None:
    defaults = [("Files", "name", None), ("Length", "length", 15)]
    requested = ["name", "unknown_key"]
    spec = validate_column_spec(defaults, requested)
    assert spec == defaults


def test_config_views_parsing(tmp_path: Path) -> None:
    toml_path = tmp_path / ".sift.toml"
    toml_path.write_text(
        """
        [views.table]
        columns = ["name", "mtime", "length"]

        [views.tree]
        columns = ["name", "length"]
        """,
        encoding="utf-8",
    )
    cfg = load_config(cwd=tmp_path)
    assert "table" in cfg.views
    assert cfg.views["table"].columns == ["name", "mtime", "length"]
    assert cfg.views["tree"].columns == ["name", "length"]


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


async def test_set_columns_on_table(engine: SiftEngine) -> None:
    class _Host(App):
        def compose(self) -> ComposeResult:
            yield FileTableView(id="file-table")

        def on_mount(self) -> None:
            self.query_one(FileTableView).rebuild(engine)

    app = _Host()
    async with app.run_test() as pilot:
        await pilot.pause()
        table = app.query_one(FileTableView)
        default_spec = list(table.columns_spec)
        new_spec = [default_spec[0], default_spec[2]]  # name, mtime
        table.set_columns(new_spec)
        table.rebuild(engine)
        await pilot.pause()
        assert len(table.columns) == 2


async def test_settings_modal_screen_apply_cancel(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        table = app.query_one(FileTableView)
        original_spec = list(table.columns_spec)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        # Test cancel rollback
        screen.action_cancel()
        await pilot.pause()
        assert table.columns_spec == original_spec


async def test_settings_modal_button_clicks(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        # Find buttons on screen using action_type
        all_buttons = list(screen.query(SettingButton))
        toggle_btn = next(
            (b for b in all_buttons if getattr(b, "action_type", None) == "toggle"), None
        )
        assert toggle_btn is not None
        initial_label = str(toggle_btn.label)
        toggle_view_id = toggle_btn.view_id
        toggle_column_key = toggle_btn.column_key

        toggle_btn.focus()
        await pilot.press("enter")
        await pilot.pause()
        updated_toggle = next(
            button
            for button in screen.query(Button)
            if getattr(button, "action_type", None) == "toggle"
            and getattr(button, "view_id", None) == toggle_view_id
            and getattr(button, "column_key", None) == toggle_column_key
        )
        assert str(updated_toggle.label) != initial_label

        # Click Apply button on screen
        apply_btn = screen.query_one("#settings-apply", Button)
        await pilot.click(apply_btn)
        await pilot.pause()
        assert app.screen != screen


async def test_settings_modal_single_registration(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        call_count = 0
        original_handler = SettingsModalScreen.on_button_pressed

        async def _counting_handler(self_screen, event: Button.Pressed) -> None:
            nonlocal call_count
            call_count += 1
            await original_handler(self_screen, event)

        try:
            SettingsModalScreen.on_button_pressed = _counting_handler  # type: ignore[method-assign, assignment]
            screen = SettingsModalScreen(app.file_views, app.engine)
            app.push_screen(screen)
            await pilot.pause()

            apply_btn = screen.query_one("#settings-apply", Button)
            await pilot.click(apply_btn)
            await pilot.pause()

            assert call_count == 1
        finally:
            SettingsModalScreen.on_button_pressed = original_handler  # type: ignore[method-assign]


async def test_settings_buttons_visible_at_small_size(
    engine: SiftEngine, sample_tree: Path
) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(60, 20)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        apply_btn = screen.query_one("#settings-apply", Button)
        cancel_btn = screen.query_one("#settings-cancel", Button)
        screen_height = screen.size.height

        assert apply_btn.region.bottom <= screen_height
        assert cancel_btn.region.bottom <= screen_height


async def test_buttons_visible_at_minimum_size(engine: SiftEngine, sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    async with app.run_test(size=(50, 15)) as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        apply_btn = screen.query_one("#settings-apply", Button)
        cancel_btn = screen.query_one("#settings-cancel", Button)
        screen_height = screen.size.height

        assert apply_btn.region.bottom <= screen_height
        assert cancel_btn.region.bottom <= screen_height


async def test_settings_apply_persists(
    engine: SiftEngine, sample_tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        apply_btn = screen.query_one("#settings-apply", Button)
        await pilot.click(apply_btn)
        await pilot.pause()

        user_config = tmp_path / "config" / "sift" / "siftrc.toml"
        assert user_config.is_file()


async def test_settings_cancel_does_not_persist(
    engine: SiftEngine, sample_tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    app = SiftApp([sample_tree])
    async with app.run_test() as pilot:
        for _ in range(20):
            await pilot.pause(0.05)

        screen = SettingsModalScreen(app.file_views, app.engine)
        app.push_screen(screen)
        await pilot.pause()

        screen.action_cancel()
        await pilot.pause()

        user_config = tmp_path / "config" / "sift" / "siftrc.toml"
        assert not user_config.is_file()


def test_fileview_protocol_conformance(sample_tree: Path) -> None:
    app = SiftApp([sample_tree])
    for view in app.file_views:
        assert isinstance(view, FileView)


def test_setting_button_attributes() -> None:
    btn = SettingButton("Click")
    btn.action_type = "toggle"
    btn.view_id = "file-table"
    btn.column_key = "length"
    assert btn.action_type == "toggle"
    assert btn.view_id == "file-table"
    assert btn.column_key == "length"
