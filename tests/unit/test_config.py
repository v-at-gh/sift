from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from sift.config import ScanConfig, load_config, resolve_scan


def _write_user_config(home: Path, text: str) -> None:
    path = home / ".config" / "sift" / "siftrc.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_default_presets_is_none(isolated_home: Path) -> None:
    cfg = load_config()
    assert cfg.scan.presets is None
    inc, _exc, dirs = resolve_scan(cfg.scan)
    assert inc == []
    assert dirs  # base preset applied


def test_explicit_empty_presets_disables_base(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    (tmp_path / ".sift.toml").write_text(
        "[scan]\npresets = []\n",
        encoding="utf-8",
    )
    cfg = load_config()
    assert cfg.scan.presets == []
    inc, exc, dirs = resolve_scan(cfg.scan)
    assert inc == [] and exc == [] and dirs == []


def test_project_inherits_user_when_key_absent(
    isolated_home: Path,
    tmp_path: Path,
) -> None:
    _write_user_config(isolated_home, '[scan]\ninclude = ["*.py"]\n')
    (tmp_path / ".sift.toml").write_text(
        '[scan]\npresets = ["base"]\n',
        encoding="utf-8",
    )
    cfg = load_config()
    assert cfg.scan.include == ["*.py"]
    assert cfg.scan.presets == ["base"]


def test_project_overrides_user(isolated_home: Path, tmp_path: Path) -> None:
    _write_user_config(isolated_home, '[scan]\ninclude = ["*.py"]\n')
    (tmp_path / ".sift.toml").write_text(
        '[scan]\ninclude = ["*.kt"]\n',
        encoding="utf-8",
    )
    cfg = load_config()
    assert cfg.scan.include == ["*.kt"]


def test_env_var_overrides_presets(
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SIFT_SCAN_PRESETS", "python,typescript")
    cfg = load_config()
    assert cfg.scan.presets == ["python", "typescript"]


def test_env_var_disables_cache(
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SIFT_NO_CACHE", "1")
    assert load_config().cache.enabled is False


def test_unknown_preset_raises() -> None:
    with pytest.raises(ValueError, match="unknown preset"):
        resolve_scan(ScanConfig(presets=["nonexistent"]))


def test_include_overrides_preset_include() -> None:
    inc, _, _ = resolve_scan(
        ScanConfig(presets=["python"], include=["*.rs"]),
    )
    assert inc == ["*.rs"]


def test_include_add_appends_to_preset_include() -> None:
    inc, _, _ = resolve_scan(
        ScanConfig(presets=["python"], include_add=["*.pyi"]),
    )
    assert "*.py" in inc and "*.pyi" in inc


def test_apply_scan_cli_overrides_include() -> None:
    from sift.config import SiftConfig, apply_scan_cli_overrides

    cfg = SiftConfig()
    cfg.scan.presets = ["python"]
    cfg.scan.include_add = ["*.pyi"]
    apply_scan_cli_overrides(cfg, include=["*.rs"], exclude=None, exclude_dirs=None)
    assert cfg.scan.include == ["*.rs"]
    assert cfg.scan.include_add == []


def test_apply_scan_cli_overrides_none_is_noop() -> None:
    from sift.config import SiftConfig, apply_scan_cli_overrides

    cfg = SiftConfig()
    cfg.scan.include = ["*.py"]
    cfg.scan.exclude_dirs = [".git"]
    apply_scan_cli_overrides(cfg, include=None, exclude=None, exclude_dirs=None)
    assert cfg.scan.include == ["*.py"]
    assert cfg.scan.exclude_dirs == [".git"]


def test_apply_scan_cli_overrides_comma_splits() -> None:
    from sift.config import SiftConfig, apply_scan_cli_overrides

    cfg = SiftConfig()
    apply_scan_cli_overrides(
        cfg,
        include=["*.py,*.pyi"],
        exclude=None,
        exclude_dirs=None,
    )
    assert cfg.scan.include == ["*.py", "*.pyi"]


def test_save_view_columns_creates_new_file(tmp_path: Path) -> None:
    from sift.config import save_view_columns

    target = tmp_path / ".sift.toml"
    save_view_columns({"table": ["name", "mtime"]}, path=target)
    assert target.is_file()
    with target.open("rb") as f:
        data = tomllib.load(f)
    assert data["views"]["table"]["columns"] == ["name", "mtime"]


def test_save_view_columns_preserves_comments(tmp_path: Path) -> None:
    from sift.config import save_view_columns

    target = tmp_path / ".sift.toml"
    target.write_text(
        '# This is a comment\n[scan]\nroots = ["."]\n\n[views.table]\ncolumns = ["name"]\n',
        encoding="utf-8",
    )
    save_view_columns({"table": ["name", "length"]}, path=target)
    content = target.read_text(encoding="utf-8")
    assert "# This is a comment" in content
    assert 'roots = ["."]' in content
    with target.open("rb") as f:
        data = tomllib.load(f)
    assert data["views"]["table"]["columns"] == ["name", "length"]


def test_save_view_columns_preserves_unknown_sections(tmp_path: Path) -> None:
    from sift.config import save_view_columns

    target = tmp_path / ".sift.toml"
    target.write_text(
        '[custom]\nsetting = "value"\n\n[views.table]\ncolumns = ["name"]\n',
        encoding="utf-8",
    )
    save_view_columns({"table": ["name", "size"]}, path=target)
    with target.open("rb") as f:
        data = tomllib.load(f)
    assert data["custom"]["setting"] == "value"
    assert data["views"]["table"]["columns"] == ["name", "size"]


def test_save_view_columns_round_trip(tmp_path: Path) -> None:
    from sift.config import save_view_columns

    target = tmp_path / ".sift.toml"
    save_view_columns({"table": ["name", "mtime", "length"]}, path=target)
    cfg = load_config(cwd=tmp_path)
    assert cfg.views["table"].columns == ["name", "mtime", "length"]


def test_save_view_columns_corrupted_file(tmp_path: Path) -> None:
    from sift.config import save_view_columns

    target = tmp_path / ".sift.toml"
    target.write_text("invalid [[ toml syntax", encoding="utf-8")
    with pytest.raises(ValueError, match="cannot parse existing TOML"):
        save_view_columns({"table": ["name"]}, path=target)
    assert target.read_text(encoding="utf-8") == "invalid [[ toml syntax"


def test_scan_config_respect_gitignore_toml_parsing(tmp_path: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text("[scan]\nrespect_gitignore = false\n", encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    assert cfg.scan.respect_gitignore is False


def test_scan_config_respect_gitignore_default(tmp_path: Path) -> None:
    cfg_default = load_config(cwd=tmp_path)
    assert cfg_default.scan.respect_gitignore is True


def test_theme_config_parsing(tmp_path: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\ntheme = "textual-light"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    assert cfg.ui.theme == "textual-light"


def test_theme_invalid_falls_back(tmp_path: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\ntheme = "doesnt-exist"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    assert cfg.ui.theme == "textual-dark"


def test_layout_mode_parsing_panes(tmp_path: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[layout]\nmode = "panes"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    assert cfg.layout.mode == "panes"


def test_layout_mode_default_tabs(tmp_path: Path) -> None:
    cfg = load_config(cwd=tmp_path)
    assert cfg.layout.mode == "tabs"


def test_layout_mode_invalid_falls_back(tmp_path: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[layout]\nmode = "weird"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    assert cfg.layout.mode == "tabs"


def test_pin_marker_default_unicode(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TERM", raising=False)
    cfg = load_config()
    from sift.config import resolve_pin_marker

    assert resolve_pin_marker(cfg.ui) == "⚑"


def test_pin_marker_from_config(tmp_path: Path, isolated_home: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\npin_marker = "*"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    from sift.config import resolve_pin_marker

    assert resolve_pin_marker(cfg.ui) == "*"


def test_pin_marker_tty_fallback(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TERM", "linux")
    cfg = load_config()
    from sift.config import resolve_pin_marker

    assert resolve_pin_marker(cfg.ui) == "*"


def test_pin_marker_explicit_wins_over_tty(
    tmp_path: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TERM", "linux")
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\npin_marker = "★"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    from sift.config import resolve_pin_marker

    assert resolve_pin_marker(cfg.ui) == "★"


def test_pin_marker_invalid_type(tmp_path: Path, isolated_home: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text("[ui]\npin_marker = 123\n", encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    from sift.config import resolve_pin_marker

    assert cfg.ui.pin_marker is None
    assert resolve_pin_marker(cfg.ui) == "⚑"


def test_pin_marker_empty_string(tmp_path: Path, isolated_home: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\npin_marker = ""\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    from sift.config import resolve_pin_marker

    assert cfg.ui.pin_marker is None
    assert resolve_pin_marker(cfg.ui) == "⚑"


def test_pin_marker_multi_char(tmp_path: Path, isolated_home: Path) -> None:
    target = tmp_path / ".sift.toml"
    target.write_text('[ui]\npin_marker = "ab"\n', encoding="utf-8")
    cfg = load_config(cwd=tmp_path)
    from sift.config import resolve_pin_marker

    assert cfg.ui.pin_marker is None
    assert resolve_pin_marker(cfg.ui) == "⚑"


def test_sift_config_path_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg_file = tmp_path / "custom_siftrc.toml"
    cfg_file.write_text('[ui]\npin_marker = "x"\n', encoding="utf-8")
    monkeypatch.setenv("SIFT_CONFIG_PATH", str(cfg_file))
    cfg = load_config()
    from sift.config import resolve_pin_marker

    assert resolve_pin_marker(cfg.ui) == "x"
