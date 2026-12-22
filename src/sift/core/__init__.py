"""Core module aggregator (re-exports the public API)."""

from .dump import (
    DEFAULT_FILE_FORMAT,
    DumpError,
    DumpResult,
    write_dump_atomic,
    write_dump_stream,
)
from .files import (
    DEFAULT_EXCLUDE_DIRS,
    DEFAULT_TUI_EXCLUDE_DIRS,
    SourceFile,
    collect_files,
    compute_root_prefixes,
    display_path,
    expand_format_escapes,
    glob_matches,
    is_binary,
    parse_patterns,
    validate_roots,
)
from .transforms import (
    C_STYLE_COMMENT_OPTIONS,
    KOTLIN_EXTENSIONS,
    PYTHON_EXTENSIONS,
    compact_json,
    prepare_content,
    remove_comments_for_file,
    remove_docs_for_file,
    strip_is_unsafe,
    validate_comment_support,
    validate_doc_support,
)
from .transforms.kotlin import _kotlin_available as _kotlin_available

__all__ = [
    "C_STYLE_COMMENT_OPTIONS",
    "DEFAULT_EXCLUDE_DIRS",
    "DEFAULT_FILE_FORMAT",
    "DEFAULT_TUI_EXCLUDE_DIRS",
    "KOTLIN_EXTENSIONS",
    "PYTHON_EXTENSIONS",
    "DumpError",
    "DumpResult",
    "SourceFile",
    "collect_files",
    "compact_json",
    "compute_root_prefixes",
    "display_path",
    "expand_format_escapes",
    "glob_matches",
    "is_binary",
    "parse_patterns",
    "prepare_content",
    "remove_comments_for_file",
    "remove_docs_for_file",
    "strip_is_unsafe",
    "validate_comment_support",
    "validate_doc_support",
    "validate_roots",
    "write_dump_atomic",
    "write_dump_stream",
]
