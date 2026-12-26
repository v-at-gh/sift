"""Keyboard and view-focus actions for :class:`SiftApp`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from textual.widgets import DataTable, Input

from .screens import SettingsModalScreen
from .widgets import (
    ActionsPane,
    ExtensionsPane,
    FileTableView,
    FileTreeView,
    PreviewPane,
    ViewHost,
)

if TYPE_CHECKING:
    from textual.widget import Widget

    from ..engine import SiftEngine
    from .widgets.base import FileView


class ActionsMixin:
    if TYPE_CHECKING:
        engine: SiftEngine | None
        file_views: list[FileView]
        _human_sizes: bool
        focused: Widget | None

        def query_one(self, *args: Any, **kwargs: Any) -> Any: ...

        def call_after_refresh(self, *args: Any, **kwargs: Any) -> Any: ...

        def _toggle_extension(self, extension: str) -> None: ...

        def push_screen(self, *args: Any, **kwargs: Any) -> Any: ...

        def exit(self, *args: Any, **kwargs: Any) -> Any: ...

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

    def action_next_view(self) -> None:
        if isinstance(self.focused, Input):
            return
        view_host = self.query_one(ViewHost)
        active = view_host.current_active_view()
        tree = self.query_one("#file-tree", FileTreeView)
        table = self.query_one("#file-table", FileTableView)
        target = table if active == tree else tree
        view_host.set_active_view(target)

    def action_show_tree(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one(ViewHost).set_active_view(self.query_one("#file-tree"))

    def action_show_table(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one(ViewHost).set_active_view(self.query_one("#file-table"))

    def action_show_selected(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one(ViewHost).set_active_view(self.query_one("#file-selected"))

    def action_show_preview(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one(ViewHost).set_active_view(self.query_one("#preview-view"))

    def action_show_log(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one(ViewHost).set_active_view(self.query_one("#log-view"))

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
