"""Modal confirmation for replacing an existing dump file and settings."""

from __future__ import annotations

from pathlib import Path

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label

from ...engine import SiftEngine
from ..widgets.base import FileView


class OverwriteConfirmationScreen(ModalScreen[bool]):
    BINDINGS = [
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
            yield Label(
                "Output file already exists. Replace it?", id="overwrite-question"
            )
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

    BINDINGS = [("escape", "cancel", "Cancel")]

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

    BINDINGS = [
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
    .view-section { border: solid $panel; padding: 1; margin-bottom: 1; }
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
                            is_name = (key == "name")
                            vis_text = "🔒 Required" if is_name else ("Disable" if is_visible else "Enable")
                            with Horizontal(classes="column-row"):
                                yield Label(f"{label} ({key})", classes="col-label")
                                if not is_name:
                                    t_btn = Button(vis_text, compact=True)
                                    t_btn.action_type = "toggle"
                                    t_btn.view_id = view.id
                                    t_btn.column_key = key
                                    yield t_btn
                                else:
                                    yield Label("Always shown")
                                u_btn = Button("↑", compact=True)
                                u_btn.action_type = "up"
                                u_btn.view_id = view.id
                                u_btn.column_key = key
                                yield u_btn

                                d_btn = Button("↓", compact=True)
                                d_btn.action_type = "down"
                                d_btn.view_id = view.id
                                d_btn.column_key = key
                                yield d_btn

                        r_btn = Button("Reset to Defaults", compact=True, variant="warning")
                        r_btn.action_type = "reset"
                        r_btn.view_id = view.id
                        yield r_btn

            with Horizontal(id="settings-buttons"):
                apply_btn = Button("Apply", variant="primary", id="settings-apply")
                apply_btn.action_type = "apply"
                yield apply_btn

                cancel_btn = Button("Cancel", id="settings-cancel")
                cancel_btn.action_type = "cancel"
                yield cancel_btn

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn = event.button
        action_type = getattr(btn, "action_type", None)
        view_id = getattr(btn, "view_id", None)
        column_key = getattr(btn, "column_key", None)

        if action_type == "apply":
            self.dismiss(True)
        elif action_type == "cancel":
            self.action_cancel()
        elif action_type == "reset":
            view = next((v for v in self.file_views if v.id == view_id), None)
            if view and self.engine:
                default_spec = list(type(view).COLUMNS)
                view.set_columns(default_spec)
                view.rebuild(self.engine)
                self.recompose()
        elif action_type == "toggle":
            view = next((v for v in self.file_views if v.id == view_id), None)
            if view and self.engine and column_key:
                current_keys = [k for _, k, _ in view.columns_spec]
                if column_key in current_keys:
                    if column_key != "name" and len(current_keys) > 1:
                        current_keys.remove(column_key)
                else:
                    current_keys.append(column_key)
                default_map = {k: item for item in type(view).COLUMNS for k in [item[1]]}
                new_spec = [default_map[k] for k in current_keys if k in default_map]
                view.set_columns(new_spec)
                view.rebuild(self.engine)
                self.recompose()
        elif action_type in {"up", "down"}:
            is_up = (action_type == "up")
            view = next((v for v in self.file_views if v.id == view_id), None)
            if view and self.engine and column_key:
                current_keys = [k for _, k, _ in view.columns_spec]
                if column_key in current_keys:
                    idx = current_keys.index(column_key)
                    target_idx = idx - 1 if is_up else idx + 1
                    if 0 <= target_idx < len(current_keys):
                        current_keys[idx], current_keys[target_idx] = current_keys[target_idx], current_keys[idx]
                        default_map = {k: item for item in type(view).COLUMNS for k in [item[1]]}
                        new_spec = [default_map[k] for k in current_keys if k in default_map]
                        view.set_columns(new_spec)
                        view.rebuild(self.engine)
                        self.recompose()

    def action_cancel(self) -> None:
        for view in self.file_views:
            if view.id and view.id in self._snapshots and self.engine:
                view.set_columns(self._snapshots[view.id])
                view.rebuild(self.engine)
        self.dismiss(False)
