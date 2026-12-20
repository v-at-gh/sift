"""Self-contained TUI widgets."""

from .actions import ActionsPane
from .base import FileView, SiftDataTableView
from .extensions import ExtensionsPane
from .file_table import FileTableView
from .file_tree import FileTreeView
from .log_pane import LogErrorCountChanged, LogPane
from .preview import PreviewPane
from .view_host import TabbedViewHost, ViewHost

__all__ = [
    "ActionsPane",
    "ExtensionsPane",
    "FileTableView",
    "FileTreeView",
    "FileView",
    "LogErrorCountChanged",
    "LogPane",
    "PreviewPane",
    "SiftDataTableView",
    "TabbedViewHost",
    "ViewHost",
]
