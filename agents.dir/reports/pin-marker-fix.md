# Pin marker persistence and suffix fix

## §0 — Root cause findings

- `FileTreeView.rebuild` built file rows in `emit_file` with only selection state:
  `file_marker(selected)`, the file name, and no pin lookup.
- `FileTreeView.refresh_markers` independently looked up `app.pins`, called
  `get_pin_marker`, and appended the marker to the file name cell.
- Tree expand/collapse methods call `rebuild(self._engine)` directly. They do
  not call `_refresh_selection_labels`, so rebuild replaced the rows without
  adding the pin marker. The pin toggle path calls
  `_refresh_selection_labels`, which makes the active tree call
  `refresh_markers`, explaining why the marker reappeared after toggling pins.
- `FileTableView.rebuild` and `FileTableView.refresh_markers` both fetch pin
  state and render pin state. `SelectedFilesView.rebuild` also fetches pin state;
  `refresh_markers` rebuilds it. Therefore table/selected rebuilds did not share
  the tree's missing-pin-state defect, although all three views used the old
  prefix format and needed suffix alignment.

## §1 — Fix approach

Chose approach A: rebuild and marker refresh share file-name rendering.

- Added `FileTreeView._render_file_name`, used by both tree `rebuild` and
  `refresh_markers`.
- Tree rebuild now checks `app.pins` for each file before rendering.
- `get_pin_marker` now returns an empty string for unpinned files so unpinned
  rows have no placeholder suffix.
- Table and selected file views already render pin state during rebuild and
  refresh; their shared `styled_pin_row` helper was changed to suffix output.

This avoids a second marker refresh pass and prevents rebuild/refresh paths
from diverging again.

## §2 — Suffix format

Chosen format: `○ path ⚑`, with one space between path and the pin marker.

- Selection remains the prefix marker.
- Pinned files use `circle + " " + path + " " + pin`.
- Unpinned files use `circle + " " + path` with no trailing pin or alignment
  placeholder.
- Custom configured pin markers remain supported.

Column widths are unchanged: pin/unpin only changes name-cell content. Tests
record and compare Length and Modified column widths across pin/unpin.

Long filename policy: the name cell model keeps the configured suffix at the
end, and the focused test verifies it remains present in the Rich/Textual cell
content. Existing DataTable column-width clipping remains the rendering
policy; a long name can therefore still be visually clipped in a narrow name
column, as before. This change does not introduce or change width/layout
logic.

## §3 — Test delta

Added focused TUI coverage for:

- tree expand persistence;
- tree collapse/rebuild persistence;
- filter-change rebuild persistence;
- tree-to-table-to-tree tab-switch persistence;
- suffix placement and unpin removal;
- Length/Modified column stability across pin/unpin;
- long filename cell content retaining the pin suffix.

Existing pin configuration coverage remains in place.

## §4 — Verification

Baseline:

- `uv run pytest -q`: 488 passed, 4 skipped
- `uv run mypy src/sift tests`: 0 issues
- `uv run ruff check src/ tests/`: passed

Final:

- `uv run pytest -q`: 495 passed, 4 skipped
- `uv run mypy src/sift tests`: 0 issues in 110 source files
- `uv run ruff check src/ tests/`: passed
- `uv run ruff format --check src/ tests/`: 116 files already formatted

Manual requested behavior was exercised through TUI tests for pinning,
expand/collapse, filtering, tab switching, unpinning, suffix placement, column
width stability, and long filename cell content.

## Surprises

- The table and selected-file rebuild paths were already pin-aware; only the
  tree rebuild omitted pin state.
- `get_pin_marker` used a literal space for unpinned files, which made
  unpinned rows carry an alignment placeholder. Returning an empty marker
  enables the intended suffix-without-trailing-placeholder format.

## Explicitly not done

- No diff behavior changes.
- No modal rendering changes.
- No pin-model changes.
- No sort logic changes.
- No marker configuration additions.
- No selection-marker rendering changes.
