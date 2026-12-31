# CLAUDE.md

Guidance for Claude Code (claude.ai/code) and contributors working in this repository: what the code is, where
things live, and the rules and pitfalls that aren't obvious from reading one file. **History** — which version
added what, measurement stories, per-PR detail — lives in `TODO.md` ("Recent evolution chapters", "Next phases")
and in git, not here. Keep this file a map: when a feature lands, add or adjust its few lines here and put the
story in TODO.md.

## Golden rule

> **Il faut que nos features deviennent des évidences.** — Our features must become obvious.

DJs love the features but get lost in how many there are. Every change is judged on whether a DJ finds and uses it
without reading docs: playful, easy-to-pick-up interfaces, workflows and integrations; the next step always visible
(one clear primary action, plain words, status at a glance); the app comes to the DJ (it notices what's missing and
offers the fix) rather than waiting to be explored. A feature that works but isn't obvious isn't done.

## What this project is

DJ MIDI Studio (`djmidi`): a PySide6 desktop app for DJs. It started as an editor for Serato DJ Pro MIDI mapping
XML (16,000+ lines in real files) and grew into:

- **Mappings**: parse, view (By Channel / By Deck / By Controller), edit with undo, validate, export (Serato
  byte-for-byte round trip; Traktor `.tsi`, rekordbox CSV and Mixxx XML read, some written).
- **Controllers**: a plugin catalog of controller profiles (MIDI triggers → physical control names), photos with
  measured control positions, a clickable emulator, live MIDI monitoring, sync sets (LED/init messages), macros,
  MIDI routing/remapping, the Atelier (controller features instead of raw MIDI).
- **Music library**: scan the DJ's collection, tags, genre taxonomy, BPM/key, playlists, set preparation, Stage
  Mode — strictly non-destructive towards the collection and other DJ software.

Audience: DJs, who get release builds, not source. Quality bar and the user's own rules are in the memory files;
the two that matter everywhere: **never fabricate controller MIDI data or DJ-software names** (only official
docs, real captures or real exported files), and **never write the user's real Serato / Traktor / rekordbox
files or audio collection** unless a feature exists exactly for that and the user triggers it.

## Commands

This project uses `uv` (build backend `uv_build`, Python `>=3.14`).

```bash
uv sync --group dev                 # dependencies (dev group: pytest, xdist, ruff, Ableton Link, ...)
uv sync --extra analysis            # optional librosa for BPM/key estimation and waveforms
uv run pytest -n auto               # full suite in parallel (pytest-xdist), ~20 s
uv run pytest tests/test_parser.py -k roundtrip   # one test
uv run ruff check src/ tests/       # lint (don't run `ruff format` on existing files: it reflows them)
uv run djmidi                       # launch the GUI
bash scripts/test.sh quick|all|quality            # what the pre-commit hook / CI run
bash scripts/update_translations.sh               # lupdate + lrelease (FR, DE)
```

`tests/conftest.py` creates a `QApplication` (`QT_QPA_PLATFORM=offscreen`), gives **every test its own
workspace and preferences file**, pins the library DB to `:memory:`, never joins the real Ableton Link session (a fake `aalink` that refuses; tests fake their own), restores the controller / taxonomy /
geometry registries and the plugin-enablement filter after each test, deletes leftover top-level widgets, and
never installs a translator (the suite always sees English). Tests run in parallel: never share state through a
fixed file path; use `tmp_path`.

## Conventions every change follows

- **Translations**: every user-visible string goes through `self.tr(...)` (context = class name) or, in Qt-free
  modules, `djmidi.i18n.QT_TRANSLATE_NOOP(context, text)` plus an optional `translate: i18n.Translate` argument
  (English default; the GUI passes `gui.translation.translator(context)`). Use `self.tr("… {name} …").format(…)`,
  never an f-string inside `tr()`. A module that gains marks must be added to `SOURCES` in
  `scripts/update_translations.sh`. After `update_translations.sh`, fill every `type="unfinished"` entry in
  `src/djmidi/translations/djmidi_{fr,de}.ts` (same `{placeholders}`, tags, `&` mnemonics), re-run, commit the
  `.ts` and `.qm`. `tests/test_i18n.py` fails on untranslated or stale catalogues; `test_untranslated_strings.py`
  fails on a widget-text literal outside `tr()`. Code must never compare against translated text (use item data
  / indexes / English keys).
