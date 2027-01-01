"""Modal confirmation for replacing an existing dump file and settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, ClassVar

import tomlkit
from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Input, Label, OptionList, RichLog, Static, TextArea
from textual.widgets.option_list import Option

from ...config import (
    SiftConfig,
    _find_project_config,
    _user_config_path,
    load_config,
    save_view_columns,
)
from ...engine import SiftEngine
from ...pins import PinnedFiles
from ..widgets import LogEntry
from ..widgets.base import FileView


class SettingButton(Button):
    action_type: str = ""
    view_id: str | None = None
    column_key: str | None = None


class OverwriteConfirmationScreen(ModalScreen[bool]):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancel", show=False),
        Binding("n", "cancel", "Cancel", show=False),
        Binding("y", "confirm", "Overwrite", show=False),
    ]
    CSS = """
    OverwriteConfirmationScreen {
        align: center middle;
        background: $background 65%;
    }
    #overwrite-dialog {
        width: 72; max-width: 90%; height: auto;
        border: round $warning; background: $surface; padding: 1 2;
    }
    #overwrite-question { height: auto; text-style: bold; }
    #overwrite-path { height: auto; margin-top: 1; text-wrap: wrap; }
    #overwrite-buttons { height: 3; margin-top: 1; align-horizontal: right; }
    #overwrite-buttons Button { margin-left: 1; }
    """

    def __init__(self, output_path: Path) -> None:
        super().__init__()
        self.output_path = output_path

    def compose(self) -> ComposeResult:
        with Vertical(id="overwrite-dialog"):
            yield Label("Output file already exists. Replace it?", id="overwrite-question")
            yield Label(str(self.output_path), id="overwrite-path")
            with Horizontal(id="overwrite-buttons"):
                yield Button("Overwrite", variant="error", id="overwrite-confirm")
                yield Button("Cancel", variant="primary", id="overwrite-cancel")

    def on_mount(self) -> None:
        # Explicit focus: ModalScreen does not always auto-focus, so y/n/escape
        # bindings silently fail without this.
        self.query_one("#overwrite-confirm", Button).focus()

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "overwrite-confirm")

    def action_cancel(self) -> None:
        self.dismiss(False)

    def action_confirm(self) -> None:
        self.dismiss(True)


class DumpModalScreen(ModalScreen[Path | None]):
    """Asks for output path and confirms write."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "cancel", "Cancel")
    ]

    CSS = """
    DumpModalScreen { align: center middle; background: $background 65%; }
    #dump-dialog {
        width: 72; max-width: 90%; height: auto;
        border: round $primary; background: $surface; padding: 1 2;
    }
    #dump-dialog Label { margin-top: 1; }
    #dump-dialog Input { margin-bottom: 1; }
    #dump-buttons { align-horizontal: right; height: 3; }
    """

    def __init__(self, default_path: str) -> None:
        super().__init__()
        self.default_path = default_path

    def compose(self) -> ComposeResult:
        with Vertical(id="dump-dialog"):
            yield Label("Output file path:")
            yield Input(value=self.default_path, id="dump-path-input")
            with Horizontal(id="dump-buttons"):
                yield Button("Save", variant="primary", id="dump-save")
                yield Button("Cancel", id="dump-cancel")

    def on_mount(self) -> None:
        self.query_one("#dump-path-input", Input).focus()

    @on(Button.Pressed)
    def on_button(self, event: Button.Pressed) -> None:
        if event.button.id == "dump-save":
            self._submit()
        else:
            self.dismiss(None)

    @on(Input.Submitted)
    def on_submit(self, event: Input.Submitted) -> None:
        self._submit()

    def _submit(self) -> None:
        path = self.query_one("#dump-path-input", Input).value.strip()
        if path:
            self.dismiss(Path(path).expanduser().absolute())

    def action_cancel(self) -> None:
        self.dismiss(None)


