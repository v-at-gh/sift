from __future__ import annotations

from sift.engine import SiftEngine
from sift.tui import SiftApp


def engine_of(app: SiftApp) -> SiftEngine:
    """Assert engine is initialized (after scan) and return it."""
    assert app.engine is not None, "app.engine must be set after scan"
    return app.engine
