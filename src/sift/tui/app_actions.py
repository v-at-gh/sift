"""Keyboard and view-focus actions for :class:`SiftApp`."""

from __future__ import annotations

from textual.widgets import DataTable, Input, TabbedContent

from .screens import SettingsModalScreen
from .widgets import (
    ActionsPane,
    ExtensionsPane,
    LogPane,
    PreviewPane,
)


class ActionsMixin:
    def action_toggle_current(self) -> None:
        if isinstance(self.focused, Input):
            return
        wid = self.focused.id if self.focused else ""
        if wid == "extensions-table":
            ext = self.query_one(ExtensionsPane).current_extension()
        elif hasattr(self.focused, "toggle_current"):
            self.focused.toggle_current()

    def action_toggle_visibility(self) -> None:
        if isinstance(self.focused, Input):
            return
        ext = None
        wid = self.focused.id if self.focused else ""
        if wid == "extensions-table":
            ext = self.query_one(ExtensionsPane).current_extension()
        elif wid in {v.id for v in getattr(self, "file_views", [])}:
            if (f := self.focused.current_file()) is not None:
                ext = f.extension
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

    def action_toggle_units(self) -> None:
        if isinstance(self.focused, Input):
            return
        self._human_sizes = not self._human_sizes
        for view in getattr(self, "file_views", []):
            view.set_human_sizes(self._human_sizes)

    def action_next_view(self) -> None:
        if isinstance(self.focused, Input):
            return
        tabs = self.query_one("#views", TabbedContent)
        tabs.active = "table-tab" if tabs.active == "tree-tab" else "tree-tab"

    def action_show_tree(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one("#views", TabbedContent).active = "tree-tab"

    def action_show_table(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one("#views", TabbedContent).active = "table-tab"

    def action_show_preview(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one("#views", TabbedContent).active = "preview-tab"

    def action_show_log(self) -> None:
        if isinstance(self.focused, Input):
            return
        self.query_one("#views", TabbedContent).active = "log-tab"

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
        if (
            isinstance(self.focused, Input)
            or not self.focused
            or self.focused.id != "file-tree"
            or not hasattr(self.focused, "collapse_current")
        ):
            return
        self.focused.collapse_current()

    def action_tree_right(self) -> None:
        if (
            isinstance(self.focused, Input)
            or not self.focused
            or self.focused.id != "file-tree"
            or not hasattr(self.focused, "expand_current")
        ):
            return
        self.focused.expand_current()

    def action_tree_collapse_all(self) -> None:
        if (
            isinstance(self.focused, Input)
            or not self.focused
            or self.focused.id != "file-tree"
            or not hasattr(self.focused, "collapse_to_root")
        ):
            return
        self.focused.collapse_to_root()

    def action_focus_view_filter(self) -> None:
        if not isinstance(self.focused, Input):
            self.query_one("#view-filter", Input).focus()

    def action_focus_selection_filter(self) -> None:
        if not isinstance(self.focused, Input):
            self.query_one("#selection-filter", Input).focus()

    def action_open_preview(self) -> None:
        if isinstance(self.focused, Input):
            return
        tabs = self.query_one("#views", TabbedContent)
        if tabs.active == "preview-tab":
            tabs.active = self._previous_tab
            return
        self._previous_tab = tabs.active

        f = None
        active_view = next(
            (v for v in getattr(self, "file_views", []) if f"{v.id.removeprefix('file-')}-tab" == tabs.active),
            None,
        )
        if active_view:
            f = active_view.current_file()
        if f:
            self.query_one(PreviewPane).load(f)
            tabs.active = "preview-tab"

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
        tabs = self.query_one("#views", TabbedContent)
        for view in getattr(self, "file_views", []):
            if f"{view.id.removeprefix('file-')}-tab" == tabs.active:
                view.focus()
                return
        if tabs.active == "preview-tab":
            self.query_one(PreviewPane).focus()
        elif tabs.active == "log-tab":
            self.query_one(LogPane).focus()