class SettingsModalScreen(ModalScreen[bool]):
    """Modal screen for configuring per-view visible columns and ordering."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "cancel", "Cancel"),
        ("ctrl+c", "cancel", "Cancel"),
    ]

    CSS = """
    SettingsModalScreen { align: center middle; background: $background 65%; }
    #settings-dialog {
        width: 78; max-width: 90%;
        height: 85%;
        max-height: 85%;
        border: round $primary;
        background: $surface;
        padding: 1 2;
        layout: vertical;
    }
    #settings-container {
        height: 1fr;
        overflow-y: auto;
    }
    #settings-buttons {
        height: 3;
        margin-top: 1;
        align: right middle;
    }
    #settings-buttons Button { margin-left: 1; }
    .view-section { height: auto; border: solid $panel; padding: 1; margin-bottom: 1; }
    .view-heading { text-style: bold; margin-bottom: 1; color: $accent; }
    .column-row { height: 3; align: left middle; margin-bottom: 0; }
    .col-label { width: 35; }
    """

    def __init__(self, file_views: list[FileView], engine: SiftEngine | None) -> None:
        super().__init__()
        self.file_views = file_views
        self.engine = engine
        self._snapshots = {v.id: list(v.columns_spec) for v in file_views if v.id}

    def compose(self) -> ComposeResult:
        with Vertical(id="settings-dialog"):
            yield Label("View Columns Settings", id="settings-title")
            with Vertical(id="settings-container"):
                for view in self.file_views:
                    view_name = (view.id or "").removeprefix("file-").capitalize()
                    with Vertical(classes="view-section", id=f"section-{view.id}"):
                        yield Label(f"View: {view_name}", classes="view-heading")
                        default_cols = type(view).COLUMNS
                        current_keys = {key for _, key, _ in view.columns_spec}
                        for label, key, width in default_cols:
                            is_visible = key in current_keys
                            is_name = key == "name"
                            vis_text = (
                                "🔒 Required"
                                if is_name
                                else ("Disable" if is_visible else "Enable")
                            )
                            with Horizontal(classes="column-row"):
                                yield Label(f"{label} ({key})", classes="col-label")
                                if not is_name:
                                    t_btn = SettingButton(vis_text, compact=True)
                                    t_btn.action_type = "toggle"
                                    t_btn.view_id = view.id
                                    t_btn.column_key = key
                                    yield t_btn
                                else:
                                    yield Label("Always shown")
                                u_btn = SettingButton("↑", compact=True)
                                u_btn.action_type = "up"
                                u_btn.view_id = view.id
                                u_btn.column_key = key
                                yield u_btn

                                d_btn = SettingButton("↓", compact=True)
                                d_btn.action_type = "down"
                                d_btn.view_id = view.id
                                d_btn.column_key = key
                                yield d_btn

                        r_btn = SettingButton("Reset to Defaults", compact=True, variant="warning")
                        r_btn.action_type = "reset"
                        r_btn.view_id = view.id
                        yield r_btn

            with Horizontal(id="settings-buttons"):
                apply_btn = SettingButton("Apply", variant="primary", id="settings-apply")
                apply_btn.action_type = "apply"
                yield apply_btn

                cancel_btn = SettingButton("Cancel", id="settings-cancel")
                cancel_btn.action_type = "cancel"
                yield cancel_btn

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button
        action_type = getattr(btn, "action_type", None)
        view_id = getattr(btn, "view_id", None)
        column_key = getattr(btn, "column_key", None)

        if action_type == "apply":
            views_dict = {}
            for view in self.file_views:
                if view.id:
                    view_key = view.id.removeprefix("file-")
                    cols = [key for _, key, _ in view.columns_spec]
                    views_dict[view_key] = cols
            try:
                written_path = save_view_columns(views_dict)
                self.app.notify(f"Settings saved to {written_path}", timeout=3)
                self.dismiss(True)
            except Exception as exc:  # noqa: BLE001 -- surface any settings-save failure in the modal
                self.app.notify(f"Failed to save settings: {exc}", severity="error", timeout=5)
        elif action_type == "cancel":
            self.action_cancel()
        elif action_type == "reset":
            target_view = next((v for v in self.file_views if v.id == view_id), None)
            if target_view and self.engine:
                default_spec = list(type(target_view).COLUMNS)
                target_view.set_columns(default_spec)
                target_view.rebuild(self.engine)
                await self.recompose()
        elif action_type == "toggle":
            target_view = next((v for v in self.file_views if v.id == view_id), None)
            if target_view and self.engine and column_key:
                current_keys = [k for _, k, _ in target_view.columns_spec]
                if column_key in current_keys:
                    if column_key != "name" and len(current_keys) > 1:
                        current_keys.remove(column_key)
                else:
                    current_keys.append(column_key)
                default_map = {k: item for item in type(target_view).COLUMNS for k in [item[1]]}
                new_spec = [default_map[k] for k in current_keys if k in default_map]
                target_view.set_columns(new_spec)
                target_view.rebuild(self.engine)
                await self.recompose()
        elif action_type in {"up", "down"}:
            is_up = action_type == "up"
            target_view = next((v for v in self.file_views if v.id == view_id), None)
            if target_view and self.engine and column_key:
                current_keys = [k for _, k, _ in target_view.columns_spec]
                if column_key in current_keys:
                    idx = current_keys.index(column_key)
                    target_idx = idx - 1 if is_up else idx + 1
                    if 0 <= target_idx < len(current_keys):
                        current_keys[idx], current_keys[target_idx] = (
                            current_keys[target_idx],
                            current_keys[idx],
                        )
                        default_map = {
                            k: item for item in type(target_view).COLUMNS for k in [item[1]]
                        }
                        new_spec = [default_map[k] for k in current_keys if k in default_map]
                        target_view.set_columns(new_spec)
                        target_view.rebuild(self.engine)
                        await self.recompose()

    def action_cancel(self) -> None:
        for view in self.file_views:
            if view.id and view.id in self._snapshots and self.engine:
                view.set_columns(self._snapshots[view.id])
                view.rebuild(self.engine)
        self.dismiss(False)


def _format_effective_config(cfg: SiftConfig) -> str:
    """Format SiftConfig dataclass into TOML string using tomlkit, omitting None values."""

    def _clean(val: Any) -> Any:
        if isinstance(val, Path):
            return str(val)
        if isinstance(val, dict):
            return {k: _clean(v) for k, v in val.items() if v is not None}
        if isinstance(val, list):
            return [_clean(v) for v in val if v is not None]
        return val

    d = _clean(asdict(cfg))
    doc = tomlkit.document()
    for k, v in d.items():
        if v is not None and (not isinstance(v, (dict, list)) or len(v) > 0):
            doc[k] = v
    return tomlkit.dumps(doc)


class ConfigViewerModalScreen(ModalScreen[None]):
    """Modal screen for viewing effective configuration (read-only)."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        ("escape", "close", "Close"),
        ("ctrl+c", "close", "Close"),
    ]

    CSS = """
    ConfigViewerModalScreen { align: center middle; background: $background 65%; }
    #config-viewer-dialog {
        width: 78; max-width: 90%;
        height: 85%;
        max-height: 85%;
        border: round $primary;
        background: $surface;
        padding: 1 2;
        layout: vertical;
    }
    #config-viewer-info {
        height: auto;
        margin-bottom: 1;
        color: $text-muted;
    }
    #config-viewer-container {
        height: 1fr;
        border: solid $panel;
        background: $surface-darken-1;
    }
    #config-viewer-buttons {
        height: 3;
        margin-top: 1;
        align: right middle;
    }
    """

    def __init__(self) -> None:
        super().__init__()

    def compose(self) -> ComposeResult:
        cfg = load_config()
        user_path = _user_config_path()
        proj_path = _find_project_config(Path.cwd().resolve())

        info_lines = []
        if user_path.is_file():
            info_lines.append(f"User config: {user_path} (exists)")
        else:
            info_lines.append(f"User config: {user_path} (not found)")

        if proj_path is not None:
            info_lines.append(f"Project config: {proj_path} (exists)")
        else:
            info_lines.append("Project config: none found (using defaults/user)")

        info_text = "\n".join(info_lines)
        formatted_toml = _format_effective_config(cfg)

        with Vertical(id="config-viewer-dialog"):
            yield Label("Effective Configuration", classes="view-heading")
            yield Label(info_text, id="config-viewer-info")
            with Vertical(id="config-viewer-container"):
                yield TextArea(
                    formatted_toml, id="config-text-area", read_only=True, show_line_numbers=True
                )
            with Horizontal(id="config-viewer-buttons"):
                yield Button("Close", variant="primary", id="config-close")

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "config-close":
            self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


