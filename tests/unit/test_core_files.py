from __future__ import annotations

from pathlib import Path

from sift.core import SourceFile, compute_root_prefixes, display_path


def test_compute_prefixes_unique_names(tmp_path: Path) -> None:
    alpha = tmp_path / "alpha"
    beta = tmp_path / "beta"
    alpha.mkdir()
    beta.mkdir()

    prefixes = compute_root_prefixes([alpha, beta])
    assert prefixes[alpha] == "alpha"
    assert prefixes[beta] == "beta"


def test_compute_prefixes_single_root(tmp_path: Path) -> None:
    alpha = tmp_path / "alpha"
    alpha.mkdir()

    prefixes = compute_root_prefixes([alpha])
    assert prefixes[alpha] == ""


def test_compute_prefixes_duplicate_names(tmp_path: Path) -> None:
    a_know = tmp_path / "a" / "know"
    b_know = tmp_path / "b" / "know"
    a_know.mkdir(parents=True)
    b_know.mkdir(parents=True)

    prefixes = compute_root_prefixes([a_know, b_know])
    assert prefixes[a_know] == "a/know"
    assert prefixes[b_know] == "b/know"


def test_display_path_integration(tmp_path: Path) -> None:
    alpha = tmp_path / "alpha"
    beta = tmp_path / "beta"
    alpha.mkdir()
    beta.mkdir()

    f1_path = alpha / "README.md"
    f1_path.write_text("alpha", encoding="utf-8")
    sf1 = SourceFile(path=f1_path, root=alpha, relative_path="README.md")

    f2_path = beta / "README.md"
    f2_path.write_text("beta", encoding="utf-8")
    sf2 = SourceFile(path=f2_path, root=beta, relative_path="README.md")

    prefixes = compute_root_prefixes([alpha, beta])

    assert display_path(sf1, root_prefixes=prefixes) == "alpha/README.md"
    assert display_path(sf2, root_prefixes=prefixes) == "beta/README.md"
    assert display_path(sf1, absolute_paths=True, root_prefixes=prefixes) == str(f1_path)


def test_source_file_ancestors_lazy(tmp_path: Path) -> None:
    sub = tmp_path / "a" / "b" / "c"
    sub.mkdir(parents=True)
    f_path = sub / "file.txt"
    f_path.write_text("hello", encoding="utf-8")

    sf = SourceFile(path=f_path, root=tmp_path, relative_path="a/b/c/file.txt")
    assert sf._ancestors is None

    ancs = sf.ancestors
    assert ancs == (sub, tmp_path / "a" / "b", tmp_path / "a", tmp_path)
    assert sf._ancestors == ancs
