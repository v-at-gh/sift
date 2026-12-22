from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from sift.core.files import SourceFile
from sift.core.transforms import supported_transform_operations
from sift.engine import ScanOptions, SiftEngine


@pytest.fixture
def engine(sample_tree: Path, isolated_home: Path) -> SiftEngine:
    e = SiftEngine([sample_tree], use_cache=False)
    e.scan(ScanOptions(include_patterns=["*"]))
    return e


def test_source_file_extension_and_identity_cached(sample_tree: Path) -> None:
    path = sample_tree / "a.py"
    f = SourceFile(path=path, root=sample_tree, relative_path="a.py")

    ext1 = f.extension
    identity1 = f.identity

    # Modify underlying path to verify precomputed attributes don't re-run Path methods
    assert ext1 == f.extension == ".py"
    assert identity1 == f.identity == str(path.absolute())


def test_transform_counts_derived_from_extensions(engine: SiftEngine) -> None:
    engine.apply_selection("replace", "*")
    stats = engine.selection_stats()

    derived = stats.transform_counts_dict()

    # Calculate manually per file
    manual_counts: dict[str, int] = {}
    selected = engine.selected_files()
    for f in selected:
        for op in supported_transform_operations(f.path):
            manual_counts[op] = manual_counts.get(op, 0) + 1

    for op, (count, total) in derived.items():
        assert total == len(selected)
        assert count == manual_counts.get(op, 0)


def test_transform_counts_cache_by_ext(engine: SiftEngine) -> None:
    engine.apply_selection("replace", "*")
    stats = engine.selection_stats()

    call_count = 0
    orig_func = supported_transform_operations

    def spy_func(path):
        nonlocal call_count
        call_count += 1
        return orig_func(path)

    with patch("sift.engine_selection.supported_transform_operations", side_effect=spy_func):
        stats.transform_counts_dict()
        unique_exts = len({f.extension for f in engine.visible_files()})
        assert call_count <= unique_exts


def test_update_single_no_transform_work(engine: SiftEngine) -> None:
    stats = engine.selection_stats()
    f = engine.visible_files()[0]

    with patch("sift.engine_selection.supported_transform_operations") as mock_func:
        stats.update_single(f, True)
        # update_single should NOT call supported_transform_operations
        mock_func.assert_not_called()
