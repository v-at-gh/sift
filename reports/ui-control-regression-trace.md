# UI control regression and TRACE logging

## §0 Baseline

Worktree was clean on `dev` before changes.

```text
c8cada3 update python version in CI
a11c3d8 update python in CI
9d76576 docs(tui): synchronize English and Russian architecture docs with PanesViewHost and test maps
f615d8c feat(core): implement hierarchical .gitignore support and --no-gitignore flag
2947880 Dev (#1)
12ef70e chore(mypy): ruff formating and autofixes, major refactorings, type-check tests, mypy_path config, CI mypy job
3daddf7 apply ruff auto-fixes for `tests/`
a4e6bdf apply ruff auto-fixes
8fa6400 feat(logging): add view-filter observability
2b78981 feat(logging): instrument CurrentFileChanged and PreviewPane.load with TRACE level phases
```

| Check | Baseline |
| --- | --- |
| `uv run pytest -q` | 377 passed, 4 skipped |
| `uv run mypy src/sift tests` | Success, no issues in 96 source files |
| `uv run ruff check src/ tests/` | All checks passed |

## §1 Reproduction before the fix

| Control | Worked? | Notes |
| --- | --- | --- |
| File tree `x`, `l`, `h`, `H`, `j`/`k`, `enter` | Yes | Tree selection, expansion/collapse, and movement behaved as expected; tree code was unrelated to the failure. |
| View keys `1`–`5`, `ctrl+tab` | Yes | Active view and focus moved to the requested view. |
| Actions pane `a` | **No** | The pane stayed visible; the action passed a bound method instead of calling `is_hidden()`. |
| Extensions pane `e` | **No** | Binding referred to an action method that did not exist on `SiftApp`. |
| Extension visibility `X` | **No** | Its configured action method had also been removed, so the selected extension did not toggle. |
| `ctrl+,` Settings / `ctrl+shift+,` Config | **No** | Neither shortcut opened a modal. Textual split the literal comma in each binding into separate key alternatives. |
| `d` for DUMP | N/A | No DUMP key is configured; DUMP is a button. |
| View and Selection filter input | Yes | Typing updated the respective pending value; debounce committed the view filter after 250 ms and selection count after 150 ms. |
| Actions-pane DUMP button | Yes | Opens the output-path modal when files are selected. |
| Transform checkbox | Yes, when enabled | An unselected/unsupported transform is intentionally disabled; after selecting a supported file it toggles normally. |
| Extension row click | Yes | Clicking the selected extension changed its enabled state. |
| Settings Apply/Cancel | Yes | Modal button handlers worked when the modal was pushed; the keyboard shortcut to open it did not. |
| Settings per-view SettingButton | **No** | The section’s inherited `height: 1fr` made sections overlap; hit-testing landed on the next section instead of the button. |
| Focus | Yes | Initial focus was `file-tree` (`FileTreeView`); explicitly focusing the tree worked; tab changes focused the active view; opening DUMP focused `dump-path-input`. |

Enabled app buttons worked; a disabled transform checkbox correctly ignored clicks before a compatible selection existed. Per-view SettingButtons were an exception: they appeared in the DOM, but overlapping section geometry prevented mouse clicks from reaching them.

## §2 Root cause

The pane/action regression was introduced by **`2947880` (`Dev (#1)`)**, not by the later `PanesViewHost` addition in `9d76576`. The app still constructs a `TabbedViewHost`; the panes host is isolated to its own tests.

In `src/sift/tui/app_actions.py`, `2947880` replaced `action_toggle_extensions` with `action_toggle_sidebar` while `build_bindings()` continued to dispatch `toggle_extensions`. It also removed `action_toggle_visibility`, leaving the `toggle_visibility` binding without a target. The same change dropped the call parentheses from `pane.is_hidden()` in `action_toggle_actions`, so `not pane.is_hidden` was always false and the pane never toggled. The preceding version had working handlers for all three actions.

The comma shortcuts are a separate earlier defect: `5d2895c` and `f82aee8` added literal `ctrl+,` and `ctrl+shift+,` binding strings. Textual treats commas in `Binding.key` as separators, resulting in malformed alternatives (including an empty key), rather than a literal comma key.

The SettingsModal per-view buttons had a separate layout defect introduced with the modal in **`5d2895c`**: `.view-section` inherited `Vertical`’s `height: 1fr`, so its rows overflowed and overlapped following sections. Mouse hit-testing therefore selected a section container rather than a SettingButton.

Existing tests missed the regressions because smoke tests mostly pressed keys without asserting state, pane widget tests invoked `set_hidden()` directly, and settings modal tests pushed the modal directly rather than testing its app shortcut or mouse hit targets. The action-name binding test checks the names but not whether matching `action_*` methods exist. The PanesViewHost tests use a minimal standalone host and do not mutate global app state.

## §3 Fix

- Restored `action_toggle_visibility` and `action_toggle_extensions` with their previous behavior and action names.
- Fixed `action_toggle_actions` to call `is_hidden()` and restore focus to the active view after toggling.
- Changed the settings/config key names to `ctrl+comma` and `ctrl+shift+comma`.
- Set settings `.view-section` height to `auto` so per-view controls occupy their actual rows and are mouse-clickable.
- Added two regression tests covering the pane/action shortcuts, visibility toggling, both modal shortcuts, SettingButton clicks, and real checkbox/extension-row clicks.

## §4 TRACE design and verification

- **Actions:** override Textual’s public `App.run_action()` and trace the action name plus focused widget id/class. This centrally captures actions dispatched by bindings.
- **Buttons:** trace `Button.Pressed` in the app-level bubbling handler. This captures app buttons and modal buttons; tests cover DUMP, Dump Cancel, and Settings Cancel.
- **Keys:** trace unmatched keys in `on_key`, filtering against Textual’s active binding chain so bound keys are not mislabeled. No focus-change instrumentation was added.

Each hook checks `logger.isEnabledFor(TRACE)` before formatting details. Existing phase TRACE instrumentation was left unchanged.

Live `SiftApp` pilot with the logger at TRACE:

```text
TRACE sift.tui: action.dispatch name=toggle_current focused=file-tree:FileTreeView
TRACE sift.tui: key.unbound key=question_mark focused=file-tree:FileTreeView
TRACE sift.tui: button.pressed id=dump-btn class=Button focused=dump-btn:Button
TRACE sift.tui: button.pressed id=dump-cancel class=Button focused=dump-btn:Button
```

## §5 Tests

Six tests were added: two regression tests and four TRACE tests for action dispatch, button presses (including modal buttons), unbound keys, and suppression at DEBUG level.

## §6 Verification

| Check | Result |
| --- | --- |
| `uv run pytest -q` | 383 passed, 4 skipped |
| `uv run mypy src/sift tests` | Success, no issues in 98 source files |
| `uv run ruff check src/ tests/` | All checks passed |
| `uv run ruff format --check src/ tests/` | 104 files already formatted |
| `git diff --check` | Passed |

Post-fix pilot checks confirmed initial tree focus; tree expansion, collapse, collapse-all, movement, and selection; all five view keys and `ctrl+tab`; filter pending values and debounce; pane visibility and extension toggling; enabled checkbox/extension clicks; clickable per-view SettingButtons; and settings/config modal shortcuts. Existing tests confirmed modal buttons and DUMP behavior.

## Surprises

The pane host itself was not active in `SiftApp`, and its isolated tests were not the cause. The button symptom had two different causes: disabled transform controls without compatible files (expected) and overlapping SettingsModal sections (fixed). The keyboard actions and modal shortcuts were separate dispatch defects.
