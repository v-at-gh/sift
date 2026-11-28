from __future__ import annotations

import io
from pathlib import Path

import pytest

from sift.core import SourceFile, write_dump_stream


def test_dump_rejects_duplicate_paths(tmp_path: Path) -> None:
    root1 = tmp_path / "r1"
    root2 = tmp_path / "r2"
    root1.mkdir()
    root2.mkdir()

    f1_path = root1 / "file.py"
    f2_path = root2 / "file.py"
    f1_path.write_text("print('1')", encoding="utf-8")
    f2_path.write_text("print('2')", encoding="utf-8")

    sf1 = SourceFile(path=f1_path, root=root1, relative_path="file.py")
    sf2 = SourceFile(path=f2_path, root=root2, relative_path="file.py")

    buf = io.StringIO()
    # If root_prefixes is not provided or both maps to the same display path:
    with pytest.raises(ValueError, match="Duplicate dump path detected"):
        write_dump_stream([sf1, sf2], buf, root_prefixes={root1: "", root2: ""})