@dataclass
class CommandInfo:
    name: str
    description: str = ""


class CommandPaletteScreen(ModalScreen[str | None]):
    """Modal screen for selecting and dispatching commands."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "cancel", "Cancel", show=False),
        Binding("down", "cursor_down", show=False),
        Binding("up", "cursor_up", show=False),
    ]

    CSS = """
    CommandPaletteScreen {
        align: center middle;
        background: $background 65%;
    }
    #command-palette-dialog {
        width: 72;
        max-width: 90%;
        height: 60%;
        max-height: 25;
        border: round $primary;
        background: $surface;
        padding: 1 2;
    }
    #command-palette-title {
        height: auto;
        text-style: bold;
        margin-bottom: 1;
    }
    #command-input {
        margin-bottom: 1;
    }
    #command-options {
        height: 1fr;
        border: solid $panel;
    }
    """

    def __init__(self, commands: list[CommandInfo]) -> None:
        super().__init__()
        self.commands = commands

    def compose(self) -> ComposeResult:
        with Vertical(id="command-palette-dialog"):
            yield Label("Command Palette", id="command-palette-title")
            yield Input(placeholder="Type a command...", id="command-input")
            yield OptionList(id="command-options")

    def on_mount(self) -> None:
        self.query_one("#command-input", Input).focus()
        self._populate_options(self.commands)

    def _populate_options(self, cmds: list[CommandInfo]) -> None:
        option_list = self.query_one("#command-options", OptionList)
        option_list.clear_options()
        options = []
        for cmd in cmds:
            prompt = f"{cmd.name:<24}  {cmd.description}" if cmd.description else cmd.name
            options.append(Option(prompt, id=cmd.name))
        option_list.add_options(options)
        if options:
            option_list.highlighted = 0

    @on(Input.Changed, "#command-input")
    def _filter(self, event: Input.Changed) -> None:
        query = event.value.strip().lower()
        if not query:
            filtered = self.commands
        else:
            filtered = [
                c
                for c in self.commands
                if c.name.lower().startswith(query)
                or (c.description and c.description.lower().startswith(query))
            ]
        self._populate_options(filtered)

    @on(OptionList.OptionSelected, "#command-options")
    def _selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_id:
            self.dismiss(event.option_id)
        elif event.option and event.option.id:
            self.dismiss(event.option.id)

    @on(Input.Submitted, "#command-input")
    def on_input_submitted(self, event: Input.Submitted) -> None:
        option_list = self.query_one("#command-options", OptionList)
        if option_list.highlighted is not None and option_list.option_count > 0:
            option = option_list.get_option_at_index(option_list.highlighted)
            self.dismiss(option.id)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_cursor_down(self) -> None:
        option_list = self.query_one("#command-options", OptionList)
        option_list.action_cursor_down()

    def action_cursor_up(self) -> None:
        option_list = self.query_one("#command-options", OptionList)
        option_list.action_cursor_up()


class PinnedFilesModalScreen(ModalScreen[None]):
    """Modal dialog listing pinned files with options to unpin."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "close", "Close"),
        Binding("u", "unpin_current", "Unpin"),
        Binding("delete", "unpin_current", "Unpin"),
        Binding("down", "cursor_down", show=False),
        Binding("up", "cursor_up", show=False),
    ]

    CSS = """
    PinnedFilesModalScreen {
        align: center middle;
        background: $background 65%;
    }
    #pins-modal-dialog {
        width: 80;
        max-width: 90%;
        height: 60%;
        max-height: 25;
        border: round $primary;
        background: $surface;
        padding: 1 2;
    }
    #pins-modal-title {
        height: auto;
        text-style: bold;
        margin-bottom: 1;
    }
    #pins-table {
        height: 1fr;
        border: solid $panel;
        margin-bottom: 1;
    }
    #pins-modal-empty {
        height: 1fr;
        content-align: center middle;
        text-style: italic;
        color: $text-muted;
        margin-bottom: 1;
    }
    #pins-modal-footer {
        height: auto;
        color: $text-muted;
    }
    """

    def __init__(self, pins: PinnedFiles, file_views: list[Any]) -> None:
        super().__init__()
        self.pins = pins
        self.file_views = file_views

    def compose(self) -> ComposeResult:
        with Vertical(id="pins-modal-dialog"):
            yield Label("Pinned Files", id="pins-modal-title")
            items = self.pins.ordered()
            if not items:
                yield Static("No pinned files.", id="pins-modal-empty")
            else:
                table: DataTable = DataTable(
                    id="pins-table", cursor_type="row", show_row_labels=False
                )
                table.add_column("#", key="order", width=4)
                table.add_column("Path", key="path", width=45)
                table.add_column("Size", key="size", width=12)
                table.add_column("State", key="state", width=15)
                yield table
            yield Static(
                "Press [b]u[/b] or [b]Delete[/b] to unpin · [b]Esc[/b] to close",
                id="pins-modal-footer",
            )

    def on_mount(self) -> None:
        self._populate_table()

    def _populate_table(self) -> None:
        try:
            table = self.query_one("#pins-table", DataTable)
        except Exception:  # noqa: BLE001
            return
        table.clear()
        items = self.pins.ordered()
        for idx, pf in enumerate(items, 1):
            state = "Snapshot OK" if pf.snapshot is not None else (pf.snapshot_error or "Error")
            table.add_row(
                str(idx),
                pf.display_path,
                str(pf.size),
                state,
                key=pf.identity,
            )

    def action_unpin_current(self) -> None:
        try:
            table = self.query_one("#pins-table", DataTable)
        except Exception:  # noqa: BLE001
            return
        if table.row_count == 0:
            return
        try:
            row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
            ident = str(row_key.value if hasattr(row_key, "value") else row_key)
        except Exception:  # noqa: BLE001
            return

        self.pins.unpin(ident)
        if hasattr(self.app, "_refresh_selection_labels"):
            self.app._refresh_selection_labels()

        items = self.pins.ordered()
        if not items:
            self.dismiss()
        else:
            self._populate_table()

    def action_close(self) -> None:
        self.dismiss()

    def action_cursor_down(self) -> None:
        try:
            table = self.query_one("#pins-table", DataTable)
            table.action_cursor_down()
        except Exception:  # noqa: BLE001, S110
            pass

    def action_cursor_up(self) -> None:
        try:
            table = self.query_one("#pins-table", DataTable)
            table.action_cursor_up()
        except Exception:  # noqa: BLE001, S110
            pass


