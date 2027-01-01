from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomlkit
from tomlkit.exceptions import TOMLKitError

# --- schema ---


@dataclass
class ScanConfig:
    roots: list[Path] | None = None
    presets: list[str] | None = None
    include: list[str] | None = None
    include_add: list[str] = field(default_factory=list)
    exclude: list[str] | None = None
    exclude_add: list[str] = field(default_factory=list)
    exclude_dirs: list[str] | None = None
    exclude_dirs_add: list[str] = field(default_factory=list)
    respect_gitignore: bool = True


@dataclass
class DumpConfig:
    file_format: str = "{opener}\n{content}{closer}\n"
    absolute_paths: bool = False
    remove_comments: bool = False
    remove_docs: bool = False
    compact_json: bool = False
    python_spaces_to_tabs: bool = False
    python_tabs_to_spaces: bool = False
    yaml_to_compact_json: bool = False
    json_to_yaml: bool = False
    strip_leading_whitespace: bool = False


@dataclass
class CacheConfig:
    enabled: bool = True
    path: Path | None = None


@dataclass
class RestoreConfig:
    force: bool = False


@dataclass
class KeysConfig:
    toggle: str = "x"
    toggle_visibility: str = "X"
    toggle_extensions: str = "e"
    toggle_actions: str = "a"
    toggle_units: str = "u"
    focus_view_filter: str = "f"
    focus_selection_filter: str = "s"
    next_view: str = "ctrl+tab"
    show_tree: str = "1"
    show_table: str = "2"
    show_selected: str = "3"
    show_preview: str = "4"
    show_log: str = "5"
    open_preview: str = "o"
    down_vim: str = "j"
    up_vim: str = "k"
    down_emacs: str = "ctrl+n"
    up_emacs: str = "ctrl+p"
    tree_left: str = "h"
    tree_right: str = "l"
    tree_collapse_all: str = "H"
    tree_expand_all: str = "L"
    preview_wrap: str = "w"
    quit: str = "q"
    command_palette: str = "colon"
    pin: str = "p"
    show_pins: str = "P"


@dataclass
class ViewConfig:
    columns: list[str] | None = None


@dataclass
class UiConfig:
    theme: str = "textual-dark"
    pin_marker: str | None = None
    syntax_highlight: bool = True


@dataclass
class LayoutConfig:
    mode: str = "tabs"


