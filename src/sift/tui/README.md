| [Русский](README.ru.md) |

***WARNING: This application is currently under active development (Alpha release).
Features may change, and bugs may exist.
Use with caution!***

# TUI flow

`tui/cli.py` reads optional roots and repeatable scan filters, loads config, applies CLI overrides, and starts `SiftApp` (`cli.py:13-64`). `SiftApp` composes the compact filter row, left Extensions pane, center Tree/Table/ Preview/Log tabs, and right Actions pane (`app.py:93-121`).

```mermaid
flowchart LR
    CLI[tui/cli.py] --> App[tui/app.py]
    App --> Engine[SiftEngine]
    App --> Extensions[ExtensionsPane]
    App --> Tree[FileTreeView]
    App --> Table[FileTableView]
    App --> Preview[PreviewPane]
    App --> Log[LogPane]
    App --> Actions[ActionsPane]
    Extensions -->|ExtensionToggleRequested| App
    Tree -->|FileToggleRequested, DirectoryToggleRequested| App
    Table -->|FileToggleRequested, CurrentFileChanged, SortChanged| App
    Log -->|LogErrorCountChanged| App
```

The app starts a background scan and rebuilds its views after scan completion (`app.py:125-178`). Widgets own their row, cursor, expansion, preview, or log presentation state. They post domain messages when an operation needs to change engine state; `SiftApp` handles those messages and refreshes the relevant widgets (`widgets/file_tree.py:283-289`, `widgets/file_table.py:183-199`, `app.py:407-440`).

- `ExtensionsPane` groups visible files by extension and posts extension visibility requests (`widgets/extensions.py:51-84`, `widgets/extensions.py:127-146`).
- `FileTreeView` renders expandable directories and files and posts file or directory selection requests (`widgets/file_tree.py:93-180`, `widgets/file_tree.py:283-289`).
- `FileTableView` displays up to 1000 visible files and posts sorting, selection, and current-file messages (`widgets/file_table.py:20-37`, `widgets/file_table.py:109-125`, `widgets/file_table.py:183-199`).

- `PreviewPane` displays the highlighted file unless it detects a binary file or a file larger than 512 KiB (`widgets/preview.py:33-58`).
- `LogPane` writes to the visible log and, when possible, the cache directory's `session.log` (`widgets/log_pane.py:42-79`).
- `ActionsPane` owns independently selectable comment, docs, JSON, and whitespace operations plus the `DUMP` button (`widgets/actions.py`). Each checkbox shows eligible/selected counts; during a dump, requested operations run only for supported file types and unsupported combinations are reported as warnings.

The dump button opens `DumpModalScreen` for an output path. If that path exists, `OverwriteConfirmationScreen` asks before replacing it (`app.py:547-559`, `app.py:599-605`, `screens/overwrite.py:15-64`, `screens/overwrite.py:66-111`). The app reads transform checkbox values, builds `DumpOptions`, and delegates the write to `SiftEngine` (`app.py:579-588`, `app.py:661-668`).

`tui/messages.py` declares file, directory, extension, current-file, sorting, and log-count events. File and directory events are actively handled by the app even though a module comment labels them as upcoming extraction (`messages.py:7-11`, `app.py:407-440`).

## FileView Protocol & View Registry

### FileView Protocol
`FileView` (`src/sift/tui/widgets/base.py`) defines a runtime checkable Protocol (`@runtime_checkable`) implemented by file-view widgets:
- `rebuild(engine: SiftEngine) -> None`: Re-renders rows from engine state.
- `refresh_markers(engine: SiftEngine) -> None`: Updates selection indicators in-place.
- `set_human_sizes(human: bool) -> None`: Toggles size unit formatting.
- `current_file() -> SourceFile | None`: Returns the currently highlighted file, if any.
- `current_kind_and_item() -> tuple[str | None, Path | SourceFile | None]`: Returns the item kind and object at cursor.

Both `FileTreeView`, `FileTableView`, and `SelectedFilesView` inherit from `SiftDataTableView` (`src/sift/tui/widgets/base.py`), which centralizes shared DataTable initialization (`COLUMNS`), cursor tracking (`_current_key`), size reformatting, Rich text right-alignment for numeric/date columns, responsive column width adaptation on resize (`_update_name_width`), row highlight events, and header sort helpers.

### Configurable View Columns & Settings Screen
- **Config Schema**: Views can be configured in `.sift.toml` or `siftrc.toml` under `[views.<view_key>]` sections (e.g., `[views.table]` with `columns = ["name", "mtime", "length", "ctime"]`).
- **Settings Screen**: Pressing `ctrl+,` opens `SettingsModalScreen`, allowing interactive reordering (Up/Down) and visibility toggling of columns per view with live-apply and Cancel rollback.
- **Persistent Persistence**: Clicking Apply on the Settings screen persists column orders and visibility settings to the nearest project `.sift.toml` (if present) or user configuration (`siftrc.toml`) using `tomlkit`, preserving existing file comments, document structure, and unknown sections. Clicking Cancel rolls back changes.

### Adding a New File View
1. Create a widget subclassing `SiftDataTableView` and conforming to the `FileView` Protocol.
2. In `SiftApp.compose()`, instantiate the view and append it to `self.file_views` (the view registry).
3. The app automatically manages scans, view invalidation, marker refreshes, sizing, and tab switching via the registry without hardcoding view class names.

## PanesViewHost & Layout Configuration

- **PanesViewHost (`src/sift/tui/widgets/view_host.py`)**: Manages multi-pane side-by-side views (Tree, Table, Selected Files, Preview) with reactive focus borders and pane active states.
- **Layout Configuration (`[layout]` section)**: Configured in `.sift.toml` or `siftrc.toml` to select layout mode (`mode = "panes"` or `"tabs"`).
- **Focus Keybindings**: Positional hotkeys (`1`, `2`, `3`, `4`) and traversal shortcuts (`ctrl+h`, `ctrl+l`, `ctrl+tab`) control pane focus.

## Debug Logging & CLI Flag

Use the `--debug` flag (`sift-tui --debug`) or set environment variable `SIFT_DEBUG=1` to enable file-based debug logging.
- **Log Path**: Defaults to `~/.cache/sift/sift-debug.log` (honoring `XDG_CACHE_HOME`). Override with `SIFT_DEBUG_LOG=<path>`.
- **Output**: File-based only (`RotatingFileHandler` with per-emit flushing). No console/stream output is ever used, ensuring the TUI screen buffer remains pristine.
- **Performance**: Near-zero overhead when disabled (guarded by `logger.isEnabledFor(logging.DEBUG)`).
- **Advanced / Test-only**: Set `SIFT_DISABLE_BATCH=1` to disable widget update batching (`_update_scope`) for A/B performance testing.
