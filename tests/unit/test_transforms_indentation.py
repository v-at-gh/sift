from __future__ import annotations

import pytest

from sift.core.transforms import (
    python_spaces_to_tabs,
    python_tabs_to_spaces,
)


def test_spaces_to_tabs_basic() -> None:
    src = "def foo():\n    x = 1\n        y = 2\n"
    res = python_spaces_to_tabs(src)
    assert res == "def foo():\n\tx = 1\n\t\ty = 2\n"


def test_tabs_to_spaces_basic() -> None:
    src = "def foo():\n\tx = 1\n\t\ty = 2\n"
    res = python_tabs_to_spaces(src)
    assert res == "def foo():\n    x = 1\n        y = 2\n"


def test_spaces_to_tabs_preserves_docstring() -> None:
    src = 'def foo():\n    """\n    Indented content\n        more indented\n    """\n    x = 1\n'
    res = python_spaces_to_tabs(src)
    assert (
        res == 'def foo():\n\t"""\n    Indented content\n        more indented\n    """\n\tx = 1\n'
    )


def test_spaces_to_tabs_preserves_multiline_string() -> None:
    src = 'def foo():\n    s = """\n    line 1\n        line 2\n    """\n    x = 1\n'
    res = python_spaces_to_tabs(src)
    assert res == 'def foo():\n\ts = """\n    line 1\n        line 2\n    """\n\tx = 1\n'


def test_spaces_to_tabs_preserves_multiline_fstring() -> None:
    src = 'def foo():\n    s = f"""\n    hello {name}\n        indented inside fstring\n    """\n    x = 1\n'
    res = python_spaces_to_tabs(src)
    assert (
        res
        == 'def foo():\n\ts = f"""\n    hello {name}\n        indented inside fstring\n    """\n\tx = 1\n'
    )


def test_spaces_to_tabs_preserves_tab_in_single_line_string() -> None:
    src = 'def foo():\n    x = "a\\tb"\n    y = 2\n'
    res = python_spaces_to_tabs(src)
    assert res == 'def foo():\n\tx = "a\\tb"\n\ty = 2\n'


def test_tabs_to_spaces_preserves_docstring() -> None:
    src = 'def foo():\n\t"""\n    Indented content\n    """\n\tx = 1\n'
    res = python_tabs_to_spaces(src)
    assert res == 'def foo():\n    """\n    Indented content\n    """\n    x = 1\n'


def test_spaces_to_tabs_roundtrip() -> None:
    original = (
        "class Test:\n    def method(self):\n        x = 1\n        if x:\n            pass\n"
    )
    t = python_spaces_to_tabs(original)
    r = python_tabs_to_spaces(t)
    assert r == original


def test_tabs_to_spaces_roundtrip() -> None:
    original = "class Test:\n\tdef method(self):\n\t\tx = 1\n"
    s = python_tabs_to_spaces(original)
    t = python_spaces_to_tabs(s)
    assert t == original


def test_spaces_to_tabs_crlf_preserved() -> None:
    src = "def foo():\r\n    x = 1\r\n"
    res = python_spaces_to_tabs(src)
    assert res == "def foo():\r\n\tx = 1\r\n"


def test_spaces_to_tabs_empty_file() -> None:
    assert python_spaces_to_tabs("") == ""
    assert python_tabs_to_spaces("") == ""


def test_spaces_to_tabs_no_indentation() -> None:
    src = "x = 1\ny = 2\n"
    assert python_spaces_to_tabs(src) == src
    assert python_tabs_to_spaces(src) == src


def test_spaces_to_tabs_syntax_error() -> None:
    with pytest.raises(ValueError, match="cannot safely tokenize Python source"):
        python_spaces_to_tabs("def broken(:\n    pass\n")


def test_spaces_to_tabs_invalid_indentation_raises_value_error() -> None:
    with pytest.raises(ValueError, match="cannot safely tokenize Python source"):
        python_spaces_to_tabs("def foo():\n    x = 1\n  y = 2\n")


def test_spaces_to_tabs_continuation_line() -> None:
    src = "def foo():\n    x = a + \\\n        b\n"
    res = python_spaces_to_tabs(src)
    assert res == "def foo():\n\tx = a + \\\n\t\tb\n"


def test_spaces_to_tabs_bom_preserved() -> None:
    src = "\ufeffdef foo():\n    x = 1\n"
    res = python_spaces_to_tabs(src)
    assert res.startswith("\ufeff")
    assert "\tx = 1" in res


def test_spaces_to_tabs_utf8_content() -> None:
    src = "# Привет\ndef привет():\n    print('мир')\n"
    res = python_spaces_to_tabs(src)
    assert "\tprint('мир')" in res
