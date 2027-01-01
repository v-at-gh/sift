"""Scan lifecycle and file-selection operations for :class:`SiftApp`."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from textual import work
from textual.widgets import Input, Static

from ..core import SourceFile
from ..engine import ScanOptions, SiftEngine
from .widgets import ActionsPane, ExtensionsPane
from .widgets.base import validate_column_spec

if TYPE_CHECKING:
    from ..config import SiftConfig
    from .widgets.base import FileView


def default_output_path(roots: list[Path]) -> str:
    name = f"{roots[0].name}.sift.txt"
    if Path.cwd() in roots:
        return str(Path.cwd().parent / name)
    return str(Path.cwd() / name)


class ScanMixin:
    if TYPE_CHECKING:
        _config: SiftConfig
        engine: SiftEngine | None
        file_views: list[FileView]

        def call_from_thread(self, *args: Any, **kwargs: Any) -> Any: ...

        def notify(self, *args: Any, **kwargs: Any) -> Any: ...

        def query_one(self, *args: Any, **kwargs: Any) -> Any: ...

        def _invalidate_views(self) -> None: ...

        def _refresh_selection_labels(self) -> None: ...

        def _log_message(self, message: str, level: str = "info") -> None: ...

        def _update_summary(self) -> None: ...

    @work(thread=True, exclusive=True, name="scan-files")
    def _scan_worker(
        self,
        roots,
        include,
        exclude,
        exclude_dirs,
        cache_path,
        use_cache,
        respect_gitignore=True,
    ):
        def _is_cancelled() -> bool:
            try:
                from textual.worker import get_current_worker

                return get_current_worker().is_cancelled
            except (ImportError, RuntimeError):
                return False

        try:
            engine = SiftEngine(roots, cache_path=cache_path, use_cache=use_cache)
            engine.scan(
                ScanOptions(
                    include,
                    exclude,
                    exclude_dirs,
                    respect_gitignore=respect_gitignore,
                    cancel_check=_is_cancelled,
                )
            )
        except (OSError, ValueError, InterruptedError) as exc:
            if isinstance(exc, InterruptedError):
                self._log_message("scan cancelled", level="info")
                return
            self.call_from_thread(self._scan_failed, str(exc))
            return
        self.call_from_thread(self._scan_finished, engine)

    def _scan_failed(self, message: str) -> None:
        self.query_one("#title-bar", Static).update(f"Scan failed: {message}")
        self.query_one("#status", Static).update("Could not scan the source directories.")
        self._log_message(f"scan failed: {message}", level="error")
        self.notify(message, title="Scan error", severity="error", timeout=8)

    def _scan_finished(self, engine: SiftEngine) -> None:
        self.engine = engine
        self.query_one("#title-bar", Static).update(
            "Roots: " + " · ".join(str(r) for r in engine.roots)
        )
        self.query_one(ExtensionsPane).rebuild(engine)
        for view in self.file_views:
            view_key = (view.id or "").removeprefix("file-")
            if view_key in self._config.views:
                cfg_cols = self._config.views[view_key].columns
                if cfg_cols:
                    default_cols = type(view).COLUMNS
                    spec = validate_column_spec(default_cols, cfg_cols)
                    view.set_columns(spec)
            view.rebuild(engine)
        self._update_summary()
        self.query_one(ActionsPane).set_support(engine.transform_support())
        if self.file_views:
            self.file_views[0].focus()

    def _toggle_extension(self, ext: str) -> None:
        if self.engine is None or self.engine.view is None:
            return
        new_state = not self.engine.view.is_extension_enabled(ext)
        self.engine.set_extension_visible(ext, new_state)
        self._invalidate_views()
        self.query_one(ExtensionsPane).rebuild(self.engine)
        self._update_summary()

    def _apply_selection(self, mode: str) -> None:
        if self.engine is None:
            return
        expr = self.query_one("#selection-filter", Input).value
        if not expr:
            self.notify("Enter a selection filter first.", severity="warning")
            return
        try:
            n = self.engine.apply_selection(mode, expr)
        except ValueError as exc:
            self.notify(str(exc), severity="error")
            return
        self._refresh_selection_labels()
        self.notify(f"{mode.capitalize()}: {n} file(s)", timeout=3)

    def _toggle_file(self, source_file: SourceFile) -> None:
        if self.engine is None:
            return
        try:
            self.engine.toggle_file(source_file)
        except RuntimeError:
            return
        self._refresh_selection_labels()
