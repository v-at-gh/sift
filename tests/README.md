| [Русский](README.ru.md) |

***WARNING: This application is currently under active development (Alpha release).
Features may change, and bugs may exist.
Use with caution!***

# Test guide

## Running the suite

Run all tests or run specific categories using pytest markers:

```bash
# Run all tests (runs in parallel by default via pytest-xdist; use `-n 0` for sequential)
uv run pytest

# Run only fast unit tests
uv run pytest -m unit

# Run integration tests
uv run pytest -m integration

# Run TUI tests
uv run pytest -m tui
```

## Type checking

The test suite is fully type-checked using mypy:

```bash
uv run mypy tests
```

The dev group declares `pytest` and `pytest-asyncio` (`pyproject.toml:19-20`).

Async tests use `asyncio_mode = "auto"` and the Textual test pilot. The configuration is in `pyproject.toml:29-38`; tests start apps with `async with app.run_test() as pilot` and wait for workers with `await pilot.pause()` (`tui/test_tui_smoke.py`).

## Directory Structure

* `tests/unit/`: Pure logic unit tests for core modules (cache, config, engine, filters, markers, strip, core files, and collection). Fast execution.
* `tests/integration/`: End-to-end integration and CLI tests (CLI commands, restore operations, binary detection, roundtrip dumps).
* `tests/tui/`: Textual interactive TUI widget and application tests (actions, bindings, CLI, extensions, file table, file tree, format, log pane, preview, smoke).

## Fixtures

`isolated_home` redirects `HOME`, `USERPROFILE`, `XDG_CONFIG_HOME`, and `XDG_CACHE_HOME` into `tmp_path`. It clears `SIFT_SCAN_PRESETS`, `SIFT_CACHE_PATH`, and `SIFT_NO_CACHE`, then changes the current directory to `tmp_path` so project configuration and the developer's cache do not affect the test (`conftest.py:11-27`).

`sample_tree` creates the following files (`conftest.py:30-44`):

```text
src/
  a.py
  b.py
  notes.txt
  sub/
    c.py
  ignored/
    d.py
```

The autouse `_isolated_sift_logger` fixture removes logger handlers after each test. `LogPane` registers a rotating file handler on mount, so the fixture prevents those handlers from leaking between tests (`conftest.py:47-63`).

## Test map

This table names the test files that exercise each implementation area.

| Module or behavior                          | Test file                                                         | Covered behavior                                                                                                                            |
| ------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `cache.py`                                  | `unit/test_cache.py`                                              | Schema version, stat lookup, checksum reuse/invalidation, pruning, and digest values.                                                       |
| `core/files.py` file collection             | `unit/test_collect.py`                                            | Include/exclude matching, directory excludes, metadata, output exclusion, and symlinks.                                                     |
| `core/gitignore.py` gitignore rules         | `unit/test_gitignore.py`                                          | Parsing root and nested `.gitignore` files, negated patterns (`!`), pathspec matching, and `respect_gitignore` logic.                       |
| `core/transforms/` transformations          | `unit/test_strip.py`, `unit/test_transforms.py`                   | Language-specific comment/doc removal, JSON compaction, and whitespace safety.                                                              |
| `core/files.py` binary detection            | `integration/test_binary.py`                                      | Empty/text/binary files, probe window, and missing-file result.                                                                             |
| `cli.py`, `core/` package, restore dispatch | `integration/test_cli.py`                                         | Dump modes, invalid arguments, dry run, and CLI restore.                                                                                    |
| `core/transforms/` dispatch and errors      | `integration/test_transform_errors.py`                            | Mixed-format dispatch, unsupported-operation warnings, and per-file Python, Kotlin, and JSON syntax errors with original content preserved. |
| `config.py`                                 | `unit/test_config.py`                                             | Presets, config merge, environment overrides, and CLI override behavior.                                                                    |
| `engine.py` and `engine_*.py`               | `unit/test_engine.py`, integration and TUI engine callers         | Stable engine imports, view/selection initialization, count invalidation, directory metadata, dump, and restore behavior.                   |
| `filters.py`                                | `unit/test_filters.py`                                            | Expression parsing, glob matching, visibility, and selection operations.                                                                    |
| `markers.py`                                | `unit/test_markers.py`                                            | Default/nonced boundaries, parse errors, empty dumps, and line endings.                                                                     |
| `restore.py`                                | `integration/test_restore.py`                                     | Round trip, traversal rejection, overwrite refusal, and forced replacement.                                                                 |
| Dump/restore integration                    | `integration/test_roundtrip.py`                                   | Full round trip and marker-containing content.                                                                                              |
| `tui/bindings.py`                           | `tui/test_tui_bindings.py`                                        | Binding composition, priority quit binding, and configured key overrides.                                                                   |
| `tui/cli.py`                                | `tui/test_tui_cli.py`                                             | Positional roots and repeatable filter arguments.                                                                                           |
| `tui/widgets/actions.py`                    | `tui/test_tui_actions.py`, `integration/test_tui_dump.py`         | Eligible/selected counts, independent operation selection, and mixed-format dump behavior.                                                  |
| `tui/widgets/extensions.py`                 | `tui/test_tui_extensions.py`                                      | Extension rows, posted requests, cursor retention, and visibility.                                                                          |
| `tui/widgets/file_table.py`                 | `tui/test_tui_file_table.py`                                      | Rows, selection markers, header sorting, timestamps, and messages.                                                                          |
| `tui/widgets/file_tree.py`                  | `tui/test_tui_file_tree.py`                                       | Expansion, selection, navigation, sorting, and preview requests.                                                                            |
| `tui/format.py`                             | `tui/test_tui_format.py`                                          | Selection circles/styles, date formatting, and size formatting.                                                                             |
| `tui/widgets/log_pane.py`                   | `tui/test_tui_log_pane.py`                                        | Widget/file logging, error count, and handler behavior.                                                                                     |
| `tui/widgets/preview.py`                    | `tui/test_tui_preview.py`                                         | File loading, binary/size messages, target changes, and wrapping.                                                                           |
| `tui/widgets/view_host.py`                  | `tui/test_tui_panes_view_host.py`                                 | ViewHost container, multi-pane side-by-side layout, view mounting, and pane switching.                                                      |
| `logging_utils.py`                          | `unit/test_logging_utils.py`, `tui/test_tui_file_read_logging.py` | Trace logging level, file read logging, logger initialization, and debug flags.                                                             |
| `tui/widgets/base.py` column alignment      | `tui/test_column_alignment.py`                                    | Column right-alignment for numeric/date fields using Rich Text and dynamic name column resizing.                                             |
| Configurable columns & settings modal       | `tui/test_tui_settings_and_columns.py`                            | Interactive column reordering, toggling, TOML persistence (`save_view_columns`), and cancel/apply behavior.                                 |
| App integration                             | `tui/test_tui_smoke.py`                                           | App startup, tabs, preview flow, CLI filter use, and preview wrapping.                                                                      |

## Adding a test

Use `tmp_path` for files and add `isolated_home` when a test touches config or cache behavior.
Import `SiftApp` from `sift.tui` for app tests.
