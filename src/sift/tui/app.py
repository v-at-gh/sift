"""Textual interface for interactive file selection and dump creation."""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from contextlib import suppress
from datetime import datetime
from pathlib import Path

from textual import on
from textual.actions import ActionParseResult
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.dom import DOMNode
from textual.events import Key
from textual.widget import Widget
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    Static,
    TabPane,
)

from sift.logging_utils import TRACE, log_phase, trace

from ..config import SiftConfig, load_config, resolve_scan
from ..engine import SiftEngine
from ..pins import PinnedFiles
from .app_actions import ActionsMixin
from .app_dump import DumpMixin
from .app_events import EventLogicMixin
from .app_scan import ScanMixin, default_output_path
from .bindings import build_bindings
from .messages import (
    CurrentFileChanged,
    DirectoryToggleRequested,
    ExtensionToggleRequested,
    FileToggleRequested,
)
from .widgets import (
    ActionsPane,
    ExtensionsPane,
    FileTableView,
    FileTreeView,
    FileView,
    LogEntry,
    LogErrorCountChanged,
    LogPane,
    PanesViewHost,
    PreviewPane,
    SelectedFilesView,
    TabbedViewHost,
    ViewHost,
)

logger = logging.getLogger("sift.tui")


def _widget_description(widget: Widget | None) -> str:
    if widget is None:
        return "none"
    return f"{widget.id or '-'}:{type(widget).__name__}"


# --- main app ---


