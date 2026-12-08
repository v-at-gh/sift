"""Keyboard and view-focus actions for :class:`SiftApp`."""

from __future__ import annotations

from textual.widgets import DataTable, Input, TabbedContent

from .widgets import (
    ActionsPane,
    ExtensionsPane,
    FileTableView,
    FileTreeView,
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
        if wid == "file-tree":
            self.query_one(FileTreeView).toggle_current()
            return

    def action_toggle_visibility(self) -> None:
        if isinstance(self.focused, Input):
            return
        ext = None
        wid = self.focused.id if self.focused else ""
        if wid == "extensions-table":
            ext = self.query_one(ExtensionsPane).current_extension()
        elif wid == "file-table":
            if (f := self.query_one(FileTableView).current_file()) is not None:
                ext = f.extension
        elif wid == "file-tree":
            ext = self.query_one(FileTreeView).current_extension()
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
        self.query_one(FileTreeView).set_human_sizes(self._human_sizes)
        self.query_one(FileTableView).set_human_sizes(self._human_sizes)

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
        elif wid == "file-table":
            table = self.query_one(FileTableView)
        elif wid == "file-tree":
            table = self.query_one(FileTreeView)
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
        ):
            return
        self.query_one(FileTreeView).collapse_current()

    def action_tree_right(self) -> None:
        if (
            isinstance(self.focused, Input)
            or not self.focused
            or self.focused.id != "file-tree"
        ):
            return
        self.query_one(FileTreeView).expand_current()

    def action_tree_collapse_all(self) -> None:
        if (
            isinstance(self.focused, Input)
            or not self.focused
            or self.focused.id != "file-tree"
        ):
            return
        self.query_one(FileTreeView).collapse_to_root()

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

        if tabs.active == "tree-tab":
            f = self.query_one(FileTreeView).current_file()
        elif tabs.active == "table-tab":
            f = self.query_one(FileTableView).current_file()
        else:
            f = None
        if f:
            self.query_one(PreviewPane).load(f)
            tabs.active = "preview-tab"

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
        if tabs.active == "tree-tab":
            self.query_one(FileTreeView).focus()
        elif tabs.active == "table-tab":
            self.query_one(FileTableView).focus()
        elif tabs.active == "preview-tab":
            self.query_one(PreviewPane).focus()
        elif tabs.active == "log-tab":
            self.query_one(LogPane).focus()