@dataclass
class SiftConfig:
    scan: ScanConfig = field(default_factory=ScanConfig)
    dump: DumpConfig = field(default_factory=DumpConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    restore: RestoreConfig = field(default_factory=RestoreConfig)
    keys: KeysConfig = field(default_factory=KeysConfig)
    views: dict[str, ViewConfig] = field(default_factory=dict)
    ui: UiConfig = field(default_factory=UiConfig)
    layout: LayoutConfig = field(default_factory=LayoutConfig)


# --- preset resolution ---


def resolve_scan(scan: ScanConfig) -> tuple[list[str], list[str], list[str]]:
    from .presets import PRESETS

    names = scan.presets if scan.presets is not None else ["base"]
    preset_include, preset_exclude, preset_dirs = [], [], []
    for name in names:
        if name not in PRESETS:
            raise ValueError(f"unknown preset: {name!r}")
        p = PRESETS[name]
        preset_include.extend(p.get("include", []))
        preset_exclude.extend(p.get("exclude", []))
        preset_dirs.extend(p.get("exclude_dirs", []))
    include = scan.include if scan.include is not None else preset_include
    exclude = scan.exclude if scan.exclude is not None else preset_exclude
    exclude_dirs = scan.exclude_dirs if scan.exclude_dirs is not None else preset_dirs
    return (
        list(include) + list(scan.include_add),
        list(exclude) + list(scan.exclude_add),
        list(exclude_dirs) + list(scan.exclude_dirs_add),
    )


# --- loading / cascade ---


def _user_config_path() -> Path:
    if env_path := os.environ.get("SIFT_CONFIG_PATH"):
        return Path(env_path).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "sift" / "siftrc.toml"


def _find_project_config(start: Path) -> Path | None:
    for candidate in [start, *start.parents]:
        path = candidate / ".sift.toml"
        if path.is_file():
            return path
    return None


def _parse_scan(section: dict[str, Any]) -> ScanConfig:
    raw_roots = section.get("roots")
    return ScanConfig(
        roots=([Path(p).expanduser() for p in raw_roots] if raw_roots is not None else None),
        presets=section.get("presets"),  # None iff absent
        include=section.get("include"),
        include_add=section.get("include_add", []),
        exclude=section.get("exclude"),
        exclude_add=section.get("exclude_add", []),
        exclude_dirs=section.get("exclude_dirs"),
        exclude_dirs_add=section.get("exclude_dirs_add", []),
        respect_gitignore=section.get("respect_gitignore", True),
    )


def _merge(into: SiftConfig, data: dict[str, Any]) -> None:
    if "scan" in data:
        new_scan = _parse_scan(data["scan"])
        for attr in ("roots", "presets", "include", "exclude", "exclude_dirs", "respect_gitignore"):
            value = getattr(new_scan, attr)
            if value is not None:
                setattr(into.scan, attr, value)
        for attr in ("include_add", "exclude_add", "exclude_dirs_add"):
            if getattr(new_scan, attr):
                getattr(into.scan, attr).extend(getattr(new_scan, attr))
    if "dump" in data:
        for key in into.dump.__dataclass_fields__:
            if key in data["dump"]:
                setattr(into.dump, key, data["dump"][key])
    if "cache" in data:
        c = data["cache"]
        if "enabled" in c:
            into.cache.enabled = c["enabled"]
        if "path" in c:
            into.cache.path = Path(c["path"]).expanduser()
    if "restore" in data and "force" in data["restore"]:
        into.restore.force = data["restore"]["force"]
    if "keys" in data:
        for key, value in data["keys"].items():
            if hasattr(into.keys, key):
                setattr(into.keys, key, value)
    if "views" in data:
        for view_key, view_data in data["views"].items():
            if isinstance(view_data, dict) and "columns" in view_data:
                cols = view_data["columns"]
                if isinstance(cols, list):
                    into.views[view_key] = ViewConfig(columns=[str(c) for c in cols])
    if "ui" in data:
        u = data["ui"]
        if "theme" in u:
            from textual.theme import BUILTIN_THEMES

            t = u["theme"]
            if t in BUILTIN_THEMES:
                into.ui.theme = t
            else:
                import logging

                logging.getLogger("sift").warning(
                    "Unknown theme %r in config, falling back to 'textual-dark'", t
                )
                into.ui.theme = "textual-dark"
        if "pin_marker" in u:
            pm = u["pin_marker"]
            import logging

            logger = logging.getLogger("sift")
            if not isinstance(pm, str):
                logger.warning("Invalid pin_marker %r in config (must be a string), ignoring", pm)
            elif not pm:
                logger.warning("Invalid pin_marker %r in config (must not be empty), ignoring", pm)
            elif len(pm) > 1:
                logger.warning(
                    "Invalid pin_marker %r in config (must be a single character), ignoring", pm
                )
            else:
                into.ui.pin_marker = pm
        if "syntax_highlight" in u:
            into.ui.syntax_highlight = bool(u["syntax_highlight"])
    if "layout" in data:
        layout_data = data["layout"]
        if isinstance(layout_data, dict):
            mode = layout_data.get("mode")
            if isinstance(mode, str):
                if mode in ("tabs", "panes"):
                    into.layout.mode = mode
                else:
                    import logging

                    logging.getLogger("sift").warning(
                        "Unknown layout mode %r in config, falling back to 'tabs'", mode
                    )
                    into.layout.mode = "tabs"


def resolve_pin_marker(ui: UiConfig) -> str:
    """Return the pin marker to use, considering fallback."""
    if ui.pin_marker is not None:
        return ui.pin_marker
    if os.environ.get("TERM", "") == "linux":
        return "*"
    return "⚑"


def load_config(*, cwd: Path | None = None) -> SiftConfig:
    """Cascade: built-in → ~/.config → nearest .sift.toml → env → (CLI applies last)."""
    config = SiftConfig()
    user = _user_config_path()
    if user.is_file():
        with user.open("rb") as f:
            _merge(config, tomllib.load(f))
    project = _find_project_config((cwd or Path.cwd()).resolve())
    if project is not None:
        with project.open("rb") as f:
            _merge(config, tomllib.load(f))
    # environment overrides
    if env_presets := os.environ.get("SIFT_SCAN_PRESETS"):
        config.scan.presets = [p.strip() for p in env_presets.split(",") if p.strip()]
    if env_cache := os.environ.get("SIFT_CACHE_PATH"):
        config.cache.path = Path(env_cache).expanduser()
    if os.environ.get("SIFT_NO_CACHE") == "1":
        config.cache.enabled = False
    return config


def apply_scan_cli_overrides(
    config: SiftConfig,
    *,
    include: list[str] | None,
    exclude: list[str] | None,
    exclude_dirs: list[str] | None,
    no_gitignore: bool = False,
) -> None:
    """Overlay CLI scan flags on the config; CLI values replace config/presets.

    Absent flags (``None``) leave the config untouched. Present flags
    override the resolved value entirely and clear the ``*_add`` companion
    list, matching the headless ``sift`` CLI. Callers that want "config
    plus extra" should set ``include_add``/``exclude_add``/``exclude_dirs_add``
    in the config file instead of passing the flag.
    """
    from .core import parse_patterns

    if include is not None:
        config.scan.include = parse_patterns(include)
        config.scan.include_add = []
    if exclude is not None:
        config.scan.exclude = parse_patterns(exclude)
        config.scan.exclude_add = []
    if exclude_dirs is not None:
        config.scan.exclude_dirs = parse_patterns(exclude_dirs)
        config.scan.exclude_dirs_add = []
    if no_gitignore:
        config.scan.respect_gitignore = False


def resolve_save_target(cwd: Path | None = None) -> Path:
    """Determine where to persist settings: nearest project .sift.toml if it exists, else user config."""
    project = _find_project_config((cwd or Path.cwd()).resolve())
    if project is not None:
        return project
    return _user_config_path()


def save_view_columns(
    views: dict[str, list[str]],
    path: Path | None = None,
    *,
    cwd: Path | None = None,
) -> Path:
    """Update [views.<key>].columns in TOML file.

    Preserves comments, order, unknown sections. Returns path written.
    """
    target = path if path is not None else resolve_save_target(cwd)
    target = Path(target).expanduser().absolute()

    doc = tomlkit.document()
    if target.is_file():
        try:
            content = target.read_text(encoding="utf-8")
            doc = tomlkit.parse(content)
        except (TOMLKitError, OSError) as exc:
            raise ValueError(f"cannot parse existing TOML at {target}: {exc}") from exc

    if "views" not in doc:
        doc["views"] = tomlkit.table()

    views_table = doc["views"]
    if not isinstance(views_table, dict):
        views_table = tomlkit.table()
        doc["views"] = views_table

    for view_key, cols in views.items():
        if view_key not in views_table:
            views_table[view_key] = tomlkit.table()
        view_table = views_table[view_key]
        if not isinstance(view_table, dict):
            view_table = tomlkit.table()
            views_table[view_key] = view_table
        view_table["columns"] = list(cols)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(tomlkit.dumps(doc), encoding="utf-8")
    return target
