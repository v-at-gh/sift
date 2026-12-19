from __future__ import annotations

import logging
import os
from pathlib import Path
import pytest

from sift.logging_utils import setup_debug_logging, log_phase, FlushingRotatingFileHandler


def test_debug_logging_disabled_is_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SIFT_DEBUG", raising=False)
    # Reset state
    import sift.logging_utils
    sift.logging_utils._logging_initialized = False

    res = setup_debug_logging()
    assert res is None


def test_debug_logging_enabled_creates_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    log_file = tmp_path / "test-debug.log"
    monkeypatch.setenv("SIFT_DEBUG", "1")
    monkeypatch.setenv("SIFT_DEBUG_LOG", str(log_file))

    import sift.logging_utils
    sift.logging_utils._logging_initialized = False

    # Clear handlers on sift logger
    logger = logging.getLogger("sift")
    logger.handlers.clear()

    res = setup_debug_logging()
    assert res == log_file
    assert log_file.exists()

    logger.debug("test debug message")
    content = log_file.read_text(encoding="utf-8")
    assert "test debug message" in content


def test_log_phase_no_overhead_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = logging.getLogger("sift.test.disabled")
    logger.setLevel(logging.INFO) # DEBUG is disabled

    perf_counter_called = False
    class MockPerfCounter:
        def __call__(self):
            nonlocal perf_counter_called
            perf_counter_called = True
            return 0.0

    import time
    monkeypatch.setattr(time, "perf_counter", MockPerfCounter())

    with log_phase("test_phase", logger):
        pass

    assert not perf_counter_called


def test_setup_debug_logging_idempotent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    log_file = tmp_path / "test-debug-idempotent.log"
    monkeypatch.setenv("SIFT_DEBUG", "true")
    monkeypatch.setenv("SIFT_DEBUG_LOG", str(log_file))

    import sift.logging_utils
    sift.logging_utils._logging_initialized = False
    logging.getLogger("sift").handlers.clear()

    path1 = setup_debug_logging()
    path2 = setup_debug_logging()
    assert path1 == path2

    logger = logging.getLogger("sift")
    handlers = [h for h in logger.handlers if isinstance(h, FlushingRotatingFileHandler)]
    assert len(handlers) == 1


def test_debug_env_zero_disables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIFT_DEBUG", "0")
    import sift.logging_utils
    sift.logging_utils._logging_initialized = False
    assert setup_debug_logging() is None


def test_toggle_file_emits_debug_log(sample_tree: Path, isolated_home: Path, caplog: pytest.LogCaptureFixture) -> None:
    from sift.engine import SiftEngine, ScanOptions
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*.py"]))
    f = engine.visible_files()[0]

    with caplog.at_level(logging.DEBUG, logger="sift.engine_selection"):
        engine.toggle_file(f)

    assert any("toggle_file path=" in record.message for record in caplog.records)
