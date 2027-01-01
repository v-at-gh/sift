"""Presentation-agnostic facade over scanning, querying, and output operations."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .core import DEFAULT_FILE_FORMAT, SourceFile, compute_root_prefixes
from .engine_output import OutputMixin, transform_support_counts
from .engine_scan import ScanMixin
from .engine_selection import SelectionMixin
from .engine_views import ViewMixin
from .filters import SelectionModel, ViewQuery


@dataclass
class ScanOptions:
    """Concrete patterns. The engine applies them verbatim; no defaults."""

    include_patterns: list[str] = field(default_factory=list)
    exclude_patterns: list[str] = field(default_factory=list)
    exclude_dir_patterns: list[str] = field(default_factory=list)
    respect_gitignore: bool = True
    cancel_check: Callable[[], bool] | None = field(default=None, repr=False)


@dataclass
class DumpOptions:
    absolute_paths: bool = False
    file_format: str = DEFAULT_FILE_FORMAT
    remove_comments: bool = False
    remove_docs: bool = False
    compact_json_files: bool = False
    python_spaces_to_tabs: bool = False
    python_tabs_to_spaces: bool = False
    yaml_to_compact_json: bool = False
    json_to_yaml: bool = False
    strip_leading_whitespace: bool = False


@dataclass(frozen=True)
class TransformSupport:
    """How a transform applies to the current selection."""

    count: int
    total: int

    @property
    def available(self) -> bool:
        return self.count > 0


class SiftEngine(ScanMixin, ViewMixin, SelectionMixin, OutputMixin):
    """Stateful scan facade with stable access to view, selection, and dump APIs."""

    def __init__(
        self,
        roots: Iterable[Path],
        *,
        cache_path: Path | None = None,
        use_cache: bool = True,
    ) -> None:
        self.roots = list(roots)
        self.root_prefixes = compute_root_prefixes(self.roots)
        self.cache_path = cache_path
        self.use_cache = use_cache
        self.files: list[SourceFile] = []
        self.view: ViewQuery | None = None
        self.selection: SelectionModel | None = None
        self._visible_cache: list[SourceFile] | None = None
        self._files_by_dir: dict[Path, list[SourceFile]] | None = None
        self._files_under_cache: dict[Path, list[SourceFile]] | None = None
        self._dir_counts: dict[Path, tuple[int, int]] | None = None
        self._dir_sizes: dict[Path, int] | None = None
        self._dirs_with_visible: set[Path] | None = None
        self._dir_children: dict[Path, set[Path]] | None = None
        self._dir_mtimes: dict[Path, int] | None = None
        self._dir_ctimes: dict[Path, int] | None = None
        self._transform_support_cache: dict[str, frozenset[str]] = {}

    def _require_scan(self, operation: str) -> SiftEngine:
        if self.view is None or self.selection is None:
            raise RuntimeError(f"scan() must be called before {operation}")
        return self

    def transform_support(self) -> dict[str, TransformSupport]:
        return {
            name: TransformSupport(count, total)
            for name, (count, total) in transform_support_counts(self).items()
        }


__all__ = [
    "DumpOptions",
    "ScanOptions",
    "SiftEngine",
    "TransformSupport",
]
