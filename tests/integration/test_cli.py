from __future__ import annotations

from pathlib import Path

import pytest

import sift.cli as cli


def test_basic_dump(sample_tree: Path, tmp_path: Path, isolated_home: Path) -> None:
    out = tmp_path / "d.txt"
    rc = cli.main([str(sample_tree), "-o", str(out), "--include", "*.py"])
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert text.count("<<<SIFT:") >= 4  # a.py, b.py, sub/c.py, ignored/d.py


def test_missing_output_raises(sample_tree: Path, isolated_home: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main([str(sample_tree)])
    assert exc.value.code == 2


def test_stdout_and_output_conflict(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main([str(sample_tree), "-o", str(tmp_path / "x"), "--stdout"])
    assert exc.value.code == 2


def test_force_requires_restore(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main([str(sample_tree), "-o", str(tmp_path / "x"), "--force"])
    assert exc.value.code == 2


def test_bad_file_format_raises_before_scanning(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main([str(sample_tree), "-o", str(tmp_path / "x"), "--file-format", "{bad}"])
    assert exc.value.code == 2


def test_dry_run_writes_nothing(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "d.txt"
    rc = cli.main([str(sample_tree), "--dry-run", "--include", "*.py"])
    assert rc == 0
    assert not out.exists()
    assert "Dry run:" in capsys.readouterr().err


def test_restore_roundtrip(sample_tree: Path, tmp_path: Path, isolated_home: Path) -> None:
    out = tmp_path / "d.txt"
    target = tmp_path / "restored"
    cli.main([str(sample_tree), "-o", str(out), "--include", "*.py"])
    rc = cli.main(["--restore", str(out), str(target)])
    assert rc == 0
    assert (target / "a.py").is_file()


def test_restore_refuses_without_force(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    out = tmp_path / "d.txt"
    target = tmp_path / "restored"
    cli.main([str(sample_tree), "-o", str(out), "--include", "*.py"])
    cli.main(["--restore", str(out), str(target)])
    rc = cli.main(["--restore", str(out), str(target)])
    assert rc == 1
    rc = cli.main(["--force", "--restore", str(out), str(target)])
    assert rc == 0


def test_restore_conflicts_with_output(
    sample_tree: Path,
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    out = tmp_path / "d.txt"
    cli.main([str(sample_tree), "-o", str(out), "--include", "*.py"])
    with pytest.raises(SystemExit) as exc:
        cli.main(["--restore", str(out), str(tmp_path / "t"), "-o", str(tmp_path / "x")])
    assert exc.value.code == 2


def test_cli_no_gitignore_flag(tmp_path: Path, isolated_home: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("a", encoding="utf-8")
    (root / "b.pyc").write_text("b", encoding="utf-8")
    (root / ".gitignore").write_text("*.pyc\n", encoding="utf-8")

    out = tmp_path / "out.txt"
    rc = cli.main([str(root), "-o", str(out), "--include", "*"])
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "b.pyc" not in text

    rc = cli.main([str(root), "-o", str(out), "--include", "*", "--no-gitignore"])
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "b.pyc" in text


def test_cli_python_indentation_flags(tmp_path: Path, isolated_home: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("def foo():\n    x = 1\n", encoding="utf-8")

    out = tmp_path / "out.txt"
    rc = cli.main([str(root), "-o", str(out), "--python-spaces-to-tabs"])
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "\tx = 1" in text


def test_cli_yaml_json_flags(tmp_path: Path, isolated_home: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "config.yaml").write_text("name: sift\n", encoding="utf-8")
    (root / "data.json").write_text('{"key": "value"}\n', encoding="utf-8")

    out = tmp_path / "out.txt"
    rc = cli.main([str(root), "-o", str(out), "--yaml-to-json", "--json-to-yaml"])
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert '{"name":"sift"}' in text
    assert "key: value" in text

