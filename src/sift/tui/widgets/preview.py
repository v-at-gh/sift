"""Read-only file preview with vim/emacs scroll bindings."""

from __future__ import annotations

import logging

from textual.widgets import TextArea

from ...core import SourceFile, is_binary
from ...logging_utils import TRACE, log_phase, trace
from ..format import MAX_PREVIEW_SIZE, format_size
from ..syntax import language_for_extension

logger = logging.getLogger("sift.tui")


class PreviewPane(TextArea):
    """Content of the currently highlighted file; owns its own target.

    ``load()`` skips redundant reads when called with the same SourceFile
    instance — important because ``CellHighlighted`` fires on every cursor
    move and reading a 500 KB file per keystroke would stall the UI.
    """

    def __init__(self, *, id: str | None = None) -> None:
        super().__init__(
            "",
            id=id,
            read_only=True,
            show_line_numbers=True,
            soft_wrap=False,
        )
        self._target: SourceFile | None = None

    @property
    def target(self) -> SourceFile | None:
        return self._target

    def load(self, source_file: SourceFile | None) -> None:
        if source_file is self._target:
            return
        self._target = source_file
        rel = source_file.relative_path if source_file else ""
        size = source_file.size if source_file else 0
        with log_phase("preview.load", logger, {"path": rel, "size": size}, level=TRACE):
            self._apply()

    def _apply(self) -> None:
        f = self._target
        if f is None:
            self.language = None
            self.load_text("")
            return

        rel = f.relative_path
        outcome = "loaded"

        try:
            with log_phase("preview.is_binary", logger, {"path": rel}, level=TRACE):
                is_bin = is_binary(f.path)
            if is_bin:
                self.language = None
                outcome = "skipped-binary"
                self.load_text(f"[Binary file: {format_size(f.size, False).strip()}]")
                trace(logger, "preview.load outcome=%s path=%s size=%s", outcome, rel, f.size)
                return

            with log_phase(
                "preview.size_check", logger, {"path": rel, "size": f.size}, level=TRACE
            ):
                too_large = f.size > MAX_PREVIEW_SIZE
            if too_large:
                self.language = None
                outcome = "skipped-size"
                self.load_text(
                    f"[Preview disabled: file is {format_size(f.size, False).strip()}, "
                    f"larger than {format_size(MAX_PREVIEW_SIZE, False).strip()}]"
                )
                trace(logger, "preview.load outcome=%s path=%s size=%s", outcome, rel, f.size)
                return

            with log_phase("preview.read_text", logger, {"path": rel, "size": f.size}, level=TRACE):
                text = f.path.read_text(encoding="utf-8", errors="replace")
            self._update_language(f)
            self.load_text(text)
            trace(logger, "preview.load outcome=%s path=%s size=%s", outcome, rel, f.size)
        except OSError as exc:
            self.language = None
            outcome = "error"
            self.load_text(f"[Cannot read {f.path}: {exc}]")
            trace(logger, "preview.load outcome=%s path=%s size=%s", outcome, rel, f.size)
        except Exception:
            self.language = None
            outcome = "error"
            trace(logger, "preview.load outcome=%s path=%s size=%s", outcome, rel, f.size)
            raise

    def _update_language(self, f: SourceFile | None) -> None:
        if f is None:
            self.language = None
            return
        syntax_enabled = True
        try:
            cfg = self.app._config  # type: ignore
            syntax_enabled = bool(getattr(cfg.ui, "syntax_highlight", True))
        except Exception:  # noqa: BLE001
            syntax_enabled = True

        if not syntax_enabled:
            self.language = None
            return

        lang = language_for_extension(f.extension or f.path.suffix)
        try:
            self.language = lang
        except Exception:  # noqa: BLE001
            self.language = None

    def toggle_soft_wrap(self) -> None:
        """Flip line wrapping on/off. State persists across ``load()`` calls."""
        self.soft_wrap = not self.soft_wrap

    def on_key(self, event) -> None:
        """Scroll bindings; only active while the preview pane has focus."""
        key = event.key
        if key in ("j", "ctrl+n"):
            self.scroll_down(animate=False)
            event.prevent_default()
        elif key in ("k", "ctrl+p"):
            self.scroll_up(animate=False)
            event.prevent_default()
        elif key == "ctrl+f":
            self.scroll_page_down(animate=False)
            event.prevent_default()
        elif key == "ctrl+b":
            self.scroll_page_up(animate=False)
            event.prevent_default()
        elif key == "g":
            self.scroll_home(animate=False)
            event.prevent_default()
        elif key == "G":
            self.scroll_end(animate=False)
            event.prevent_default()
        elif key == "h":
            self.scroll_left(animate=False)
            event.prevent_default()
        elif key == "l":
            self.scroll_right(animate=False)
            event.prevent_default()
