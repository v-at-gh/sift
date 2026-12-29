# tests/test_tui_actions.py
from __future__ import annotations

from textual.app import App, ComposeResult
from textual.widgets import Checkbox

from sift.engine import TransformSupport
from sift.tui.widgets import ActionsPane


class _Host(App):
    def compose(self) -> ComposeResult:
        yield ActionsPane(id="actions")


async def test_set_support_marks_unavailable() -> None:
    support = {
        "remove_comments": TransformSupport(0, 5),
        "remove_docs": TransformSupport(0, 5),
        "compact_json": TransformSupport(0, 5),
        "strip_leading_whitespace": TransformSupport(0, 5),
    }
    app = _Host()
    async with app.run_test() as pilot:
        pane = app.query_one(ActionsPane)
        pane.set_support(support)
        await pilot.pause()
        for cb_id in (
            "#remove-comments",
            "#remove-docs",
            "#compact-json",
            "#strip-whitespace",
        ):
            cb = pane.query_one(cb_id, Checkbox)
            assert cb.disabled is True
            assert "(0/5)" in str(cb.label)


async def test_set_support_enables_with_count() -> None:
    support = {
        "remove_comments": TransformSupport(3, 5),
        "remove_docs": TransformSupport(2, 5),
        "compact_json": TransformSupport(0, 5),
        "strip_leading_whitespace": TransformSupport(5, 5),
    }
    app = _Host()
    async with app.run_test() as pilot:
        pane = app.query_one(ActionsPane)
        pane.set_support(support)
        await pilot.pause()
        assert pane.query_one("#remove-comments", Checkbox).label == "Comments (3/5)"
        assert pane.query_one("#remove-docs", Checkbox).label == "Docs (2/5)"
        assert pane.query_one("#compact-json", Checkbox).disabled is True


async def test_set_support_preserves_value_when_disabling() -> None:
    """A checked-then-disabled checkbox must keep its value for re-enable."""
    support_enabled = {
        "remove_comments": TransformSupport(3, 5),
        "remove_docs": TransformSupport(0, 5),
        "compact_json": TransformSupport(0, 5),
        "strip_leading_whitespace": TransformSupport(0, 5),
    }
    support_disabled = {k: TransformSupport(0, 5) for k in support_enabled}

    app = _Host()
    async with app.run_test() as pilot:
        pane = app.query_one(ActionsPane)
        pane.set_support(support_enabled)
        await pilot.pause()
        cb = pane.query_one("#remove-comments", Checkbox)
        cb.value = True
        await pilot.pause()

        pane.set_support(support_disabled)
        await pilot.pause()
        assert cb.value is True  # preserved
        assert cb.disabled is True

        pane.set_support(support_enabled)
        await pilot.pause()
        assert cb.value is True  # still
        assert cb.disabled is False


async def test_actions_pane_mutual_exclusivity() -> None:
    app = _Host()
    async with app.run_test() as pilot:
        pane = app.query_one(ActionsPane)
        cb1 = pane.query_one("#python-spaces-to-tabs", Checkbox)
        cb2 = pane.query_one("#python-tabs-to-spaces", Checkbox)

        cb1.value = True
        await pilot.pause()
        assert cb1.value is True
        assert cb2.value is False

        cb2.value = True
        await pilot.pause()
        assert cb1.value is False
        assert cb2.value is True
