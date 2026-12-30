# Column Alignment and Width Stability Report

## §0 — Baseline & Investigation Findings

### Q1 — Right-alignment mechanism in Textual DataTable
- **Findings**: Textual DataTable renders Rich `Text` objects correctly in cells. Using `Text(value, justify="right")` for cell values when calling `add_row` and `update_cell` successfully pins numbers and dates to the right edge of their respective columns.
- **Chosen mechanism**: Wrap cell contents for length, mtime, and ctime in `Text(..., justify="right")`.

### Q2 — Column width stability
- **Findings**: Previously, the `name` column used `width=None` (auto-sizing based on content). When tree nodes were expanded (increasing indentation prefix like `│   └── `) or long filenames appeared, the `name` column grew, pushing fixed-width columns (`length`, `mtime`, `ctime`) to the right.
- **Chosen mechanism**: 
  1. Default `name` column width to 50 when `width=None`.
  2. Implement dynamic column resizing via `on_resize` handler in `SiftDataTableView` that computes `name_width = widget_width - sum(other_column_widths) - padding`, keeping the `name` column filling available space while keeping subsequent columns (`length`, `mtime`, `ctime`) at stable x-coordinates.

### Q3 — Which columns are right-aligned
- **Chosen mechanism**: Key convention (`"length"`, `"mtime"`, `"ctime"`) across views (`FileTableView`, `FileTreeView`, `SelectedFilesView`), wrapping their displayed text/values with `Text(..., justify="right")`.

### Q4 — Empty/None cells
- **Findings**: Placeholder rows (such as SelectedFilesView `"no files selected"`) with `Text("", justify="right")` render blank correctly without any visual artifacts.

---

## Implementation Summary

### Files Changed
1. [base.py](../../src/sift/tui/widgets/base.py) — Added `on_resize` / `_update_name_width` logic in `SiftDataTableView`, set default name column width when `width=None`, and right-aligned size updates in `set_human_sizes`.
2. [file_table.py](../../src/sift/tui/widgets/file_table.py) — Right-aligned `length`, `mtime`, and `ctime` cells using `Text(..., justify="right")`.
3. [file_tree.py](../../src/sift/tui/widgets/file_tree.py) — Right-aligned `length` and `mtime` cells using `Text(..., justify="right")`.
4. [selected_files.py](../../src/sift/tui/widgets/selected_files.py) — Right-aligned `length` and `mtime` cells and placeholder row cells.
5. [app.py](../../src/sift/tui/app.py) — Added defensive `NoMatches` suppression for `PreviewPane` during early mount events.
6. [test_column_alignment.py](../../tests/tui/test_column_alignment.py) — Added 6 comprehensive TUI tests covering cell right-alignment, name left-alignment, column width stability on tree expansion, and dynamic column resizing.

---

## Verification & Test Results
- **Pytest**: 436 passed, 4 skipped (all tests green).
- **Mypy**: Success: no issues found in 103 source files.
- **Ruff**: 109 files checked, 0 errors, 109 files formatted.
