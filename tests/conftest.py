"""Shared fixtures: hermetic HOME/XDG and a deterministic sample tree."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path

import pytest

from sift.logging_utils import TRACE


@pytest.fixture(autouse=True)
def _isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Autouse: isolate HOME/XDG for every test (no chdir)."""
    home = tmp_path / "home"
    config = home / ".config"
    cache = home / ".cache"
    home.mkdir()
    config.mkdir()
    cache.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    for name in ("SIFT_SCAN_PRESETS", "SIFT_CACHE_PATH", "SIFT_NO_CACHE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def isolated_home(tmp_path: Path, _isolated_env, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME/XDG (via _isolated_env) + cwd isolation."""
    monkeypatch.chdir(tmp_path)  # no repo .sift.toml
    return tmp_path / "home"


@pytest.fixture
def sample_tree(tmp_path: Path) -> Path:
    """Small known tree: 3 .py in /, 1 .py in sub/, 1 .txt, 1 .py in ignored/."""
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("print('a')\n", encoding="utf-8")
    (root / "b.py").write_text("print('b')\n", encoding="utf-8")
    (root / "notes.txt").write_text("hello\n", encoding="utf-8")
    sub = root / "sub"
    sub.mkdir()
    (sub / "c.py").write_text("print('c')\n", encoding="utf-8")
    ignored = root / "ignored"
    ignored.mkdir()
    (ignored / "d.py").write_text("print('d')\n", encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def _isolated_sift_logger():
    """Remove sift logger handlers after each test.

    LogPane registers a RotatingFileHandler at mount but does not remove it
    at unmount; without this fixture, handlers leak across test files (each
    test gets a fresh XDG_CACHE_HOME, so paths differ and the idempotence
    guard in LogPane._setup_logging doesn't fire).
    """
    logger = logging.getLogger("sift")
    yield
    for handler in list(logger.handlers):
        with suppress(Exception):
            handler.close()
        logger.removeHandler(handler)


@pytest.fixture
def trace_records() -> Iterator[list[logging.LogRecord]]:
    """Capture TRACE and DEBUG records emitted by sift loggers."""
    logger = logging.getLogger("sift")
    old_level = logger.level
    records: list[logging.LogRecord] = []

    class Collector(logging.Handler):
        def __init__(self) -> None:
            super().__init__(level=TRACE)

        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = Collector()
    logger.setLevel(TRACE)
    logger.addHandler(handler)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Automatically apply unit, integration, or tui markers based on directory."""
    for item in items:
        path = str(item.fspath)
        if "tests/unit" in path:
            item.add_marker(pytest.mark.unit)
        elif "tests/integration" in path:
            item.add_marker(pytest.mark.integration)
        elif "tests/tui" in path:
            item.add_marker(pytest.mark.tui)
