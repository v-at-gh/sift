"""Dump validation, overwrite confirmation, and background writing for SiftApp."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any

from textual import work
from textual.css.query import NoMatches
from textual.widgets import Checkbox

from ..core import SourceFile
from ..engine import DumpOptions
from .screens import OverwriteConfirmationScreen
from .screens.dialogs import DumpModalScreen
from .widgets import LogPane

if TYPE_CHECKING:
    from ..config import SiftConfig
    from ..engine import SiftEngine


class DumpMixin:
    if TYPE_CHECKING:
        _config: SiftConfig
        _default_output: str
        engine: SiftEngine | None

        def call_from_thread(self, *args: Any, **kwargs: Any) -> Any: ...

        def notify(self, *args: Any, **kwargs: Any) -> Any: ...

        def push_screen(self, *args: Any, **kwargs: Any) -> Any: ...

        def query_one(self, *args: Any, **kwargs: Any) -> Any: ...

    def _build_dump(self) -> None:
        if self.engine is None:
            self.notify("Scan not complete.", severity="warning")
            return
        selected = list(self.engine.selected_files())
        if not selected:
            self.notify("No files selected.", severity="warning")
            return

        self.push_screen(
            DumpModalScreen(self._default_output),
            lambda output: self._on_dump_path(output, selected),
        )

    def _effective(self, checkbox_id: str) -> bool:
        """Return True only when the checkbox is checked and enabled."""
        cb = self.query_one(checkbox_id, Checkbox)
        return cb.value and not cb.disabled

    def _build_effective_dump_options(self) -> DumpOptions:
        """Build dump options while ignoring disabled checkboxes."""
        return DumpOptions(
            absolute_paths=self._config.dump.absolute_paths,
            file_format=self._config.dump.file_format,
            remove_comments=self._effective("#remove-comments"),
            remove_docs=self._effective("#remove-docs"),
            compact_json_files=self._effective("#compact-json"),
            python_spaces_to_tabs=self._effective("#python-spaces-to-tabs"),
            python_tabs_to_spaces=self._effective("#python-tabs-to-spaces"),
            yaml_to_compact_json=self._effective("#yaml-to-json"),
            json_to_yaml=self._effective("#json-to-yaml"),
            strip_leading_whitespace=self._effective("#strip-whitespace"),
        )

    def _on_dump_path(self, output: Path | None, selected: list[SourceFile]) -> None:
        if output is None:
            return

        if output.exists() and output.is_dir():
            self.notify(f"Output is a directory: {output}", severity="error")
            return

        try:
            dest = output.resolve()
            selected = [f for f in selected if f.path.resolve() != dest]
        except OSError:
            pass

        if not selected:
            self.notify("No files to write (output file excluded).", severity="warning")
            return

        opts = self._build_effective_dump_options()

        if output.exists() or output.is_symlink():
            self.push_screen(
                OverwriteConfirmationScreen(output),
                lambda ok: self._on_overwrite_confirmation(ok, selected, output, opts),
            )
            return

        self._write_dump(selected, output, opts)

    def _on_overwrite_confirmation(self, ok, selected, output, opts) -> None:
        if ok:
            self._write_dump(selected, output, opts)
        else:
            self.notify("Cancelled.", timeout=3)

    def _log_message(self, message: str, level: str = "info") -> None:
        with suppress(NoMatches):
            self.query_one(LogPane).log_message(message, level=level)

    def _write_dump(self, selected, output, opts) -> None:
        self.notify(f"Writing {len(selected)} file(s)…", timeout=2)
        self._log_message(f"dump requested: {len(selected)} file(s) → {output}", level="info")
        self._write_dump_worker(selected, output, opts)

    @work(thread=True, exclusive=True, name="write-dump")
    def _write_dump_worker(self, selected, output, opts) -> None:
        if self.engine is None:
            return
        try:
            result = self.engine.write_dump(selected, output, opts)
        except (OSError, UnicodeError, ValueError) as exc:
            self.call_from_thread(self._on_dump_error, str(exc))
            return
        self.call_from_thread(self._on_dump_complete, result, output)

    def _on_dump_error(self, message: str) -> None:
        self._log_message(f"dump failed: {message}", level="error")
        self.notify(message, title="Could not create dump", severity="error", timeout=10)

    def _on_dump_complete(self, result, output: Path) -> None:
        n = result.written
        issues = len(result.errors)
        for err in result.errors:
            level = "error" if err.kind == "read" else "warn"
            self._log_message(f"{err.path}: {err.message}", level=level)
        if issues:
            self.notify(
                f"Wrote {n} file(s); {issues} issue(s) — see Log tab",
                title="Dump complete (with warnings)",
                timeout=8,
            )
        else:
            self.notify(f"Wrote {n} file(s) to {output}", title="Dump complete", timeout=8)
        self._log_message(f"dump written: {n} file(s) → {output}", level="info")
