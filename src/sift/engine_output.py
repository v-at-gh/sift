"""Dump, restore, checksum, and transform support operations."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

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


class OutputMixin:
    def get_display_path(
        self, source_file: SourceFile, absolute_paths: bool = False
    ) -> str:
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
        kwargs = dict(
            absolute_paths=options.absolute_paths,
            file_format=options.file_format,
            remove_comments=options.remove_comments,
            remove_docs=options.remove_docs,
            compact_json_files=options.compact_json_files,
            strip_leading_whitespace=options.strip_leading_whitespace,
            on_error=on_error,
            root_prefixes=self.root_prefixes,
        )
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
    from .core import (
        C_STYLE_COMMENT_OPTIONS,
        KOTLIN_EXTENSIONS,
        PYTHON_EXTENSIONS,
        _kotlin_available,
        strip_is_unsafe,
    )

    selected = engine.selected_files() if engine.selection else []
    total = len(selected)
    if total == 0:
        return {
            name: (0, 0)
            for name in (
                "remove_comments",
                "remove_docs",
                "compact_json",
                "strip_leading_whitespace",
            )
        }

    kotlin_ok = _kotlin_available()
    n_comments = n_docs = n_json = n_strip = 0
    for source_file in selected:
        extension = source_file.extension
        if (
            extension in PYTHON_EXTENSIONS
            or (extension in KOTLIN_EXTENSIONS and kotlin_ok)
            or (extension in C_STYLE_COMMENT_OPTIONS)
        ):
            n_comments += 1
        if (
            extension in PYTHON_EXTENSIONS
            or (extension in KOTLIN_EXTENSIONS and kotlin_ok)
            or (
                extension == ".rs"
                or (extension in C_STYLE_COMMENT_OPTIONS and extension != ".go")
            )
        ):
            n_docs += 1
        if extension == ".json":
            n_json += 1
        if not strip_is_unsafe(source_file.path):
            n_strip += 1

    return {
        "remove_comments": (n_comments, total),
        "remove_docs": (n_docs, total),
        "compact_json": (n_json, total),
        "strip_leading_whitespace": (n_strip, total),
    }