class SiftApp(ScanMixin, ActionsMixin, EventLogicMixin, DumpMixin, App[None]):
    TITLE = "SIFT · SIFT's Interactive File Trawler"
    ENABLE_COMMAND_PALETTE = False
    CSS_PATH = "styles.tcss"

    def __init__(self, roots: list[Path] | None = None, config: SiftConfig | None = None) -> None:
        self._config = config or load_config()
        super().__init__()
        self._default_output = ""
        for b in build_bindings(self._config.keys):
            self._bindings.bind(
                b.key, b.action, b.description or "", show=b.show, priority=b.priority
            )
        self._bindings.bind("ctrl+comma", "open_settings", "Settings", show=True)
        self._bindings.bind("ctrl+shift+comma", "open_config_viewer", "Config", show=True)
        self._roots = roots or []
        self.engine: SiftEngine | None = None
        self.pins = PinnedFiles()
        self.file_views: list[FileView] = []
        self._human_sizes = False
        self._dirty_views: set[str] = set()
        self._log_messages: list[LogEntry] = []
        self._log_lock = threading.Lock()

        theme = self._config.ui.theme
        if theme in self.available_themes:
            self.theme = theme

        # preview state
        self._view_filter_pending: str | None = None
        self._view_filter_timer = None
        self._match_count_timer = None
        self._previous_tab = "tree-tab"

    async def run_action(
        self,
        action: str | ActionParseResult,
        default_namespace: DOMNode | None = None,
        namespaces: Mapping[str, DOMNode] | None = None,
    ) -> bool:
        if logger.isEnabledFor(TRACE):
            action_name = action if isinstance(action, str) else action[1]
            trace(
                logger,
                "action.dispatch name=%s focused=%s",
                action_name,
                _widget_description(self.focused),
            )
        return await super().run_action(action, default_namespace, namespaces)

    # --- composition ---

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Scanning directories…", id="title-bar")

        with Horizontal(id="filters-row"):
            yield Label("View", classes="filter-label")
            yield Input(id="view-filter", placeholder="*.py,!tests/**")
            yield Label("Selection", classes="filter-label")
            yield Input(id="selection-filter", placeholder="src/**")
            yield Label("Matches: —", id="match-count")
            yield Button("+", id="apply-add", compact=True)
            yield Button("↻", id="apply-replace", compact=True)
            yield Button("−", id="apply-remove", compact=True)  # noqa: RUF001 -- deliberate minus glyph for the remove action

        mode = self._config.layout.mode
        if mode not in ("tabs", "panes"):
            logger.warning("Unknown layout mode %r in config, falling back to 'tabs'", mode)
            mode = "tabs"

        with Horizontal(id="main-area"):
            yield ExtensionsPane(id="extensions-pane")
            tree = FileTreeView(id="file-tree")
            table = FileTableView(id="file-table")
            selected = SelectedFilesView(id="file-selected")
            preview = PreviewPane(id="preview-view")
            log = LogPane(id="log-view")
            self.file_views.append(tree)
            self.file_views.append(table)
            self.file_views.append(selected)
            if mode == "panes":
                yield PanesViewHost(
                    view_specs=[
                        ("tree-tab", "Tree", tree),
                        ("preview-tab", "Preview", preview),
                    ],
                    id="views",
                )
            else:
                yield TabbedViewHost(
                    initial="tree-tab",
                    view_specs=[
                        ("tree-tab", "Tree", tree),
                        ("table-tab", "Table", table),
                        ("selected-tab", "Selected", selected),
                        ("preview-tab", "Preview", preview),
                        ("log-tab", "Log", log),
                    ],
                    id="views",
                )
            yield ActionsPane(id="actions-pane")

        yield Static("", id="status")
        yield Footer()

    # --- lifecycle ---

    def on_mount(self) -> None:
        roots = list(self._roots) or list(self._config.scan.roots or []) or [Path.cwd()]
        self._default_output = default_output_path(roots)
        include, exclude, exclude_dirs = resolve_scan(self._config.scan)
        self._scan_worker(
            roots,
            include,
            exclude,
            exclude_dirs,
            self._config.cache.path,
            self._config.cache.enabled,
            self._config.scan.respect_gitignore,
        )
        if self.size.width < 80:
            self.query_one("#extensions-pane").add_class("-hidden")
        if self.size.width < 100:
            self.query_one(ActionsPane).set_hidden(True)
        self._log_message("session started", level="info")

    def _log_message(self, message: str, level: str = "info") -> None:
        """Append entry to app log buffer and delegate to LogPane if mounted."""
        ts = datetime.now().strftime("%H:%M:%S")
        entry = LogEntry(level=level, message=message, timestamp=ts)
        with self._log_lock:
            self._log_messages.append(entry)
        with suppress(NoMatches):
            self.query_one(LogPane).log_message(message, level=level)

    # --- tab / input events ---

    @on(ViewHost.ViewActivated)
    def on_view_activated(self, event: ViewHost.ViewActivated) -> None:
        self._handle_view_activated(event)

    @on(Input.Submitted)
    def on_filter_submitted(self, event: Input.Submitted) -> None:
        self._handle_filter_submitted(event)

    def on_extension_toggle_requested(self, msg: ExtensionToggleRequested) -> None:
        self._toggle_extension(msg.extension)

    def on_file_toggle_requested(self, msg: FileToggleRequested) -> None:
        with log_phase("file_toggle_handler", logger):
            self._toggle_file(msg.source_file)

    def on_directory_toggle_requested(self, msg: DirectoryToggleRequested) -> None:
        with log_phase("directory_toggle_handler", logger):
            if self.engine is None:
                return
            with log_phase("visible_files_under", logger):
                files = self.engine.visible_files_under(msg.directory)
            if not files:
                return
            with log_phase("all_selected_check", logger, {"count": len(files)}):
                total, selected = self.engine.dir_counts(msg.directory)
                all_selected = total > 0 and selected == total
            with log_phase("set_files_selected", logger, {"count": len(files)}):
                self.engine.set_files_selected(files, not all_selected)
            with log_phase("refresh_selection_labels_dispatch", logger):
                self._refresh_selection_labels()

    def on_current_file_changed(self, msg: CurrentFileChanged) -> None:
        f = msg.source_file
        rel_path = (
            self.engine.get_display_path(f)
            if self.engine is not None and f is not None
            else (f.relative_path if f is not None else "")
        )
        size = f.size if f is not None else 0
        with log_phase(
            "current_file_changed", logger, {"path": rel_path, "size": size}, level=TRACE
        ):
            if msg.source_file is not None:
                with suppress(NoMatches):
                    self.query_one(PreviewPane).load(msg.source_file)
            self._update_summary()

    def on_file_table_view_sort_changed(self, msg: FileTableView.SortChanged) -> None:
        if self.engine is None:
            return
        table = next((v for v in self.file_views if v.id == "file-table"), None)
        if table:
            table.rebuild(self.engine)
        order = "↓" if msg.reverse else "↑"
        self.notify(f"Sort: {msg.column} {order}", timeout=2)

    def on_log_error_count_changed(self, msg: LogErrorCountChanged) -> None:
        try:
            pane = self.query_one("#log-tab", TabPane)
        except NoMatches:
            return
        n = msg.count
        pane.title = f"Log ({n})" if n else "Log"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if logger.isEnabledFor(TRACE):
            button = event.button
            trace(
                logger,
                "button.pressed id=%s class=%s focused=%s",
                button.id or "-",
                type(button).__name__,
                _widget_description(self.focused),
            )
        if event.button.id == "apply-add":
            self._apply_selection("add")
        elif event.button.id == "apply-replace":
            self._apply_selection("replace")
        elif event.button.id == "apply-remove":
            self._apply_selection("remove")
        elif event.button.id == "dump-btn":
            self._build_dump()
        elif event.button.id == "quit-button":
            self.exit()

    def on_key(self, event: Key) -> None:
        if logger.isEnabledFor(TRACE):
            if any(
                event.key in bindings.key_to_bindings
                for _, bindings in self.screen._modal_binding_chain
            ):
                return
            trace(
                logger,
                "key.unbound key=%s focused=%s",
                event.key,
                _widget_description(self.focused),
            )

    @on(Input.Changed)
    def on_filter_changed(self, event: Input.Changed) -> None:
        self._handle_filter_changed(event)
