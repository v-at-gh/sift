"""Dump, restore, checksum, and transform support operations."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, TextIO, TypedDict

from .cache import Cache, compute_checksum
from .core import (
    DumpError,
    DumpResult,
    SourceFile,
    display_path,
    write_dump_atomic,
    write_dump_stream,
)
from .restore import restore_dump

if TYPE_CHECKING:
    from .engine import DumpOptions, SiftEngine


class _DumpWriteOptions(TypedDict):
    absolute_paths: bool
    file_format: str
    remove_comments: bool
    remove_docs: bool
    compact_json_files: bool
    python_spaces_to_tabs: bool
    python_tabs_to_spaces: bool
    yaml_to_compact_json: bool
    json_to_yaml: bool
    strip_leading_whitespace: bool
    on_error: Callable[[DumpError], None] | None
    root_prefixes: dict[Path, str]


class OutputMixin:
    if TYPE_CHECKING:
        root_prefixes: dict[Path, str]
        use_cache: bool
        cache_path: Path | None

    def get_display_path(self, source_file: SourceFile, absolute_paths: bool = False) -> str:
        return display_path(source_file, absolute_paths, self.root_prefixes)

    def write_dump(
        self,
        files: Iterable[SourceFile],
        output: Path | None,
        options: DumpOptions,
        *,
        stream: TextIO | None = None,
        on_error: Callable[[DumpError], None] | None = None,
    ) -> DumpResult:
        kwargs: _DumpWriteOptions = {
            "absolute_paths": options.absolute_paths,
            "file_format": options.file_format,
            "remove_comments": options.remove_comments,
            "remove_docs": options.remove_docs,
            "compact_json_files": options.compact_json_files,
            "python_spaces_to_tabs": options.python_spaces_to_tabs,
            "python_tabs_to_spaces": options.python_tabs_to_spaces,
            "yaml_to_compact_json": options.yaml_to_compact_json,
            "json_to_yaml": options.json_to_yaml,
            "strip_leading_whitespace": options.strip_leading_whitespace,
            "on_error": on_error,
            "root_prefixes": self.root_prefixes,
        }
        if stream is not None:
            return write_dump_stream(files, stream, **kwargs)
        if output is None:
            raise ValueError("output path is required when stream is not provided")
        return write_dump_atomic(files, output, **kwargs)

    @staticmethod
    def restore(dump: Path, target: Path, *, overwrite: bool = False) -> int:
        return restore_dump(dump, target, overwrite=overwrite)

    def checksum(self, source_file: SourceFile) -> str:
        if not self.use_cache:
            return compute_checksum(source_file.path)
        with Cache(self.cache_path) as cache:
            return cache.checksum_for(source_file.path)


def transform_support_counts(engine: SiftEngine) -> dict[str, tuple[int, int]]:
    """Return each transform's supported-file count and selection total."""
    if hasattr(engine, "selection_stats"):
        return engine.selection_stats().transform_counts_dict()
    from .core.transforms import TRANSFORM_OPERATIONS, supported_transform_operations

    selected = engine.selected_files() if engine.selection else []
    total = len(selected)
    if total == 0:
        return {operation: (0, 0) for operation in TRANSFORM_OPERATIONS}

    if not hasattr(engine, "_transform_support_cache") or engine._transform_support_cache is None:
        engine._transform_support_cache = {}
    cache = engine._transform_support_cache

    counts = {operation: 0 for operation in TRANSFORM_OPERATIONS}
    for source_file in selected:
        ops = cache.get(source_file.identity)
        if ops is None:
            ops = supported_transform_operations(source_file.path)
            cache[source_file.identity] = ops
        for operation in ops:
            counts[operation] += 1

    return {operation: (counts[operation], total) for operation in TRANSFORM_OPERATIONS}
