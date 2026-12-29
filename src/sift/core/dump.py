"""Dump writing and error reporting."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO, cast

from ..markers import make_markers
from .files import SourceFile, _is_output_file, display_path
from .transforms import prepare_content

DEFAULT_FILE_FORMAT = "{opener}\n{content}{closer}\n"


@dataclass(frozen=True, slots=True)
class DumpError:
    path: Path
    message: str
    kind: str


@dataclass(frozen=True, slots=True)
class DumpResult:
    written: int
    errors: tuple[DumpError, ...] = ()


def write_dump_stream(
    files: Iterable[SourceFile],
    stream: TextIO,
    *,
    absolute_paths: bool = False,
    file_format: str = DEFAULT_FILE_FORMAT,
    remove_comments: bool = False,
    remove_docs: bool = False,
    compact_json_files: bool = False,
    python_spaces_to_tabs: bool = False,
    python_tabs_to_spaces: bool = False,
    yaml_to_compact_json: bool = False,
    json_to_yaml: bool = False,
    strip_leading_whitespace: bool = False,
    output_path: Path | None = None,
    on_error: Callable[[DumpError], None] | None = None,
    root_prefixes: dict[Path, str] | None = None,
) -> DumpResult:
    """Write selected files to a stream; collect non-fatal per-file errors.

    Unsupported operations are reported per file as ``unsupported_transform``
    and skipped without blocking other applicable operations. Transform errors
    (invalid JSON, Python syntax errors during Python transformations, or
    Kotlin syntax errors during Kotlin comment removal) are recorded as
    ``kind="transform"`` and the file is written unmodified. Read errors skip
    the file.
    """
    written = 0
    errors: list[DumpError] = []
    seen_paths: set[str] = set()

    def report(err: DumpError) -> None:
        errors.append(err)
        if on_error is not None:
            on_error(err)

    for source_file in files:
        if output_path is not None and _is_output_file(source_file, output_path):
            continue
        try:
            with source_file.path.open("r", encoding="utf-8", newline="") as source:
                original = source.read()
        except (OSError, UnicodeError) as exc:
            report(
                DumpError(
                    path=source_file.path,
                    message=f"cannot read source file: {exc}",
                    kind="read",
                )
            )
            continue

        def report_unsupported(
            operation: str,
            reason: str,
            *,
            source_file: SourceFile = source_file,
        ) -> None:
            report(
                DumpError(
                    path=source_file.path,
                    message=f"{operation} skipped: {reason}",
                    kind="unsupported_transform",
                )
            )

        try:
            content = prepare_content(
                original,
                source_file.path,
                remove_comments=remove_comments,
                remove_docs=remove_docs,
                compact_json_files=compact_json_files,
                python_spaces_to_tabs=python_spaces_to_tabs,
                python_tabs_to_spaces=python_tabs_to_spaces,
                yaml_to_compact_json=yaml_to_compact_json,
                json_to_yaml=json_to_yaml,
                strip_leading_whitespace=strip_leading_whitespace,
                on_unsupported=report_unsupported,
            )
        except ValueError as exc:
            report(
                DumpError(
                    path=source_file.path,
                    message=f"transform skipped: {exc}",
                    kind="transform",
                )
            )
            content = original

        display = display_path(source_file, absolute_paths, root_prefixes)
        if display in seen_paths:
            raise ValueError(
                f"Duplicate dump path detected: {display!r}. "
                "Ensure roots have unique names or use --absolute-paths."
            )
        seen_paths.add(display)

        opener, closer = make_markers(display, content)
        stream.write(
            file_format.format(
                path=display,
                content=content,
                end="END-SIFT",
                opener=opener,
                closer=closer,
            )
        )
        written += 1

    return DumpResult(written=written, errors=tuple(errors))


def write_dump_atomic(
    files: Iterable[SourceFile],
    output_path: Path,
    *,
    absolute_paths: bool = False,
    file_format: str = DEFAULT_FILE_FORMAT,
    remove_comments: bool = False,
    remove_docs: bool = False,
    compact_json_files: bool = False,
    python_spaces_to_tabs: bool = False,
    python_tabs_to_spaces: bool = False,
    yaml_to_compact_json: bool = False,
    json_to_yaml: bool = False,
    strip_leading_whitespace: bool = False,
    on_error: Callable[[DumpError], None] | None = None,
    root_prefixes: dict[Path, str] | None = None,
) -> DumpResult:
    output_path = output_path.expanduser().absolute()
    if output_path.exists() and output_path.is_dir():
        raise ValueError(f"output path is a directory: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as output:
            temporary_path = output.name
            result = write_dump_stream(
                files,
                cast(TextIO, cast(object, output)),
                absolute_paths=absolute_paths,
                file_format=file_format,
                remove_comments=remove_comments,
                remove_docs=remove_docs,
                compact_json_files=compact_json_files,
                python_spaces_to_tabs=python_spaces_to_tabs,
                python_tabs_to_spaces=python_tabs_to_spaces,
                yaml_to_compact_json=yaml_to_compact_json,
                json_to_yaml=json_to_yaml,
                strip_leading_whitespace=strip_leading_whitespace,
                output_path=output_path,
                on_error=on_error,
                root_prefixes=root_prefixes,
            )
        os.replace(temporary_path, output_path)
        return result
    except Exception:
        if temporary_path is not None:
            with suppress(OSError):
                os.unlink(temporary_path)
        raise