- **Help**: every tab/tool window has `?` buttons (`gui/help_button.py`, texts in `gui/help_texts.py`, marked
  `HelpTexts`). Bold labels in a translated help body must match that language's button labels
  (`tests/test_help_labels.py`). Each help entry links a `docs/enduser/features/*.md` page.
- **Small windows**: nothing clipped or squeezed at small sizes (issue #19). New dialogs use
  `gui/window_size.py` (`fit_to_screen`, `usable_minimum`, `keep_wrapped_text_visible`, `keep_tab_titles_whole`)
  and join `WINDOWS` in `tests/test_small_windows.py` (checked in EN/FR/DE, offscreen screen 800×800). Wide rows
  of panels use `window_size.ResponsiveRow` (stacks when narrow); other wide rows go in a `QScrollArea`. A `QSplitter` blocks height-for-width: avoid it around wrapped labels in dialogs. Action-button rows of more
  than ~4 buttons go in an `action_groups.FlowLayout` (they wrap) rather than a `QDialogButtonBox`. A question or report
  over a list that can grow (files, tracks, playlists) uses `gui/list_dialog.confirm_list` / `show_list` (every
  row in a table, Cancel default), never a `QMessageBox` with a joined list; any other long `QMessageBox` text is
  made scrollable app-wide by `gui/message_box_fit` (installed in `gui/app.py`).
- **Buttons**: a panel with several actions groups them with `gui/action_groups.action_section(title, [(button, role)])`
  (titled sections, a flow layout that wraps, the `chip` look and a role icon, a tooltip on each). Icons are the app's
  own line icons (`gui/icons.line_icon(role, theme.colors()["icon"])`, redrawn on a theme switch by
  `icons.recolour_buttons`), never `QStyle.standardIcon`; build custom QSS from `theme.colors()` and restyle on
  `theme.signals.themeChanged`, never hardcoded dark colours; every QPushButton has the pill look
  (theme.py). Empty lists/tables get a `gui/empty_state.EmptyState`. Every other text button gets
  its icon automatically (`gui/button_icons`, installed in `gui/app.py`: role from the English source text through the
  `.ts` catalogue, or the button box's standard button); extend `ROLE_KEYWORDS` rather than setting icons by hand.
- **Accessibility**: icon/glyph-only buttons get a tooltip (`gui/accessibility.name_icon_buttons` turns it into
  the accessible name); `tests/test_accessibility.py` checks names, Tab focus and contrast.
- **Docs**: `docs/enduser/` (features for DJs; one `features/<feature>.md` per feature, listed in the feature
  tables of the root `README.md`, `docs/enduser/README.md` and `docs/enduser/features/README.md`) and
  `docs/developer/` (services, design, CI). Every page follows one template (title, `>` summary, `📍` breadcrumb,
  `## Table of Contents`, content, `## Related` / `## In this section`); `tests/test_docs.py` enforces it and every
  relative link. Features are grouped in six categories (Your controllers, DJ software mappings, Live and on
  stage, Music and sets, Tests and checks, The app), the same in the three tables; a new feature joins one.
  Root community files: `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`, `CODE_OF_CONDUCT.md`,
  `CHANGELOG.md`, with `.github/ISSUE_TEMPLATE/` forms (blank issues stay on: the app opens pre-filled ones). Screenshots come from `scripts/capture_docs_screenshots.py` (throwaway preferences/library).
- **Delivery** (maintainer's workflow): branch → `feat:` (code + tests + translations) → `docs:` →
  `release: prepare vX.Y.Z` (`uv version` + `uv lock`) → PR. No tag by hand: on merge,
  `tag-release-on-merge.yml` tags the merge commit `vX.Y.Z-<branch slug>` and builds/publishes the release (a version
  already tagged — docs-only merge — releases nothing).
  Docs-only changes get no bump or tag. Merge only with the maintainer's OK.
- **Verify in the app**, not only in tests, for anything visual: render the real `MainWindow`/dialog offscreen to
  a PNG and look at it.

## Several agents at once: one worktree each

The maintainer's main checkout (the folder their IDE opens) is **never** an agent's workspace: no `git checkout`,
no new branch, no commit, no `uv run` there, because another session or the IDE uses it. Every agent works in its own
worktree off `origin/main`: `git worktree add ../djmidi-<slug> -b feat/<slug> origin/main` (then
`uv sync --group dev` there), or Claude Code's worktree isolation. Reading the main checkout is fine. Before
merging, merge `origin/main`, keep main's `pyproject.toml` / `uv.lock` / `.qm`, bump above main's version and
re-run `scripts/update_translations.sh`, because parallel sessions race on versions and catalogues. Remove the
worktree once its PR is merged.

## Working with Claude Code (token budget)

Sessions are set up by `tools/claude/` (see its README: `install.py` for any OS, status line, plugins, habits).
Keep context small: subsystem detail goes in that folder's `CLAUDE.md`, not here; run tests with `-q`;
`/clear` between features; the delivery steps are the `deliver` skill.

## Code map

### Serato mapping model (`model.py`, `parser.py`, `exporter.py`, `validator.py`)

- XML shape (reference fixture: `data/xdj_xz-ddj_xp2-4decks.xml`, the user's real config): root `<midi>`, a flat
  list of `<control channel event_type control>` (the raw trigger) holding `<userio event="click|output">`, whose
  children are mapping elements (tag = Serato function, attrs `deck_set`/`deck_id`/`slot_id`) with a
  `<translation action_on behaviour>` and optional `<alias name value>`.
- `<case><condition><modifier_N operator="equal" cmp_value/></condition><userio…/></case>` = SHIFT/modifier
  layers: `model.Case`/`Condition` on `Control.cases`, round-tripped byte for byte. **Read bindings with
  `model.iter_bindings(control)`** (yields `(UserIO, Case | None)`), never `control.userios` alone; a binding's
  layer is `condition_of(case)`. Layers are editable (#434): Qt-free `case_edit.py` returns new
  `(userios, cases)` lists for one control (`set_conditions`, `move_into_layer`, `remove_layer`; modifiers and
  operators offered come from the file, `known_modifiers`/`known_operators`), applied by
  `gui.commands.SetControlLayersCommand` (one undo step) → `MainWindow._on_layers_changed` (rebuild, reselect).
  The panel applies every layer edit to all identical copies of the control (#440,
  `case_edit.identical_copies` = same trigger and same exported XML; `*_everywhere` replay it by position).
  By Deck offers the same edits on a `MappingGroup` (#448, `EditPanel._build_group_layer_box`, reselected by
  `_select_deck_group_like`).
- `exporter.py` round-trips the sample byte for byte; keep it that way (`tests/test_parser.py` roundtrip).
- **The 10x duplication**: every unique trigger appears exactly 10 times in the real file, and deleting copies
  breaks the config in Serato. It's load-bearing: `validator.py` reports identical duplicates as `info` only;
  never turn that into an error or a "dedupe" suggestion. Views group copies (`gui/mapping_group.MappingGroup`)
  and edit them atomically.
- `validator.find_deck_conflicts`: triggers binding two distinct functions on one deck (per condition layer).
- Serato function names (`function_names.py`, test-pinned): the tags of our real exports and of the maintainer's
  Serato 5.1 learn, plus `serato_public_tags.PUBLIC_TAGS` (other DJs' Serato-saved XML on GitHub, accepted as real
  files on 2026-11-28; a tag needs a second author or the Serato-binary symbol list, sources kept, re-cased only).
  Never invent a tag; the meaning of slots and `codfather_*` stays unconfirmed.

### Where the detail lives (loaded on demand)

Each subsystem's working notes sit in a `CLAUDE.md` inside its folder; Claude Code loads it when it works there.
**Before touching a subsystem from outside its folder, read its notes:**

| Subsystem | Notes |
|---|---|
| DJ software plugins (Serato/Traktor/rekordbox/Mixxx formats) | `src/djmidi/software/CLAUDE.md` |
| Controller catalog, profiles, community | `src/djmidi/catalog/CLAUDE.md` |
| GUI shell, geometry, layout views, emulator, **Live MIDI** (`midi_io`, jogs, clock, routing), sync sets, macros | `src/djmidi/gui/CLAUDE.md` |
| Atelier, Designer, Serato export, controller library | `src/djmidi/atelier/CLAUDE.md` |
| Music library, taxonomy, DJ library formats | `src/djmidi/library/CLAUDE.md` |
| Mix Together (remote mix, phases 0-14) | `src/djmidi/remote_mix/CLAUDE.md` |

### Other services

- **Startup check** (golden rule): Qt-free `startup_check.check_startup` (ports vs catalog, captures, LED data, sync
  sets, macro ports; statuses ok/todo/blocking, one action per item, stable ids) → `gui/startup_check_dialog.py`
  (cards per device). Opens at startup instead of Helpful Notes when a non-dismissed item needs the DJ
  (`ui/startup_check_dismissed`, `ui/startup_check_show`); a controller outside `CHECKED_BY_THE_PROJECT` (the maintainer's units) gets the `never_checked_community` wording (`StartupItem.wording`, same step) and the guided check ends on **Submit to the project…** as default; `MainWindow._on_startup_action` opens the matching tool. `startup_check.journeys(report)` = a `Journey` per device (known / checked / lights / scene, `next_item`) → the Dashboard's Your setup card (`IntroductionView.set_journeys`: ●●○○ 2/4, the next step's button; the step list below keeps the rest).
  Macro triggers bound in the controller's Serato XML (files named after it, `serato_files_for`, read-only) get
  **Move to <free pad>** (same pad mode, `free_pad`; `MainWindow.move_macro_trigger`). `watch_plugged_devices` (3 s,
  real app) re-checks when an input appears and opens only for items not shown yet.
- `user_paths.py`: the workspace (`~/Documents/DJ MIDI Studio`, `DJMIDI_WORKSPACE`) with `Controllers`, `Sync`,
  `Macros`, `Drafts`, `Logs`, `Exports`, `Snapshots`. `backup.py`: workspace backup/restore (validated, atomic).
- `file_locations.py`, `snapshots.py`, `mapping_diff.py` (semantic diff counting copies), `deck_copy.py`,
  `function_search.py` / `search_text.py` (accent-insensitive tokens), `command_palette.py`, `live_ready.py`,
  `first_run.py`, `hardware_session.py` (checklist of hardware-only checks, Help menu), `problem_report.py` and
  `catalog/community.py` (pre-filled GitHub issues, nothing sent by the app), `update_check.py` (silent offline,
  never downloads), `startup_timing.py`, `midi_export.py` (Live Monitor log as SMF).
- **Tests menu** (between Macros and Help, `MainWindow._build_tests_menu`): Test Center first (`gui/test_center.TestCenter`: startup-check items still needing the DJ on top, then the menu's own actions as cards grouped My controllers / My DJ software / My live; `MainWindow.open_test_center`), Live Dashboard, then the submenu `All Tests and Tools` (`_all_tests_menu`) with: Hardware Scenarios (`hardware_session.CHECKS`, each
  `Check.tool` → a button → `MainWindow.open_test_tool`), Check a Controller, Serato MIDI Learn (Qt-free `serato_learn.STEPS`
  → `gui/serato_learn_dialog.py`: countdown, one note on the IAC bus, its echo via the Live Monitor), Check a Serato Export
  (Qt-free `serato_check.CHECKS` → `gui/serato_check_dialog.py`: a `serato_export` test preset written as `djmidi-check.xml` into
  Serato's MIDI folder only on the DJ's click, each check sent on channel 16 after a countdown, works/fails saved in `Logs`; SHIFT and
  knob learn can't be checked from IAC), Record / Analyse a
  set, MIDI Latency Test. New hardware checks go in `CHECKS`, not in a separate script. `controller_benches` adds to `CHECKS` a bench per catalog controller (every control → `TOOL_PROFILE_CHECK`, every light → `TOOL_LIGHTS`); titles are `{controller}` templates, shown with `check_title`.
- Cheat sheet: `gui/cheat_sheet.py` (Qt-free) → PDF (`cheat_sheet_pdf.py`) or self-contained HTML.
- Build: `scripts/build.sh` (PyInstaller; bundles `docs/`, `controllers/` and, when the `analysis` extra is installed as in CI, librosa — checked by `smoke_test_executable.py --require-analysis`), `scripts/macos_signing.sh`
  (skips cleanly without credentials), `scripts/smoke_test_executable.py --screenshot`.

## Known gaps waiting on hardware or the maintainer

Tracked in `TODO.md` (Phase 9 / "Waiting on hardware") and in the Hardware Session window: DDJ-XP2 1/2X / 2X
notes, a hardware confirmation of the CMD Micro / Studio 4a jogs (turning on screen from the maintainer's Traktor
export + Mixxx since #442: Micro CC 17/33, Studio 4a CC 26/58; the Studio 4a's pitch bend is its pitch fader), real LED probing and Pioneer colours, Serato
Play/Cue/Sync tag names (#194), Traktor default settings for more commands (#233), a Traktor import of the `.nml` export,
macOS notarization (Apple Developer account).
