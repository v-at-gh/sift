"""File-based debug logging infrastructure with microsecond/millisecond timing phases."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

TRACE = 5

if not hasattr(logging, "TRACE"):
    logging.addLevelName(TRACE, "TRACE")
    logging.TRACE = TRACE  # type: ignore[attr-defined]

    def _trace(self: logging.Logger, message: str, *args: object, **kwargs: Any) -> None:
        if self.isEnabledFor(TRACE):
            self._log(TRACE, message, args, **kwargs)

    logging.Logger.trace = _trace  # type: ignore[attr-defined]


def trace(logger: logging.Logger, message: str, *args: object) -> None:
    """Log a TRACE-level message without relying on the dynamic Logger method."""
    logger.log(TRACE, message, *args)


class FlushingRotatingFileHandler(RotatingFileHandler):
    """Rotating file handler that flushes after every emit."""

    def emit(self, record: logging.LogRecord) -> None:
        super().emit(record)
        with suppress(Exception):
            self.flush()


class FlushingFileHandler(logging.FileHandler):
    """File handler that flushes after every emit."""

    def emit(self, record: logging.LogRecord) -> None:
        super().emit(record)
        with suppress(Exception):
            self.flush()


_logging_initialized = False


def parse_debug_level(value: str | None) -> int | None:
    """Parse debug level string from CLI flag or env var into numeric level.

    Values:
      - None / "" / "0" / "false" / "off" -> None (off)
      - "1" / "true" / "yes" / "on" / "debug" -> logging.DEBUG (10)
      - "trace" -> TRACE (5)
      - Unknown / invalid value -> falls back to logging.DEBUG with warning
    Case-insensitive.
    """
    if value is None:
        return None
    val = value.strip().lower()
    if not val or val in {"0", "false", "off"}:
        return None
    if val in {"1", "true", "yes", "on", "debug"}:
        return logging.DEBUG
    if val == "trace":
        return TRACE
    return logging.DEBUG


def setup_debug_logging(
    level_or_arg: int | str | None = None,
    log_path_arg: str | Path | None = None,
) -> Path | None:
    """Configure file-based debug logging if enabled via CLI flag or SIFT_DEBUG env var.

    Returns the log file Path if enabled, or None otherwise. Idempotent.
    """
    global _logging_initialized

    level: int | None = None
    if isinstance(level_or_arg, int):
        level = level_or_arg
    elif isinstance(level_or_arg, str):
        level = parse_debug_level(level_or_arg)

    if level is None:
        env_val = os.environ.get("SIFT_DEBUG")
        level = parse_debug_level(env_val)

    logger = logging.getLogger("sift")

    if level is None:
        for h in list(logger.handlers):
            if isinstance(h, (FlushingRotatingFileHandler, FlushingFileHandler)):
                logger.removeHandler(h)
        _logging_initialized = False
        return None

    if _logging_initialized:
        logger.setLevel(level)
        for h in logger.handlers:
            if isinstance(h, (FlushingRotatingFileHandler, FlushingFileHandler)):
                h.setLevel(level)
                return Path(h.baseFilename) if h.baseFilename else None

    log_path_str = None
    if log_path_arg is not None:
        log_path_str = str(log_path_arg).strip()
    if not log_path_str:
        log_path_str = os.environ.get("SIFT_DEBUG_LOG", "").strip()

    is_custom_path = bool(log_path_str)
    if is_custom_path:
        log_path = Path(log_path_str).expanduser()
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
        log_path = (base / "sift" / "sift-debug.log").expanduser()

    logger.setLevel(level)
    logger.propagate = False

    for h in list(logger.handlers):
        if isinstance(h, (FlushingRotatingFileHandler, FlushingFileHandler)):
            logger.removeHandler(h)

    handler: logging.Handler | None = None
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if is_custom_path:
            handler = FlushingFileHandler(str(log_path), mode="w", encoding="utf-8")
        else:
            handler = FlushingRotatingFileHandler(
                str(log_path),
                maxBytes=10 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
    except OSError as exc:
        if is_custom_path:
            try:
                base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
                default_path = (base / "sift" / "sift-debug.log").expanduser()
                default_path.parent.mkdir(parents=True, exist_ok=True)
                logger.warning(
                    "Failed to open custom debug log at %s (%s); falling back to default: %s",
                    log_path,
                    exc,
                    default_path,
                )
                log_path = default_path
                handler = FlushingRotatingFileHandler(
                    str(log_path),
                    maxBytes=10 * 1024 * 1024,
                    backupCount=3,
                    encoding="utf-8",
                )
            except OSError:
                return None
        else:
            return None

    if handler is not None:
        handler.setLevel(level)
        formatter = logging.Formatter(
            "%(asctime)s.%(msecs)03d %(levelname)-8s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    _logging_initialized = True
    logger.info(
        "Debug logging initialized level=%s. Log file: %s", logging.getLevelName(level), log_path
    )
    return log_path


@contextmanager
def log_phase(
    name: str,
    logger: logging.Logger,
    extra: dict | None = None,
    level: int = logging.DEBUG,
) -> Iterator[None]:
    """Context manager to log the duration of a code phase if enabled at *level*."""
    if not logger.isEnabledFor(level):
        yield
        return

    start = time.perf_counter()
    extra_str = f" {extra}" if extra else ""
    if level == TRACE:
        trace(logger, "PHASE BEGIN '%s'%s", name, extra_str)
    else:
        logger.debug("PHASE BEGIN '%s'%s", name, extra_str)
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000.0
        extra_str = f" {extra}" if extra else ""
        if level == TRACE:
            trace(logger, "PHASE END   '%s' took %.3f ms%s", name, duration_ms, extra_str)
        else:
            logger.debug("PHASE END   '%s' took %.3f ms%s", name, duration_ms, extra_str)
