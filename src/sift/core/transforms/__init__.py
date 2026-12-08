"""Stable transformation API with implementations grouped by language/format."""

from .common import blank_comment_byte_spans, blank_comment_spans
from .c_style import (
    C_STYLE_COMMENT_OPTIONS,
    _skip_cpp_raw_string,
    remove_c_style_comments,
)
from .dispatch import (
    remove_comments_for_file,
    remove_docs_for_file,
    validate_comment_support,
    validate_doc_support,
)
from .json_transform import _reject_json_constant, compact_json
from .kotlin import (
    KOTLIN_EXTENSIONS,
    _kotlin_available,
    get_kotlin_parser,
    remove_kotlin_comments,
    remove_kotlin_doc_comments,
)
from .lexical import _skip_quoted_literal
from .pipeline import prepare_content
from .python import (
    PYTHON_EXTENSIONS,
    remove_python_comments,
    remove_python_docstrings,
)
from .rust import (
    _skip_rust_char_literal,
    _skip_rust_raw_string,
    remove_rust_doc_comments,
)
from .whitespace import (
    LEADING_WHITESPACE_RE,
    STRIP_UNSAFE_EXTENSIONS,
    STRIP_UNSAFE_FILENAMES,
    strip_is_unsafe,
)
