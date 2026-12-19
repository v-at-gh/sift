from __future__ import annotations

from pathlib import Path
import pytest

from sift.engine import ScanOptions, SiftEngine


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


def test_toggle_file_updates_dir_counts_incrementally(engine: SiftEngine) -> None:
    root = engine.roots[0]
    # Populate initial dir_counts
    initial_counts = engine.dir_counts(root)

    # Toggle first visible file
    f = engine.visible_files()[0]
    engine.toggle_file(f)

    new_counts = engine.dir_counts(root)
    # Selected count should change by +1 or -1
    assert new_counts[1] != initial_counts[1]

    # Verify matches full recompute
    engine._rebuild_dir_counts()
    recomputed = engine.dir_counts(root)
    assert new_counts == recomputed


def test_set_files_selected_updates_dir_counts_incrementally(engine: SiftEngine) -> None:
    root = engine.roots[0]
    files = engine.visible_files()[:3]

    engine.set_files_selected(files, True)
    c1 = engine.dir_counts(root)

    # Verify against full recomputed
    engine._rebuild_dir_counts()
    c_recomputed = engine.dir_counts(root)
    assert c1 == c_recomputed

    # Toggle back off
    engine.set_files_selected(files, False)
    c2 = engine.dir_counts(root)
    engine._rebuild_dir_counts()
    assert c2 == engine.dir_counts(root)


def test_dir_counts_after_multiple_toggles_matches_recompute(engine: SiftEngine) -> None:
    root = engine.roots[0]
    files = engine.visible_files()

    for f in files[:5]:
        engine.toggle_file(f)

    inc_counts = engine.dir_counts(root)

    # Force full recompute
    engine._rebuild_dir_counts()
    full_counts = engine.dir_counts(root)

    assert inc_counts == full_counts


def test_dir_counts_lazy_build_still_works(engine: SiftEngine) -> None:
    root = engine.roots[0]
    # Ensure _dir_counts is None
    engine._dir_counts = None
    counts = engine.dir_counts(root)
    assert engine._dir_counts is not None
    assert counts[0] > 0


def test_transform_support_cache_by_extension(engine: SiftEngine) -> None:
    engine.apply_selection("replace", "*.py")
    stats = engine.selection_stats()
    assert stats is not None
    support1 = stats.transform_counts_dict()
    assert support1["remove_comments"][0] > 0

    support2 = engine.transform_support()
    for op, (cnt, tot) in support1.items():
        assert support2[op].count == cnt
        assert support2[op].total == tot
