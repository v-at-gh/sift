"""Entry point for ``sift-tui``."""

from __future__ import annotations

import argparse
import os

from sift.logging_utils import setup_debug_logging

from ..config import apply_scan_cli_overrides, load_config
from ..core import validate_roots
from .app import SiftApp


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SIFT -- SIFT's Interactive File Trawler.")
    parser.add_argument(
        "directories",
        nargs="*",
        metavar="DIR",
        help="source roots (default: from config or current directory)",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=None,
        metavar="GLOB[,GLOB...]",
        help="only include matching files (repeatable; replaces config/preset includes)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=None,
        metavar="GLOB[,GLOB...]",
        help="exclude matching files (repeatable; replaces config/preset excludes)",
    )
    parser.add_argument(
        "--exclude-dir",
        action="append",
        default=None,
        metavar="GLOB[,GLOB...]",
        help="exclude matching directories (repeatable; replaces config/preset excludes)",
    )
    parser.add_argument(
        "--debug",
        nargs="?",
        const="debug",
        default=None,
        metavar="LEVEL",
        help="Enable debug logging (debug, trace). Logs to ~/.cache/sift/sift-debug.log or SIFT_DEBUG_LOG.",
    )
    parser.add_argument(
        "--debug-log",
        type=str,
        default=None,
        metavar="PATH",
        help="Write debug log to PATH (default: ~/.cache/sift/sift-debug.log). "
        "Custom path truncates on start and disables rotation.",
    )
    parser.add_argument(
        "--no-gitignore",
        action="store_true",
        help="Do not apply .gitignore rules when scanning files.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.debug is not None:
        os.environ["SIFT_DEBUG"] = args.debug
    if args.debug_log is not None:
        os.environ["SIFT_DEBUG_LOG"] = args.debug_log
    setup_debug_logging(args.debug, log_path_arg=args.debug_log)
    try:
        roots = validate_roots(args.directories) if args.directories else None
    except ValueError as exc:
        parser.error(str(exc))

    config = load_config()
    apply_scan_cli_overrides(
        config,
        include=args.include,
        exclude=args.exclude,
        exclude_dirs=args.exclude_dir,
        no_gitignore=args.no_gitignore,
    )

    SiftApp(roots, config=config).run()
    return 0