class LogModalScreen(ModalScreen[None]):
    """Modal screen displaying session log entries in panes mode."""

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "close", "Close"),
        Binding("down", "cursor_down", show=False),
        Binding("up", "cursor_up", show=False),
    ]

    CSS = """
    LogModalScreen {
        align: center middle;
        background: $background 65%;
    }
    #log-modal-dialog {
        width: 90;
        max-width: 95%;
        height: 70%;
        max-height: 30;
        border: round $primary;
        background: $surface;
        padding: 1 2;
    }
    #log-modal-title {
        height: auto;
        text-style: bold;
        margin-bottom: 1;
    }
    #log-modal-content {
        height: 1fr;
        border: solid $panel;
        margin-bottom: 1;
    }
    #log-modal-empty {
        height: 1fr;
        content-align: center middle;
        text-style: italic;
        color: $text-muted;
        margin-bottom: 1;
    }
    #log-modal-footer {
        height: auto;
        color: $text-muted;
    }
    """

    def __init__(self, log_messages: list[LogEntry]) -> None:
        super().__init__()
        self.log_messages = list(log_messages)

    def compose(self) -> ComposeResult:
        with Vertical(id="log-modal-dialog"):
            yield Label("Session Log", id="log-modal-title")
            if not self.log_messages:
                yield Static("No log messages.", id="log-modal-empty")
            else:
                rich_log = RichLog(id="log-modal-content", markup=False, wrap=True)
                yield rich_log
            yield Static("Press [b]Esc[/b] to close", id="log-modal-footer")

    def on_mount(self) -> None:
        if not self.log_messages:
            return
        try:
            log_widget = self.query_one("#log-modal-content", RichLog)
        except Exception:  # noqa: BLE001
            return
        for entry in self.log_messages:
            style = {"info": "", "warn": "yellow", "error": "red bold"}.get(entry.level, "")
            ts_str = f"[{entry.timestamp}] " if entry.timestamp else ""
            log_widget.write(Text(f"{ts_str}{entry.message}", style=style))

    def action_close(self) -> None:
        self.dismiss(None)

    def action_cursor_down(self) -> None:
        try:
            log_widget = self.query_one("#log-modal-content", RichLog)
            log_widget.scroll_down(animate=False)
        except Exception:  # noqa: BLE001, S110
            pass

    def action_cursor_up(self) -> None:
        try:
            log_widget = self.query_one("#log-modal-content", RichLog)
            log_widget.scroll_up(animate=False)
        except Exception:  # noqa: BLE001, S110
            pass
