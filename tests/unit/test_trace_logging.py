from __future__ import annotations

import logging
from pathlib import Path

import pytest

from sift.logging_utils import (
    TRACE,
    FlushingRotatingFileHandler,
    parse_debug_level,
    setup_debug_logging,
)
from sift.tui.cli import build_parser


@pytest.mark.parametrize(
    ("input_val", "expected"),
    [
        ("1", logging.DEBUG),
        ("true", logging.DEBUG),
        ("yes", logging.DEBUG),
        ("on", logging.DEBUG),
        ("debug", logging.DEBUG),
        ("DEBUG", logging.DEBUG),
        ("trace", TRACE),
        ("TRACE", TRACE),
        ("0", None),
        ("false", None),
        ("off", None),
        ("", None),
        (None, None),
        ("garbage", logging.DEBUG),
    ],
)
def test_parse_debug_level_all_values(input_val: str | None, expected: int | None) -> None:
    assert parse_debug_level(input_val) == expected


def test_cli_debug_flag_no_value() -> None:
    parser = build_parser()
    args = parser.parse_args(["--debug"])
    assert args.debug == "debug"
    assert parse_debug_level(args.debug) == logging.DEBUG


def test_cli_debug_flag_equals_debug() -> None:
    parser = build_parser()
    args = parser.parse_args(["--debug=debug"])
    assert args.debug == "debug"
    assert parse_debug_level(args.debug) == logging.DEBUG


def test_cli_debug_flag_equals_trace() -> None:
    parser = build_parser()
    args = parser.parse_args(["--debug=trace"])
    assert args.debug == "trace"
    assert parse_debug_level(args.debug) == TRACE


def test_cli_debug_flag_equals_1() -> None:
    parser = build_parser()
    args = parser.parse_args(["--debug=1"])
    assert args.debug == "1"
    assert parse_debug_level(args.debug) == logging.DEBUG


def test_env_sift_debug_trace(monkeypatch: pytest.MonkeyPatch, isolated_home: Path) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "trace")
    path = setup_debug_logging()
    assert path is not None
    logger = logging.getLogger("sift")
    assert logger.level == TRACE


def test_env_sift_debug_1(monkeypatch: pytest.MonkeyPatch, isolated_home: Path) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "1")
    path = setup_debug_logging()
    assert path is not None
    logger = logging.getLogger("sift")
    assert logger.level == logging.DEBUG


def test_env_sift_debug_off(monkeypatch: pytest.MonkeyPatch, isolated_home: Path) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "0")
    path = setup_debug_logging()
    assert path is None
    logger = logging.getLogger("sift")
    assert not any(isinstance(h, FlushingRotatingFileHandler) for h in logger.handlers)


def test_flag_overrides_env(monkeypatch: pytest.MonkeyPatch, isolated_home: Path) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "0")
    path = setup_debug_logging("trace")
    assert path is not None
    logger = logging.getLogger("sift")
    assert logger.level == TRACE


def test_trace_level_below_debug() -> None:
    assert TRACE < logging.DEBUG
    logger = logging.getLogger("sift_test_trace")
    logger.setLevel(TRACE)
    assert logger.isEnabledFor(TRACE)
    assert logger.isEnabledFor(logging.DEBUG)


def test_setup_idempotent_with_trace(monkeypatch: pytest.MonkeyPatch, isolated_home: Path) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "trace")
    path1 = setup_debug_logging()
    logger = logging.getLogger("sift")
    count1 = sum(1 for h in logger.handlers if isinstance(h, FlushingRotatingFileHandler))
    path2 = setup_debug_logging("trace")
    count2 = sum(1 for h in logger.handlers if isinstance(h, FlushingRotatingFileHandler))
    assert path1 == path2
    assert count1 == count2 == 1
