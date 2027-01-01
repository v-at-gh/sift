"""Filesystem scanning and cache lifecycle for :class:`SiftEngine`."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

from .cache import Cache, default_cache_path
from .core import SourceFile, collect_files
from .filters import SelectionModel, ViewQuery

if TYPE_CHECKING:
    from .engine import ScanOptions

logger = logging.getLogger("sift")


class ScanMixin:
    if TYPE_CHECKING:
        roots: list[Path]
        use_cache: bool
        cache_path: Path | None
        files: list[SourceFile]
        view: ViewQuery | None
        selection: SelectionModel | None

    def scan(self, options: ScanOptions) -> list[SourceFile]:
        cache = None
        if self.use_cache:
            resolved_cache_path = (
                Path(self.cache_path) if self.cache_path is not None else default_cache_path()
            )
            logger.debug("cache enabled, path=%s", resolved_cache_path)
            try:
                cache = Cache(self.cache_path)
                cache.begin_scan()
                logger.debug("cache loaded: %s", cache.path)
            except RuntimeError as e:
                if "schema version" in str(e).lower():
                    target_path = (
                        Path(self.cache_path)
                        if self.cache_path is not None
                        else default_cache_path()
                    )
                    logger.warning(
                        "Cache schema mismatch (%s); deleting and rebuilding: %s",
                        e,
                        target_path,
                    )
                    try:
                        target_path.unlink(missing_ok=True)
                        cache = Cache(self.cache_path)
                        cache.begin_scan()
                        logger.info("Cache rebuilt: %s", cache.path)
                    except (OSError, sqlite3.Error, RuntimeError) as e2:
                        logger.warning("Cache rebuild failed: %s", e2)
                        cache = None
                else:
                    logger.warning("Cache init failed (runtime): %s", e)
                    cache = None
            except OSError as e:
                logger.warning("Cache unavailable (filesystem): %s", e)
                cache = None
            except sqlite3.Error as e:
                logger.warning("Cache init failed (database): %s", e)
                cache = None
        else:
            logger.info("cache disabled (config)")

        try:
            self.files = collect_files(
                self.roots,
                include_patterns=options.include_patterns,
                exclude_patterns=options.exclude_patterns,
                exclude_dir_patterns=options.exclude_dir_patterns,
                cache=cache,
                respect_gitignore=options.respect_gitignore,
                cancel_check=options.cancel_check,
            )
            if cache is not None:
                cache.prune()
                cache.commit()
        except InterruptedError:
            logger.info("Scan cancelled by user; cache commit skipped.")
            raise
        finally:
            if cache is not None:
                cache.close()
        self.view = ViewQuery.from_files(self.files)
        self.selection = SelectionModel(self.files)
        return self.files
