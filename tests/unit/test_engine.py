from __future__ import annotations

import pickle
from pathlib import Path

import pytest

from sift.engine import DumpOptions, ScanOptions, SiftEngine, TransformSupport


def test_engine_option_and_result_types_keep_public_pickle_paths() -> None:
    values = (
        ScanOptions(["*.py"]),
        DumpOptions(remove_docs=True),
        TransformSupport(1, 2),
    )

    assert pickle.loads(pickle.dumps(values)) == values
    assert {type(value).__module__ for value in values} == {"sift.engine"}


def test_engine_integrates_view_and_selection(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*"]))
    assert engine.visible_files() == engine.files

    engine.set_view_patterns("!*.txt")
    assert all(f.extension != ".txt" for f in engine.visible_files())

    n = engine.apply_selection("replace", "*.py")
    assert n == 4  # a, b, sub/c, ignored/d
    assert len(engine.selected_files()) == 4
    assert engine.count_selection_matches("tests/**") == 0


def test_engine_view_after_scan_required() -> None:
    engine = SiftEngine([], use_cache=False)
    # visible_files on unscanned engine returns [] (defensive)
    assert engine.visible_files() == []


def test_set_file_selected_invalidates_dir_counts(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*.py"]))
    root = sample_tree
    before = engine.dir_counts(root)
    engine.set_file_selected(engine.visible_files()[0], True)
    after = engine.dir_counts(root)
    assert after[1] == before[1] + 1


def test_dir_mtime_is_max_of_children(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    root = sample_tree
    mtimes = [f.mtime_ns for f in e.visible_files() if f.root == root]
    assert e.dir_mtime(root) == max(mtimes)


def test_transform_support_empty_selection(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*"]))
    support = engine.transform_support()
    assert all(info.count == 0 for info in support.values())


def test_transform_support_python_only(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*.py"]))
    engine.apply_selection("replace", "*.py")
    support = engine.transform_support()
    assert support["remove_comments"].count > 0
    assert support["remove_docs"].count > 0
    # .py is strip-unsafe, so strip count must be 0
    assert support["strip_leading_whitespace"].count == 0
    assert support["compact_json"].count == 0


def test_transform_support_json_only(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    # add a .json file first
    (sample_tree / "config.json").write_text("{}", encoding="utf-8")
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*.json"]))
    engine.apply_selection("replace", "*.json")
    support = engine.transform_support()
    assert support["compact_json"].count == 1
    assert support["remove_comments"].count == 0
    # .json is strip-safe
    assert support["strip_leading_whitespace"].count == 1


def test_transform_support_mixed_selection(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    (sample_tree / "config.json").write_text("{}", encoding="utf-8")
    engine = SiftEngine([sample_tree], use_cache=False)
    engine.scan(ScanOptions(include_patterns=["*"]))
    engine.apply_selection("replace", "*")
    support = engine.transform_support()
    assert support["compact_json"].count == 1
    assert support["remove_comments"].count >= 3  # a.py, b.py, sub/c.py, ignored/d.py
    # .py unsafe, .json safe, .txt safe → n_strip = 2 (json + notes.txt)
    assert support["strip_leading_whitespace"].count == 2


def test_scan_cancellation_raises_interrupted(
    sample_tree: Path,
    isolated_home: Path,
) -> None:
    engine = SiftEngine([sample_tree], use_cache=True)
    with pytest.raises(InterruptedError):
        engine.scan(ScanOptions(cancel_check=lambda: True))
