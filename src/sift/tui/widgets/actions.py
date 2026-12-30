"""Right sidebar: transforms and dump trigger."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Checkbox, Label

from sift.engine import TransformSupport


class ActionsPane(Vertical):
    """Transform checkboxes and dump trigger, collapsible via ``a``."""

    DEFAULT_CSS = """
    ActionsPane {
        width: 24; min-width: 20; height: 1fr;
        border: round $primary;
        padding: 0 1;
    }
    ActionsPane.-hidden { display: none; }

    #operations-scroll {
        height: 1fr;
        overflow-y: auto;
    }

    ActionsPane > Checkbox {
        height: 1;
        min-height: 1;
        border: none;
        padding: 0;
        margin-bottom: 0;
        background: transparent;
    }

    ActionsPane > Checkbox:focus {
        border: none;
        background: $boost;
        color: $text;
    }

    ActionsPane > Checkbox > .toggle--button {
        height: 1;
        min-height: 1;
        border: none;
        background: transparent;
        padding: 0;
        margin: 0 1 0 0;
        width: auto;
        min-width: 3;
    }

    ActionsPane > Checkbox > .toggle--label {
        height: 1;
        padding: 0;
        background: transparent;
    }

    ActionsPane > #dump-btn {
        height: 3;
        margin-top: 1;
        margin-bottom: 1;
        border: none;
        background: $primary;
        color: $text;
        text-style: bold;
    }
    ActionsPane > #dump-btn:hover {
        background: $primary-darken-2;
    }
    """

    def compose(self) -> ComposeResult:
        yield Label("Operations", id="operations-title")
        yield Label("eligible/selected", id="operations-help")
        with Vertical(id="operations-scroll"):
            yield Checkbox("comments", id="remove-comments")
            yield Checkbox("docs", id="remove-docs")
            yield Checkbox("json", id="compact-json")
            yield Checkbox("Spaces→Tabs", id="python-spaces-to-tabs")
            yield Checkbox("Tabs→Spaces", id="python-tabs-to-spaces")
            yield Checkbox("YAML→JSON", id="yaml-to-json")
            yield Checkbox("JSON→YAML", id="json-to-yaml")
            yield Checkbox("whitespace", id="strip-whitespace")
        yield Button("DUMP", id="dump-btn")

    def set_hidden(self, hidden: bool) -> None:
        self.set_class(hidden, "-hidden")

    def is_hidden(self) -> bool:
        return self.has_class("-hidden")

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if not event.value:
            return
        if event.checkbox.id == "python-spaces-to-tabs":
            other = self.query_one("#python-tabs-to-spaces", Checkbox)
            if other.value:
                other.value = False
        elif event.checkbox.id == "python-tabs-to-spaces":
            other = self.query_one("#python-spaces-to-tabs", Checkbox)
            if other.value:
                other.value = False

    def set_support(self, support: dict[str, TransformSupport]) -> None:
        """Enable/disable transform checkboxes from engine state.

        The checked value is preserved; only ``disabled`` is flipped. This
        way a user who checked "compact JSON" with .json files selected,
        then switched to .py, sees the checkbox disabled-but-checked — and
        gets it back enabled with the same value when they return to .json.
        """
        mapping = {
            "remove_comments": ("#remove-comments", "Comments"),
            "remove_docs": ("#remove-docs", "Docs"),
            "compact_json": ("#compact-json", "JSON"),
            "python_spaces_to_tabs": ("#python-spaces-to-tabs", "Sp→Tab"),
            "python_tabs_to_spaces": ("#python-tabs-to-spaces", "Tab→Sp"),
            "yaml_to_compact_json": ("#yaml-to-json", "YAML→JSON"),
            "json_to_yaml": ("#json-to-yaml", "JSON→YAML"),
            "strip_leading_whitespace": ("#strip-whitespace", "WS"),
        }

        for name, (css_id, base_label) in mapping.items():
            info = support.get(name)
            cb = self.query_one(css_id, Checkbox)

            if info is None:
                cb.disabled = True
                cb.label = f"{base_label} (0/0)"
            else:
                cb.disabled = not info.available
                cb.label = f"{base_label} ({info.count}/{info.total})"
