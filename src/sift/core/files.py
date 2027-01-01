"""File discovery, path utilities, and binary detection."""

from __future__ import annotations

import fnmatch
import os
import stat as _stat
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ..cache import Cache
from .gitignore import GitIgnoreFilter

DEFAULT_EXCLUDE_DIRS = [
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".gradle",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "build",
    "dist",
    "target",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "site-packages",
]
DEFAULT_TUI_EXCLUDE_DIRS = DEFAULT_EXCLUDE_DIRS


@dataclass(frozen=True, slots=True)
class SourceFile:
    """A discovered file and its path relative to the root that found it."""

    path: Path
    root: Path
    relative_path: str
    size: int = 0
    mtime_ns: int = 0
    ctime_ns: int = 0
    extension: str = field(init=False)
    identity: str = field(init=False)
    _ancestors: tuple[Path, ...] | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "extension", self.path.suffix.lower())
        object.__setattr__(self, "identity", os.path.abspath(self.path))

    @property
    def ancestors(self) -> tuple[Path, ...]:
        anc = self._ancestors
        if anc is None:
            ancestor_list = []
            curr = self.path.parent
            while True:
                ancestor_list.append(curr)
                if curr == self.root or curr.parent == curr:
                    break
                curr = curr.parent
            anc = tuple(ancestor_list)
            object.__setattr__(self, "_ancestors", anc)
        return anc


def validate_roots(raw_roots: Iterable[str | Path]) -> list[Path]:
    roots: list[Path] = []
    for raw_root in raw_roots:
        root = Path(raw_root).expanduser().absolute()
        if not root.exists():
            raise ValueError(f"source path does not exist: {root}")
        if not root.is_dir():
            raise ValueError(f"source path is not a directory: {root}")
        roots.append(root)
    if not roots:
        raise ValueError("at least one source directory is required")
    return roots


def parse_patterns(values: list[str] | None) -> list[str]:
    patterns: list[str] = []
    for value in values or []:
        value = value.strip()
        if value.startswith("{") and value.endswith("}"):
            value = value[1:-1]
        patterns.extend(item.strip() for item in value.split(",") if item.strip())
    return patterns


def expand_format_escapes(value: str) -> str:
    replacements = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}
    result: list[str] = []
    i = 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value) and value[i + 1] in replacements:
            result.append(replacements[value[i + 1]])
            i += 2
        else:
            result.append(value[i])
            i += 1
    return "".join(result)


def glob_matches(name: str, relative_path: str, patterns: Iterable[str]) -> bool:
    for pattern in patterns:
        candidate = relative_path if "/" in pattern else name
        if fnmatch.fnmatchcase(candidate, pattern):
            return True
    return False


def collect_files(
    roots: list[Path],
    output_path: Path | None = None,
    include_patterns: list[str] | None = None,
    exclude_patterns: list[str] | None = None,
    exclude_dir_patterns: list[str] | None = None,
    cache: Cache | None = None,
    respect_gitignore: bool = True,
    cancel_check: Callable[[], bool] | None = None,
) -> list[SourceFile]:
    if not include_patterns:
        include_patterns = ["*"]
    exclude_patterns = exclude_patterns or []
    exclude_dir_patterns = exclude_dir_patterns or []

    files: list[SourceFile] = []
    seen: set[str] = set()
    output_absolute = os.path.abspath(output_path) if output_path is not None else None
    try:
        output_resolved = output_path.resolve() if output_path is not None else None
    except OSError:
        output_resolved = output_path

    gitignore_filters = {
        root: GitIgnoreFilter(root) if respect_gitignore else None for root in roots
    }

    def walk(root: Path, directory: Path) -> None:
        if cancel_check is not None and cancel_check():
            raise InterruptedError("scan cancelled")
        try:
            with os.scandir(directory) as iterator:
                entries = list(iterator)
        except OSError as exc:
            raise OSError(f"cannot read directory {directory}: {exc}") from exc

        gi_filter = gitignore_filters.get(root)

        for entry in entries:
            path = Path(entry.path)
            relative = path.relative_to(root).as_posix()
            try:
                st = entry.stat(follow_symlinks=False)
            except OSError as exc:
                raise OSError(f"cannot stat {path}: {exc}") from exc

            if _stat.S_ISDIR(st.st_mode):
                if gi_filter is not None and gi_filter.match(path, is_dir=True):
                    continue
                if not glob_matches(entry.name, relative, exclude_dir_patterns):
                    walk(root, path)
                continue

            if not _stat.S_ISREG(st.st_mode):
                continue
            if gi_filter is not None and gi_filter.match(path, is_dir=False):
                continue
            if glob_matches(entry.name, relative, exclude_patterns):
                continue
            if not glob_matches(entry.name, relative, include_patterns):
                continue

            absolute = os.path.abspath(path)
            if output_absolute is not None and absolute == output_absolute:
                continue
            if output_resolved is not None:
                try:
                    if path.resolve() == output_resolved:
                        continue
                except OSError:
                    pass

            if absolute not in seen:
                seen.add(absolute)
                if cache is not None:
                    cache.record_stat(absolute, st)
                files.append(
                    SourceFile(
                        path=path,
                        root=root,
                        relative_path=relative,
                        size=st.st_size,
                        mtime_ns=st.st_mtime_ns,
                        ctime_ns=st.st_ctime_ns,
                    )
                )

    for root in roots:
        if glob_matches(root.name, ".", exclude_dir_patterns):
            continue
        walk(root, root)
    return files


def is_binary(path: Path, probe_size: int = 8192) -> bool:
    try:
        with path.open("rb") as handle:
            chunk = handle.read(probe_size)
    except OSError:
        return False
    return b"\x00" in chunk


def compute_root_prefixes(roots: list[Path]) -> dict[Path, str]:
    if len(roots) <= 1:
        return {roots[0]: ""} if roots else {}

    names = [r.name for r in roots]
    # Fast path: unique names, no empty strings
    if len(names) == len(set(names)) and all(names):
        return {r: r.name for r in roots}

    # Fallback: common ancestor
    try:
        common = Path(os.path.commonpath([str(r) for r in roots]))
        if common in roots:
            common = common.parent
        return {
            r: r.relative_to(common).as_posix() if r != common else r.name or "root" for r in roots
        }
    except ValueError:
        # Fallback for different drives (Windows)
        return {r: r.name or "root" for r in roots}


def display_path(
    source_file: SourceFile,
    absolute_paths: bool = False,
    root_prefixes: dict[Path, str] | None = None,
) -> str:
    if absolute_paths:
        return str(source_file.path)
    prefix = (root_prefixes or {}).get(source_file.root, "")
    if prefix:
        return f"{prefix}/{source_file.relative_path}"
    return source_file.relative_path


def _is_output_file(source_file: SourceFile, output_path: Path) -> bool:
    try:
        return source_file.path.resolve() == output_path.resolve()
    except OSError:
        return os.path.abspath(source_file.path) == os.path.abspath(output_path)
