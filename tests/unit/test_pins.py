from __future__ import annotations

from pathlib import Path

from sift.core import SourceFile
from sift.pins import MAX_SNAPSHOT_BYTES, PinnedFiles


def _sf(path: Path, size: int = 10) -> SourceFile:
    return SourceFile(
        path=path,
        root=path.parent,
        relative_path=path.name,
        size=size,
    )


def test_pin_adds_identity(tmp_path: Path) -> None:
    p = tmp_path / "a.py"
    p.write_text("print('a')", encoding="utf-8")
    sf = _sf(p, size=10)
    pins = PinnedFiles()
    success, msg = pins.pin(sf, "a.py")
    assert success is True
    assert msg == ""
    assert pins.contains(sf.identity)
    assert len(pins.ordered()) == 1


def test_pin_snapshot_immutable(tmp_path: Path) -> None:
    p = tmp_path / "a.py"
    p.write_text("v1", encoding="utf-8")
    sf = _sf(p, size=2)
    pins = PinnedFiles()
    pins.pin(sf, "a.py")
    pinned = pins.ordered()[0]
    assert pinned.snapshot == "v1"

    # Modify file on disk
    p.write_text("v2", encoding="utf-8")
    pinned_again = pins.snapshot_for(sf.identity)
    assert pinned_again is not None
    assert pinned_again.snapshot == "v1"  # snapshot remains immutable


def test_pin_limit_rejects_ninth(tmp_path: Path) -> None:
    pins = PinnedFiles(max_pins=2)
    p1 = tmp_path / "1.py"
    p1.write_text("1", encoding="utf-8")
    p2 = tmp_path / "2.py"
    p2.write_text("2", encoding="utf-8")
    p3 = tmp_path / "3.py"
    p3.write_text("3", encoding="utf-8")

    assert pins.pin(_sf(p1), "1.py")[0] is True
    assert pins.pin(_sf(p2), "2.py")[0] is True
    success, msg = pins.pin(_sf(p3), "3.py")
    assert success is False
    assert "Maximum" in msg
    assert len(pins.ordered()) == 2


def test_duplicate_pin_toggles_off(tmp_path: Path) -> None:
    p = tmp_path / "a.py"
    p.write_text("a", encoding="utf-8")
    sf = _sf(p)
    pins = PinnedFiles()
    assert pins.pin(sf, "a.py")[0] is True
    assert pins.contains(sf.identity)

    # Pin again -> toggles off
    success, msg = pins.pin(sf, "a.py")
    assert success is False
    assert msg == "unpinned"
    assert not pins.contains(sf.identity)


def test_pin_order_is_stable(tmp_path: Path) -> None:
    p1 = tmp_path / "1.py"
    p1.write_text("1", encoding="utf-8")
    p2 = tmp_path / "2.py"
    p2.write_text("2", encoding="utf-8")
    pins = PinnedFiles()
    pins.pin(_sf(p1), "1.py")
    pins.pin(_sf(p2), "2.py")
    order = [pf.relative_path for pf in pins.ordered()]
    assert order == ["1.py", "2.py"]


def test_pin_binary_rejected(tmp_path: Path) -> None:
    p = tmp_path / "binary.bin"
    p.write_bytes(b"\x00\x01\x02\x03\x89PNG")
    sf = _sf(p, size=10)
    pins = PinnedFiles()
    success, msg = pins.pin(sf, "binary.bin")
    assert success is False
    assert "binary" in msg.lower()


def test_pin_oversize_rejected(tmp_path: Path) -> None:
    p = tmp_path / "huge.txt"
    p.write_text("x", encoding="utf-8")
    sf = _sf(p, size=MAX_SNAPSHOT_BYTES + 1)
    pins = PinnedFiles()
    success, msg = pins.pin(sf, "huge.txt")
    assert success is False
    assert "preview limit" in msg.lower()


def test_unpin_removes_identity(tmp_path: Path) -> None:
    p = tmp_path / "a.py"
    p.write_text("a", encoding="utf-8")
    sf = _sf(p)
    pins = PinnedFiles()
    pins.pin(sf, "a.py")
    assert pins.contains(sf.identity)
    assert pins.unpin(sf.identity) is True
    assert not pins.contains(sf.identity)
    assert pins.unpin("nonexistent") is False


def test_clear_removes_all(tmp_path: Path) -> None:
    p1 = tmp_path / "1.py"
    p1.write_text("1", encoding="utf-8")
    pins = PinnedFiles()
    pins.pin(_sf(p1), "1.py")
    assert len(pins.ordered()) == 1
    pins.clear()
    assert len(pins.ordered()) == 0
