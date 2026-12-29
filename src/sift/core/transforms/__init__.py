"""Stable transformation API with implementations grouped by language/format."""

from .c_style import (
    C_STYLE_COMMENT_OPTIONS,
    remove_c_style_comments,
)
from .common import blank_comment_byte_spans, blank_comment_spans
from .dispatch import (
    TRANSFORM_OPERATIONS,
    operation_support_reason,
    remove_comments_for_file,
    remove_docs_for_file,
    supported_transform_operations,
    validate_comment_support,
    validate_doc_support,
)
from .json_transform import compact_json
from .yaml_transform import json_to_yaml, yaml_to_compact_json
from .kotlin import (
    KOTLIN_EXTENSIONS,
    get_kotlin_parser,
    remove_kotlin_comments,
    remove_kotlin_doc_comments,
)
from .pipeline import prepare_content
from .python import (
    PYTHON_EXTENSIONS,
    python_spaces_to_tabs,
    python_tabs_to_spaces,
    remove_python_comments,
    remove_python_docstrings,
)
from .rust import remove_rust_doc_comments
from .whitespace import (
    LEADING_WHITESPACE_RE,
    STRIP_UNSAFE_EXTENSIONS,
    STRIP_UNSAFE_FILENAMES,
    strip_is_unsafe,
)

__all__ = [
    "C_STYLE_COMMENT_OPTIONS",
    "KOTLIN_EXTENSIONS",
    "LEADING_WHITESPACE_RE",
    "PYTHON_EXTENSIONS",
    "STRIP_UNSAFE_EXTENSIONS",
    "STRIP_UNSAFE_FILENAMES",
    "TRANSFORM_OPERATIONS",
    "blank_comment_byte_spans",
    "blank_comment_spans",
    "compact_json",
    "get_kotlin_parser",
    "json_to_yaml",
    "operation_support_reason",
    "prepare_content",
    "python_spaces_to_tabs",
    "python_tabs_to_spaces",
    "remove_c_style_comments",
    "remove_comments_for_file",
    "remove_docs_for_file",
    "remove_kotlin_comments",
    "remove_kotlin_doc_comments",
    "remove_python_comments",
    "remove_python_docstrings",
    "remove_rust_doc_comments",
    "strip_is_unsafe",
    "supported_transform_operations",
    "validate_comment_support",
    "validate_doc_support",
    "yaml_to_compact_json",
]
