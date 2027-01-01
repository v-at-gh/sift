"""Keyboard and view-focus actions for :class:`SiftApp`."""

from __future__ import annotations

from contextlib import suppress
from typing import TYPE_CHECKING, Any

from textual.css.query import NoMatches
from textual.widgets import DataTable, Input

from .screens import CommandInfo, SettingsModalScreen
from .widgets import (
    ActionsPane,
    ExtensionsPane,
    FileTableView,
    FileTreeView,
    PanesViewHost,
    PreviewPane,
    ViewHost,
)

if TYPE_CHECKING:
    from textual.widget import Widget

    from ..config import SiftConfig
    from ..engine import SiftEngine
    from ..pins import PinnedFiles
    from .widgets import LogEntry
    from .widgets.base import FileView


class ActionsMixin:
    if TYPE_CHECKING:
        _config: SiftConfig
        engine: SiftEngine | None
        pins: PinnedFiles
        file_views: list[FileView]
        _human_sizes: bool
        _log_messages: list[LogEntry]
        focused: Widget | None

        def query_one(self, *args: Any, **kwargs: Any) -> Any: ...

        def call_after_refresh(self, *args: Any, **kwargs: Any) -> Any: ...

        def _refresh_selection_labels(self) -> None: ...

        def _toggle_extension(self, extension: str) -> None: ...

        def push_screen(self, *args: Any, **kwargs: Any) -> Any: ...

        def exit(self, *args: Any, **kwargs: Any) -> Any: ...

        def run_worker(self, *args: Any, **kwargs: Any) -> Any: ...

        def run_action(self, *args: Any, **kwargs: Any) -> Any: ...

        def notify(self, *args: Any, **kwargs: Any) -> Any: ...

        theme: str

    def action_toggle_help(self) -> None:
        pass

    def action_toggle_visibility(self) -> None:
        if isinstance(self.focused, Input):
            return
        ext = None
        focused_id = self.focused.id if self.focused else ""
        if focused_id == "extensions-table":
            ext = self.query_one(ExtensionsPane).current_extension()
        elif focused_id in {v.id for v in getattr(self, "file_views", [])}:
            target_view = next((view for view in self.file_views if view.id == focused_id), None)
            if target_view is not None:
                source_file = target_view.current_file()
                ext = source_file.extension if source_file is not None else None
        if ext is not None:
            self._toggle_extension(ext)

    def action_toggle_extensions(self) -> None:
        if isinstance(self.focused, Input):
            return
        pane = self.query_one(ExtensionsPane)
        pane.set_hidden(not pane.is_hidden())
        self.call_after_refresh(self._focus_active_view)

    def action_toggle_actions(self) -> None:
        if isinstance(self.focused, Input):
            return
        pane = self.query_one(ActionsPane)
        pane.set_hidden(not pane.is_hidden())
        self.call_after_refresh(self._focus_active_view)

    def action_toggle_current(self) -> None:
        if isinstance(self.focused, Input):
            return
        target = self.focused
        if target is not None and hasattr(target, "toggle_current"):
            target.toggle_current()

    def action_toggle_units(self) -> None:
        if isinstance(self.focused, Input):
            return
        self._human_sizes = not self._human_sizes
        for view in getattr(self, "file_views", []):
            view.set_human_sizes(self._human_sizes)

    def action_theme_light(self) -> None:
        self.theme = "textual-light"
        self.notify("Theme: textual-light", timeout=2)

    def action_theme_dark(self) -> None:
        self.theme = "textual-dark"
        self.notify("Theme: textual-dark", timeout=2)

    def _show_view_by_id(self, widget_id: str) -> None:
        try:
            widget = self.query_one(widget_id)
        except NoMatches:
            return
        self.query_one(ViewHost).set_active_view(widget)

    def action_next_view(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        active = view_host.current_active_view()
        if isinstance(view_host, PanesViewHost):
            visible = list(view_host.iter_visible_views())
            if active in visible:
                idx = visible.index(active)
                next_idx = (idx + 1) % len(visible)
            else:
                next_idx = 0
            if visible:
                view_host.set_active_view(visible[next_idx])
            return
        tree = self.query_one("#file-tree", FileTreeView)
        table = self.query_one("#file-table", FileTableView)
        target = table if active == tree else tree
        view_host.set_active_view(target)

    def _focus_pane_by_index(self, idx: int) -> None:
        view_host = self.query_one(ViewHost)
        if not isinstance(view_host, PanesViewHost):
            return
        views = list(view_host.iter_visible_views())
        if idx < len(views):
            view_host.set_active_view(views[idx])

    def action_show_tree(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        if isinstance(view_host, PanesViewHost):
            self._focus_pane_by_index(0)
            return
        self._show_view_by_id("#file-tree")

    def action_show_table(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        if isinstance(view_host, PanesViewHost):
            self._focus_pane_by_index(1)
            return
        self._show_view_by_id("#file-table")

    def action_show_selected(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        if isinstance(view_host, PanesViewHost):
            self._focus_pane_by_index(2)
            return
        self._show_view_by_id("#file-selected")

    def action_show_preview(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        if isinstance(view_host, PanesViewHost):
            self._focus_pane_by_index(3)
            return
        self._show_view_by_id("#preview-view")

    def action_show_log(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        if isinstance(view_host, PanesViewHost):
            from .screens import LogModalScreen

            self.push_screen(LogModalScreen(self._log_messages))
            return
        self._show_view_by_id("#log-view")

    def action_cursor_down(self) -> None:
        self._move_cursor(down=True)

    def action_cursor_up(self) -> None:
        self._move_cursor(down=False)

    def _move_cursor(self, *, down: bool) -> None:
        if isinstance(self.focused, Input) or not self.focused:
            return
        wid = self.focused.id
        if wid == "extensions-list":
            table = self.query_one(ExtensionsPane).query_one(DataTable)
        elif wid in {v.id for v in getattr(self, "file_views", [])}:
            table = self.focused
        else:
            return
        if table.row_count == 0:
            return
        row = max(0, min(table.cursor_row + (1 if down else -1), table.row_count - 1))
        table.move_cursor(row=row, column=0)

    def action_tree_left(self) -> None:
        if isinstance(self.focused, Input) or not self.focused or self.focused.id != "file-tree":
            return
        self.query_one("#file-tree", FileTreeView).collapse_current()

    def action_tree_right(self) -> None:
        if isinstance(self.focused, Input) or not self.focused or self.focused.id != "file-tree":
            return
        self.query_one("#file-tree", FileTreeView).expand_current()

    def action_tree_collapse_all(self) -> None:
        if isinstance(self.focused, Input) or not self.focused or self.focused.id != "file-tree":
            return
        self.query_one("#file-tree", FileTreeView).collapse_to_root()

    def action_tree_expand_all(self) -> None:
        if isinstance(self.focused, Input) or not self.focused or self.focused.id != "file-tree":
            return
        tree = self.query_one("#file-tree", FileTreeView)
        tree.expand_all()
        self.notify(f"Expanded all ({len(tree._expanded)} directories)", timeout=2)

    def action_focus_view_filter(self) -> None:
        if not isinstance(self.focused, Input):
            self.query_one("#view-filter", Input).focus()

    def action_focus_selection_filter(self) -> None:
        if not isinstance(self.focused, Input):
            self.query_one("#selection-filter", Input).focus()

    def action_open_preview(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        preview = self.query_one("#preview-view", PreviewPane)
        if view_host.current_active_view() == preview:
            prev = view_host.previous_view()
            if prev:
                view_host.set_active_view(prev)
            return

        f = None
        active_view = view_host.current_active_view()
        if active_view and hasattr(active_view, "current_file"):
            f = active_view.current_file()
        if f:
            self.query_one(PreviewPane).load(f)
            view_host.set_active_view(preview)

    def action_open_settings(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.push_screen(SettingsModalScreen(self.file_views, self.engine))

    def action_open_config_viewer(self) -> None:
        if isinstance(self.focused, Input):
            return
        from .screens.dialogs import ConfigViewerModalScreen

        self.push_screen(ConfigViewerModalScreen())

    def action_open_command_palette(self) -> None:
        if isinstance(self.focused, Input):
            return
        from .screens import CommandPaletteScreen

        commands = self._collect_commands()

        def _on_result(name: str | None) -> None:
            if name:
                self.run_worker(self.run_action(name))

        self.push_screen(CommandPaletteScreen(commands), _on_result)

    def _collect_commands(self) -> list[CommandInfo]:
        import inspect

        from .bindings import build_bindings
        from .screens import CommandInfo

        binding_descriptions: dict[str, str] = {}
        if hasattr(self, "_bindings") and hasattr(self._bindings, "key_to_bindings"):
            for bindings_list in getattr(self, "_bindings").key_to_bindings.values():
                for b in bindings_list:
                    if b.action and b.description:
                        binding_descriptions[b.action] = b.description

        if hasattr(self, "config") and hasattr(getattr(self, "config"), "keys"):
            for b in build_bindings(getattr(self, "config").keys):
                if b.action and b.description and b.action not in binding_descriptions:
                    binding_descriptions[b.action] = b.description

        commands_map: dict[str, CommandInfo] = {}
        for attr in dir(self):
            if attr.startswith("action_"):
                method = getattr(self, attr)
                if callable(method):
                    try:
                        sig = inspect.signature(method)
                        req_params = [
                            p
                            for p in sig.parameters.values()
                            if p.default == inspect.Parameter.empty
                            and p.kind
                            in (
                                inspect.Parameter.POSITIONAL_ONLY,
                                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                            )
                        ]
                        if req_params:
                            continue
                    except Exception:  # noqa: BLE001, S110
                        pass
                    name = attr.removeprefix("action_")
                    desc = binding_descriptions.get(name, "")
                    if not desc:
                        doc = (getattr(method, "__doc__", "") or "").strip()
                        if doc:
                            desc = doc.split("\n")[0].strip()
                    commands_map[name] = CommandInfo(name=name, description=desc)

        return sorted(commands_map.values(), key=lambda c: c.name)

    def action_pin_file(self) -> None:
        """Pin or unpin the file under the cursor."""
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        active_view = view_host.current_active_view()
        if not active_view or not hasattr(active_view, "current_file"):
            self.notify("No file under cursor", severity="warning", timeout=2)
            return
        f = active_view.current_file()
        if f is None:
            self.notify(
                "No file under cursor (select a file, not a directory)",
                severity="warning",
                timeout=2,
            )
            return
        display_path = (
            self.engine.get_display_path(f) if self.engine is not None else f.relative_path
        )
        success, msg = self.pins.toggle(f, display_path)
        if success:
            self.notify(f"Pinned: {display_path}", timeout=2)
        else:
            if msg == "unpinned":
                self.notify(f"Unpinned: {display_path}", timeout=2)
            else:
                self.notify(msg, severity="error", timeout=3)
        self._refresh_selection_labels()

    def action_show_pins(self) -> None:
        """Show pinned files modal dialog."""
        if isinstance(self.focused, Input):
            return
        from .screens import PinnedFilesModalScreen

        self.push_screen(PinnedFilesModalScreen(self.pins, self.file_views))

    def action_toggle_highlight(self) -> None:
        """Toggle preview syntax highlighting on/off."""
        if isinstance(self.focused, Input):
            return
        self._config.ui.syntax_highlight = not self._config.ui.syntax_highlight
        state_str = "on" if self._config.ui.syntax_highlight else "off"
        self.notify(f"Syntax highlighting: {state_str}", timeout=2)
        with suppress(NoMatches):
            preview = self.query_one(PreviewPane)
            preview._update_language(preview.target)

    def action_toggle_preview_wrap(self) -> None:
        if isinstance(self.focused, Input):
            return
        if not self.focused or self.focused.id != "preview-view":
            return
        self.query_one(PreviewPane).toggle_soft_wrap()

    def action_quit_app(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.exit()

    def action_ignore_ctrl_q(self) -> None:
        pass

    def _focus_active_view(self) -> None:
        view_host = self.query_one(ViewHost)
        active = view_host.current_active_view()
        if active:
            active.focus()
        else:
            self.query_one(PreviewPane).focus()
