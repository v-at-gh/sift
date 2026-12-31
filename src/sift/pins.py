"""Pinned files model (session-only, immutable snapshot)."""

from __future__ import annotations

from dataclasses import dataclass

from .core import SourceFile, is_binary

MAX_PINS = 8
MAX_SNAPSHOT_BYTES = 512 * 1024  # match preview limit


@dataclass(frozen=True)
class PinnedFile:
    identity: str
    display_path: str
    relative_path: str
    size: int
    mtime_ns: int
    snapshot: str | None = None
    snapshot_error: str | None = None


class PinnedFiles:
    """Manages session-only pinned files with limits and binary/size rejection."""

    def __init__(self, max_pins: int = MAX_PINS) -> None:
        self._max_pins = max_pins
        self._pins: dict[str, PinnedFile] = {}
        self._order: list[str] = []

    def contains(self, identity: str) -> bool:
        return identity in self._pins

    def ordered(self) -> list[PinnedFile]:
        return [self._pins[ident] for ident in self._order if ident in self._pins]

    def pin(self, source_file: SourceFile, display_path: str) -> tuple[bool, str]:
        ident = source_file.identity
        if ident in self._pins:
            self.unpin(ident)
            return False, "unpinned"

        if len(self._order) >= self._max_pins:
            return False, f"Maximum {self._max_pins} pins reached"

        try:
            if is_binary(source_file.path):
                return False, "Cannot pin binary file"
        except OSError as exc:
            return False, f"Cannot check binary status: {exc}"

        if source_file.size > MAX_SNAPSHOT_BYTES:
            return False, f"File exceeds {MAX_SNAPSHOT_BYTES // 1024} KiB preview limit"

        snapshot = None
        snapshot_error = None
        try:
            snapshot = source_file.path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            snapshot_error = str(exc)
        except Exception as exc:  # noqa: BLE001
            snapshot_error = str(exc)

        pf = PinnedFile(
            identity=ident,
            display_path=display_path,
            relative_path=source_file.relative_path,
            size=source_file.size,
            mtime_ns=source_file.path.stat().st_mtime_ns if source_file.path.exists() else 0,
            snapshot=snapshot,
            snapshot_error=snapshot_error,
        )
        self._pins[ident] = pf
        self._order.append(ident)
        return True, ""

    def unpin(self, identity: str) -> bool:
        if identity in self._pins:
            del self._pins[identity]
            if identity in self._order:
                self._order.remove(identity)
            return True
        return False

    def toggle(self, source_file: SourceFile, display_path: str) -> tuple[bool, str]:
        ident = source_file.identity
        if ident in self._pins:
            self.unpin(ident)
            return False, "unpinned"
        return self.pin(source_file, display_path)

    def clear(self) -> None:
        self._pins.clear()
        self._order.clear()

    def snapshot_for(self, identity: str) -> PinnedFile | None:
        return self._pins.get(identity)
