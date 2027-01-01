"""Self-contained TUI widgets."""

from .actions import ActionsPane
from .base import FileView, SiftDataTableView
from .extensions import ExtensionsPane
from .file_table import FileTableView
from .file_tree import FileTreeView
from .log_pane import LogEntry, LogErrorCountChanged, LogPane
from .preview import PreviewPane
from .selected_files import SelectedFilesView
from .view_host import PanesViewHost, TabbedViewHost, ViewHost

__all__ = [
    "ActionsPane",
    "ExtensionsPane",
    "FileTableView",
    "FileTreeView",
    "FileView",
    "LogEntry",
    "LogErrorCountChanged",
    "LogPane",
    "PanesViewHost",
    "PreviewPane",
    "SelectedFilesView",
    "SiftDataTableView",
    "TabbedViewHost",
    "ViewHost",
]
