"""File-based debug logging infrastructure with microsecond/millisecond timing phases."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

class FlushingRotatingFileHandler(RotatingFileHandler):
    """Rotating file handler that flushes after every emit."""
    def emit(self, record: logging.LogRecord) -> None:
        super().emit(record)
        try:
            self.flush()
        except Exception:
            pass

_logging_initialized = False

def setup_debug_logging() -> Path | None:
    """Configure file-based debug logging if SIFT_DEBUG is enabled.

    Returns the log file Path if enabled, or None otherwise. Idempotent.
    """
    global _logging_initialized
    debug_env = os.environ.get("SIFT_DEBUG", "").strip().lower()
    is_debug = debug_env in {"1", "true", "yes", "on"}
    logger = logging.getLogger("sift")

    if not is_debug:
        for h in list(logger.handlers):
            if isinstance(h, FlushingRotatingFileHandler):
                logger.removeHandler(h)
        _logging_initialized = False
        return None

    if _logging_initialized:
        for h in logger.handlers:
            if isinstance(h, FlushingRotatingFileHandler):
                return Path(h.baseFilename) if h.baseFilename else None

    log_path_str = os.environ.get("SIFT_DEBUG_LOG", "").strip()
    if log_path_str:
        log_path = Path(log_path_str).expanduser()
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
        log_path = (base / "sift" / "sift-debug.log").expanduser()

    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None

    logger = logging.getLogger("sift")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    has_handler = any(isinstance(h, FlushingRotatingFileHandler) for h in logger.handlers)
    if not has_handler:
        try:
            handler = FlushingRotatingFileHandler(
                str(log_path),
                maxBytes=10 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            handler.setLevel(logging.DEBUG)
            formatter = logging.Formatter(
                "%(asctime)s.%(msecs)03d %(levelname)-8s %(name)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        except OSError:
            return None

    _logging_initialized = True
    logger.info("Debug logging initialized. Log file: %s", log_path)
    return log_path

@contextmanager
def log_phase(name: str, logger: logging.Logger, extra: dict | None = None) -> Iterator[None]:
    """Context manager to log the duration of a code phase at DEBUG level if enabled.

    Zero overhead when DEBUG is disabled.
    """
    if not logger.isEnabledFor(logging.DEBUG):
        yield
        return

    start = time.perf_counter()
    extra_str = f" {extra}" if extra else ""
    logger.debug("PHASE BEGIN '%s'%s", name, extra_str)
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000.0
        logger.debug("PHASE END   '%s' took %.3f ms%s", name, duration_ms, extra_str)
