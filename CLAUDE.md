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
workspace and preferences file**, pins the library DB to `:memory:`, restores the controller / taxonomy /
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
  relative link. Screenshots come from `scripts/capture_docs_screenshots.py` (throwaway preferences/library).
- **Delivery** (maintainer's workflow): branch → `feat:` (code + tests + translations) → `docs:` →
  `release: prepare vX.Y.Z` (`uv version` + `uv lock`) → PR. No tag by hand: on merge,
  `tag-release-on-merge.yml` tags the merge commit `vX.Y.Z-<branch slug>` and builds/publishes the release (a version
  already tagged — docs-only merge — releases nothing).
  Docs-only changes get no bump or tag. Merge only with the maintainer's OK.
- **Verify in the app**, not only in tests, for anything visual: render the real `MainWindow`/dialog offscreen to
  a PNG and look at it.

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

### Software plugins (`software/`)

Registry of DJ programs (`SoftwareDefinition`: parser, exporter, extensions, optional `signature` sniffer and
`change_summary`); `software.discover_plugins` imports every non-underscore module.

- `serato.py` — the XML above.
- `traktor.py` + `_tsi.py` + `binary_chunks.py` — real Traktor `.tsi` (`<NIXML>` holding a Base64 blob of nested
  "4-char tag + u32 BE size" chunks; `binary_chunks` is a generic codec for that framing). Export only re-labels
  changed bindings on a deep copy; adding/removing bindings raises `TsiError`. `_tsi.add_commands` adds a command
  as Controller Manager does (edit counter, CMAI + captured default CMAD, DCBM on learn; byte-exact on real exports, #233),
  only for commands in `NEW_COMMAND_SETTINGS`. Unedited export is byte-identical.
  Format notes and verification: `software/traktor/README.md`. Serato ↔ Traktor conversion is research-only until
  Serato's tag names exist.
- `rekordbox.py` — rekordbox `.midi.csv` mappings, read-only (`software/rekordbox/README.md`).
  `_rekordbox_commands.py` reads rekordbox's embedded `<MIDI_COMMAND_DATA>` table from the DJ's install at runtime
  (`load()` when a rekordbox mapping opens, real app only) → `function_names.function_name` shows rekordbox's labels;
  never shipped or copied.
- `mixxx.py` — Mixxx `.midi.xml`, read + in-place patch export (unedited export byte-identical on all 142 Mixxx
  2.5 mappings, read in place, never copied — GPL). `mixxx_export.py` builds a new Mixxx mapping from a profile.
- `_contract.py` / `check_software_plugin` + `scripts/check_software_plugin.py` + `examples/software-plugin/`:
  the plugin contract for contributors adding another DJ program.
- Saving any mapping goes through `safe_update.prepare_update` (diff preview, `.bak` next to the file).

### Controller catalog (`catalog/`)

- `_registry.py`: `ControllerDefinition`/`ControlInfo`, `register(definition, replace=False)`; one module per
  controller registers itself; `catalog/__init__.py` imports them. `CONTROLLER_NAMES`/`PAD_COUNTS` are computed
  live. `lookup()` checks every registered controller (and a definition's `alternate_channels`, a unit's
  channel setting — not decks, ignored by the Atelier) and can return several matches (the user's real setup mixes
  DDJ-XP2 and XDJ-XZ). `detect_controller(port)` matches port names (score 100 = exact `name`/`port_names`).
- Scope: discrete press/toggle controls (buttons, pad grids). Continuous controls (faders, knobs, jogs) are out of
  catalog scope; jogs are handled by `gui/jog.py` tables.
- **Adding a controller**: with official docs, write `catalog/<name>.py` (static entries + a pad lookup —
  `make_sequential_pad_lookup` or bespoke) and import it from `catalog/__init__.py`. Render PDFs at 300 DPI
  (`pdftoppm`) before trusting a reading; drop rows the document contradicts itself on. Without docs, use the
  Controller Setup tab (live learn or import an existing mapping) → it generates the module / installs a JSON
  profile.
- `codegen.py` (draft → `ControllerDefinition` / module source, `find_trigger_conflicts`, `definition_entries`),
  `profile.py` (JSON user profiles in the workspace's `Controllers/`, plugin id `user.<slug>`; built-in names are
  refused), `library.py` (optional profile library under `controllers/library/{rekordbox,mixxx,community}/`,
  installed on demand, never registered at startup), `community.py` / `community_ingest.py` (no-backend
  submission → GitHub issue → workflow → PR).
- Controller images: `controllers/hardware/<vendor>/<Model>/reference.png` (clean) and `reference-midi.png`
  (callouts); normalized by `scripts/process_controller_images.py` (process first, then measure). Pioneer images
  are copyrighted: personal/reference use only.

### Controller geometry (`gui/geometry.py`)

`CONTROL_GEOMETRY[controller][label] = ControlGeometry(x, y, w, h, shape, color)` — fractions of the **clean**
reference photo, measured by cropping/zooming the image (3–5x crops, saturated-component or luminance
analysis) and **verified on the running app's overlay**, not just a rendered check. Every registered controller
has geometry (tests needing one without use the `geometry_free_controller` fixture). Right-deck markers use a
`" (R)"` suffix. `resolve_geometry_label` maps a live hit's catalog name to a label (shift suffixes, pad numbers,
combined labels like `"PAD MODE 1/5"`). Keep `geometry._RIGHT_GRID_DECKS` and `layout._RIGHT_GRID_DECKS` in sync
(`test_right_grid_tables_stay_in_sync`). User profiles can carry their own markers (`gui/geometry_editor.py`,
mirrored by `sync_profile_geometry`).

### GUI shell (`gui/main_window.py` + `gui/main_window_parts/`)

`MainWindow` is split into mixins: `docks` (tool docks, emulator instances, the ☰ window menu), `mapping_views`
(trees, layouts, selection sync, edit panel, validation), `live_midi` (live event routing and batching), `files`
(open/save, recents, compare, backup, snapshots, deck copy), `macros`, `tools` (command palette, cheat sheet,
Layer Map); module constants/helpers in `_shared.py` (re-exported by `main_window`). Mixins use
`QCoreApplication.translate("MainWindow", …)` so their strings keep the `MainWindow` context. **Methods that use a
name tests monkeypatch on `djmidi.gui.main_window`** (`list_input_ports`, `list_output_ports`, `run_sync`,
`current_version`, dialog classes, …) stay in `main_window.py`, as do `__init__`, `_build_menu` and Qt event
overrides.

- `left_tabs` is a `gui/nav_tabs.NavTabs`: Dashboard · Controller (Setup, Images, Studio = the Atelier, Mapping →
  By Channel / By Deck / By Controller) · Music. It keeps a flat page API (`_tab_indexes[key]`,
  `setCurrentIndex`, `currentChanged(int)`, `tabText`) over the nested tabs; levels are styled by object name
  (`navTop` / `navSub` / `navPills`, theme.py). Tool docks: Live Monitor, MIDI Routing, MIDI Clock, Metronome, plus any
  number of Controller Emulator docks (`Tools → New Controller Emulator…`; only the set of open controllers
  survives a restart).
- Editing goes through `edit_panel.py` + `commands.py` (`QUndoStack`); the Music Library has its own undo stack.
- Selecting anything highlights matching cells in all three `ControllerLayoutView`s (`_update_layout_selection`);
  cross-tab navigation lands on the raw `Control` in By Channel.
- Toggles with real side effects go in Preferences (`PluginPreferences`), not the View menu. Session-only view
  toggles: Performance Mode, Stage Mode (`gui/stage_window.py`, fullscreen emulator + monitor + set panel).
- `_layout_settings()` returns QSettings in the real app and `None` in tests: anything persisting UI state or
  running only in the real app (startup sync, update check, first-run wizard, library suggestions) is gated on it.
- PySide6 gotcha: keep Python references to widgets set via `setCornerWidget` etc. (`self._preferences_button`),
  or they get garbage-collected.

### Layout views and the emulator

- `gui/layout.py` (Qt-free): `build_layout`, cell keys, `reverse_lookup(controller)` (every `ControlInfo` variant
  per cell, pad lookups brute-forced over their bounded domain), `pick_default_variant` / `resolve_side_aware_variant`
  (pad mode token, SHIFT), `PAD_BANK_RE`, `is_shift_variant` (a `KEY SHIFT` pad mode isn't SHIFT).
- `gui/layout_view.py`: `ControllerLayoutView` (Mapping tabs: card grid, or real-position mode on the photo when the
  controller has geometry), `draw_control_glyph`, `draw_reference_photo`. `gui/layer_toggles.py`: Controller /
  MIDI / Layout display layers (one photo at a time; Layout greyed on the MIDI picture, whose crop differs).
- `gui/controller_emulator.py`: `ControllerEmulatorView` / `EmulatorLayoutView` — click to dry-run resolve what the
  loaded mapping binds, optional live send (`gui/live_send.py`), drag knobs/faders (display only), pad-mode and
  SHIFT state (`gui/pad_mode.py`), radio-group output state (`gui/output_state.py`), pad colours for controllers
  with a documented palette (`pad_colours.py`, only Hercules Inpulse 500 — never add a palette without the table).
- `gui/controller_image_view.py`: the photo viewer with overlay, live flashes and jog notches.

### Live MIDI (`midi_io.py`, `gui/live_monitor.py`, `main_window_parts/live_midi.py`)

- `MidiMonitor.poll()` from a `QTimer` (never rtmidi callbacks: its ports are `midi_io.PolledInput`, rtmidi read with `get_message`, because mido's callback ports deadlocked CoreMIDI when a port opened while another received); `MidiEvent` strings match `model.Control`
  (1-based channel, `"Note On"`/`"Control Change"`, decimal data1). Notes, CC and **pitch bend** are converted:
  `midi_io.PITCH_BEND` events have data1 `"0"` and a 14-bit data2 (0-16383, `PITCH_BEND_CENTRE` 8192); note/CC
  consumers ignore them, the live path returns before the layouts (no selection change), the log, MIDI export,
  Stage Mode and hardware-session captures keep them.
- `_on_live_midi_event` order: jog ticks (`gui/jog.py`, per-controller tables, early return) → selection, flash,
  held state, knob values → consumers in priority (● Rec, profile check, hardware session capture, remap Learn,
  macro editor Learn, edit-panel Learn, else macro triggers). Output-direction events (`direction == "out"`, from
  the virtual monitor port Serato must be told to send to) drive latched LED state only.
- **Bursts**: views redraw through `gui/deferred_rebuild.DeferredRebuild` — batch per poll
  (`begin_batch`/`end_batch`), hidden views redraw on show, one shared flash-expiry timer. Never redraw a whole
  scene per event. `gui/freeze_watchdog.py` logs the GUI thread's stack after 5 s without response;
  `gui/qt_messages.install` (in `gui/app.py`) drops only Qt Multimedia's harmless "unrecognized channel" / FFmpeg lines;
  `logging_config.enable_crash_log` + `gui/click_trail.py` (clicks on item views and shortcut keys, at DEBUG) leave traces of native crashes; `MainWindow.closeEvent` logs who closes the window (window system or code, with the Python stack) and `app.aboutToQuit` is logged.
- **Record live set** (`session_recorder.SessionRecorder`): every polled event streamed to `Logs/live-*.jsonl`, no
  cap (the log keeps `_MAX_ROWS` = 500); starts monitoring every input if needed, stops with monitoring.
  "Record all" dataset (`djmidi-live-set/1`): `MidiMonitor.raw_sink` → `record_raw` keeps every other message as bytes
  (`"b"`), inputs plugged in while recording are opened (500 ms), companions `.manifest.json` / `.tracks.jsonl`
  (`HistoryWatcher`, read-only; Serato 4+ library DB copied at most every `LIBRARY_EVERY` s) / `.events.jsonl` (`LiveMonitorView.note_event`: deck, deck_alert, macro, port) all on the
  monotonic `t` (+ `wall_offset`). `djmidi --record-live-set` starts it at launch. Studio lamps: `gui/on_air.OnAirLamps`
  (menu corner + Stage Mode), polled each second from `MainWindow.on_air_lamps` (live set, ● Rec, Mix Together recording).
  **Machines Power-On…** (Qt-free `power_on.PowerOnSession`, `gui/power_on_dialog.py`): machines switched on one at a time while recording,
  settled after 3 s of silence (15 s while silent: an XDJ-XZ opens its two ports 10 s apart), `machine_ready` notes with counts and SysEx headers (`LiveMonitorView.power_on`).
  **Analyse a set…**: Qt-free `set_analysis` (presses per control, jogs via `gui/jog.py` tables, sequences ≤1.5 s,
  activity per 10 min; reads the standalone `bytes`/`b` formats too; faders/knobs named by Qt-free `continuous_controls.py`, official MIDI lists only) → `gui/set_analysis_dialog.py`.
- Deck layers (#550, Qt-free `deck_layers.DeckLayers`): reads each controller's deck-switch message (XDJ-XZ CC 102,
  DDJ-XP2 Note 60, value 127 on the new deck's channel) → the Live Monitor's `decks_label` (where each side is, ⚠ when
  two controllers differ). Sends nothing. `DeckLayers.alert` → `LiveMonitorView.deckAlertChanged` →
  `MainWindow._on_deck_alert`: `StageWindow.set_deck_alert` + a `SignalToast` over every app until they agree.
- Live Monitor log filters (#447, Qt-free `live_filter.LogFilter`): port / direction / kind / hide jogs, applied
  with `setRowHidden` (the event is stored on each row's first item); display only, nothing else is filtered.
- MIDI Learn (`midi_learn.py`): opens no port, rides the Live Monitor via `_ensure_learn_listening`.
- `midi_latency.py`: round-trip probe (needs something that echoes).
- MIDI Clock without Link: Qt-free `tempo_source.py` (`ListeningSource` over `remote_mix.beat_clock.ListeningClock` + `mark_one`, `TapSource`, `SetTempoSource` (clock master: the BPM typed in `tempo_spin`, phase kept on change, saved as `setTempo`), `AutoSource` = Link if peers, else sound, else taps), each a `LinkStateProvider` driven by `LinkClockFollower` (ticks re-anchored on the source's beat beyond `PHASE_TOLERANCE_BEATS`, recounted on a jump); Clock panel sources + `Sound to listen to` / `Tap` / `This is the 1` (`MidiRoutingView._tempo_source`). Click: Qt-free `click_track.ClickTrack` (click or sync pulse, pulses per beat, accent on the bar, offset, no double click across blocks) rendered into a Qt Multimedia output by `MidiRoutingView._pump_click` (10 ms, 60 ms queued). One Link session for every route (`tempo_source.SharedProvider`). Sync console: Qt-free `sync_check.py` (`ClockMeter`: tempo, jitter, offset from the reference's tick grid; `beat_offset_ms`; `verdict`) → `gui/sync_console_dialog.py` (Tests → Sync Console, reads every input's clock and a machine's sound, sends nothing; reference = `MidiRoutingView.clock_reference`). Top départ: Qt-free `top_depart.py` (`TopDepart`: learned Note On presses per port; `feed` → learned / start) ← `MidiRoutingView.feed_event` (first in `_on_live_midi_event`'s chain, consumes only a learn) → `top_start` = every route `start_on_next_bar`. Live Dashboard (View, Ctrl+Shift+L): Qt-free `live_overview.py` (`Master`, `RouteLine`, `HeardClock`, `ControllerLine`, `status` worst first) → `gui/live_dashboard.py` (fed every live event by `_on_live_midi_event`, own `PolledInput`s for heard clocks; catch-up = `LinkClockFollower.nudge` (per-route `beat_offset`) / `resync` (Stop, Start on the next 1); `MidiRoutingView.master` / `start_or_stop_clock`; Mix Together's shared controller = `live_overview.VirtualControllerLine` from `SharedSurfacePanel.dashboard_line` via `RemoteMixDialog.virtual_controllers` / `MainWindow._shared_controllers`).
- `midi_router.py` / `gui/midi_routing_view.py`: routes with value transforms and per-control `RemapRule`s;
  `replace_route` keeps a route's position; virtual remap port on macOS/Linux.

### Sync sets, scenes and macros

- `controller_sync.py` (Qt-free): `SyncMessage`, `ControllerSyncSet(controller, output_port, messages, scene)`,
  `resolve_output_port`, `run_sync` (one port open per set), `PlugInSyncTracker` (ports by identity; Windows'
  trailing index stripped only on Windows), `sets_for_scene` (active scene, else Default). Stored one JSON per
  (controller, scene) in the workspace's `Sync/` (`sync_store.py`), mirrored in preferences. Recorded via ● Rec or
  Controller Setup; edited in Preferences (`gui/sync_set_editor.py`).
- `midi_macros.py`: `MidiMacro` (steps with delays, triggers/sequences, toggle `alternate_steps`, scenes, wait
  steps, `simulates`), stored one JSON per macro in `Macros/`; `gui/macro_player.MacroPlayer` plays without
  blocking (shared ref-counted ports, released during long delays — Windows outputs take one client);
  `MacroTriggerMatcher` for controller-press triggers. Export/import bundles (`djmidi-macros/1`).

### Atelier (`atelier/`, `gui/atelier_view.py`)

Controller *features* instead of raw MIDI (epic #413). `features.features_for(controller)` → one `Feature` per
catalog entry and channel (stable id `section.name@channel`), with an LED output **assumed** (LED note = input
note, unverified) unless verified LED data exists (`led_data.py`, `Controllers/<slug>.leds.json`, recorded with
the LED probe). `actions.py` compiles/decompiles `FeatureAction`s (tap/press/release/value, LED on/off/value) to
`SyncMessage`s. `describe.macro_target(output_port, simulates)` is the single direction rule (controller port →
drive its LEDs; else `simulates` → imitate its presses). `scene.py`: LED state ↔ sync set (unknown messages kept
in place), `scene_coverage`. Rings of LEDs stay raw Control Changes in a scene (`Scene.ring_value`/`set_ring`), edited in the Atelier's Rings of LEDs box (light scene mode, shown only when `led_data.rings` has some). `remap.py`: remap rules from two features. `macro_edit.py`: macro steps from clicks (main or toggle `alternate_steps`, wait steps via `wait_step_for`).
The Atelier tab: scene designer (drafts per controller and scene, Save all / Send all; **Send to DJ software**
plays `Scene.software_taps` — a tap per lit button — to a non-controller port, never falling back to the controller), Remap tab over MIDI
Routing routes, Macros tab (clicks add steps; the scene's LED box hides). A press on the real controller while the Studio is shown (`AtelierView.feed_event`, in `_on_live_midi_event`'s chain after the Designer; `ensure_listening` on show) = a click on its photo (`press_feature`: scene pick, remap target, macro step). `gui/photo_picker.PhotoPicker` is the
shared click state machine (SHIFT, pad mode per side). Real LED probing and the Pioneer colour table are still
unverified on hardware; function assignment can now use the known tags (`function_names`, #194).

**Designer** (WYSIWYG, Controller → Designer): Qt-free `atelier/surface.py` (`Surface` = `Panel` matrices of any size placed on a board
(`Panel.x/y` in board units = 8 px, `panel_width/height`, `GAP_UNITS`; old files' `at` in half cells ×5; `Surface.snap` = magnet, `make_room` pushes covered matrices down; `History` = undo/redo snapshots, reset by `SurfaceDesigner._open`, Ctrl+Z taken via ShortcutOverride so the Edit menu keeps the mapping's; `Panel.colour` background; files without `panels` read as one grid) holding `SurfaceControl`s: kind (incl. jog, crossfader, strip), panel, cell, span `width`×`height` (`SPANS`), next free Note/CC, a `Function(tag, slot)` per "layer/deck", app-only colour, `conflicts`, `status`; saved as
`Controllers/<slug>.surface.json`, a profile sidecar) → `gui/surface_designer.py` (palette drag, `SurfaceCanvas` drop/move/
select, settings panel, autosave; `SurfaceCanvas.zoom` scales the painting and `board()` maps points back,
full screen moves the zoom bar and the board's scroll area into `_FullScreenBoard`, listening). Functions = `function_names.FUNCTION_NAMES` only.
`SurfaceDesigner.feed_event` (live chain, before macros, only while on screen): Learn, select the control touched,
or `Surface.add_touched` (Add each control I touch); `listen` = `_ensure_learn_listening`.
**Templates**: Qt-free `atelier/surface_templates.py` (`MATRICES` filled matrices, `SURFACES` whole layouts, real tags only, next free
messages) → New surface menu / Add a matrix menu (+ Custom size…). Reuse: `Surface.duplicate_panel(id, deck_shift)` (new messages, functions
moved decks on), `duplicate_control`, `remove_panel(with_controls=True)`, `surface.delete`; This surface menu.
**From the catalog**: Qt-free `atelier/surface_from_catalog.surface_from_controller` (a catalog controller's controls with their exact messages, a matrix per section and deck, rows and columns of the real unit from its photo positions (`positions` = `surface_designer.photo_box`, `real_cells`; else pads in `pad_columns`), plain layer / first bank / decks 1-2, no function) → New surface → A controller of the catalog.
**From my live set**: Qt-free `atelier/surface_from_set.py` (`recorded_sets` in `Logs`, `machines`, `surface_from_set`: one
machine's notes then CCs, most used first, exact message + `SurfaceControl.uses`, names from `set_analysis`, no function).
**Export for Serato**: Qt-free `atelier/serato_export.export` (normal layer, plus the SHIFT layer as `<case>` blocks on `modifier_1` when a Note On control has the function `modifier_1` — format Serato 5.2 saved and played on a DDJ-XP2, `serato_templates.SHIFT_5_2`; from the IAC bus the modifier never turns on —, each template on its own message type — notes, and the 5.2 learn's effect knob CC written as learned (`Template.fixed`) —, one deck per control, each
`<control>` written `COPIES` = 9 times as Serato 5.1 saves its files; loaded and played in Serato 5.1 on 2026-12-04: hot cues, Play, Sync) from `atelier/serato_templates.TEMPLATES` (one real binding per tag, checked
against its file by `tests/test_serato_export.py`; the 5.1 learn's output block kept, 4.0 LED values not). Never into Serato's folder. **Cheat sheet**: Qt-free `atelier/surface_sheet.to_html`
(grid per layer, functions per deck) → Exports, opened in the browser. **From a Serato mapping**: Qt-free
`atelier/surface_from_serato.surface_from_config` (first copy of each trigger, click bindings outside `<case>`, deck_id+1; read
from a temp copy); import → export keeps every binding of the reference fixture (test).

**Controller library** (#451): `atelier/captures.py` keeps the guided check's verdicts per controller
(`Controllers/<slug>.captures.json`, one per check item *and* DJ software — a DDJ-XP2 sends other notes, and
has pad modes 5-8 at all, only while Serato drives it), `atelier/library.py` merges catalog + captures + LED data
per `Feature` (`knowledge_for`) and audits per physical control (`audit_controls`, `audit_text`). The guided
check is `gui/profile_check.py` + `gui/profile_check_dialog.py` (tabs Check / Lights / Audit, photo frame via
`gui/control_photo.py`): a held SHIFT is never the asked control, presses are judged over a short window
(double / long press), MIDI-OUT sections are not asked, lights are asked one per address (plain layer, first
pad bank, decks 1-2). LED data only counts as verified once seen lit. Nothing lit first tries `LOOK_VALUES` (0, 1, 64, 2, 5) one click each, then saves "no light". A value found is tried first on the rest of the category (`learned_values`, from the saved LED data). `ControllerDefinition.pad_rows_from_bottom_with` (DDJ-XP2: no software) makes `photo_names(feature, software)` frame the row-flipped pad. Unknown colours are found on the unit: the LED probe tries every value / channel, `gui/colour_chart_dialog.ColourChartDialog` lights a whole category with one value per light (pages up to 127) and saves the colours typed for every light; the light show plays each colour named. `LedRecord.kind` = `RING_LED` keeps a ring of LEDs (Control Change, value N = LED N of `positions`, `ring_id`), not a catalog feature; the light show turns one LED round the rings. `gui/ring_finder_dialog.RingFinderDialog` (Lights → Rings of LEDs…) hears a turned knob's CC (`ProfileCheckDialog.feed_event` forwards to it first), goes round and saves the ring and the knobs next to it, with the off value found by All off (`LedRecord.off_value`; the Studio's 0 sends it). The Feature card shows `library.knowledge_of` (cached
`knowledge_index`); `ProfileCheckDialog.libraryChanged` / `AtelierView.libraryChanged` →
`MainWindow._on_controller_library_changed` refresh the Atelier (`refresh_library`, draft kept), emulator cards
and the audit. `catalog/profile.py` skips these sidecar
files (`is_sidecar_file`). Nothing here edits a profile.

### Music library (`library/`, `taxonomy/`, `gui/music_library_view.py`)

Rules: **read-only towards the collection and other DJ software** except explicit, user-triggered writes, each
surgical and logged. Qt-free modules; the tab is a thin view over `library/workspace.py`.

- `db.py` `LibraryDB` (SQLite index beside preferences; `DJMIDI_LIBRARY_DB` overrides; opened lazily on first
  show): tracks (path/size/mtime/missing), `track_metadata` cache (re-read when mtime changes), playlists,
  settings, analysis suggestions, notes, play stats, change log, waveform cache. Schema upgrades in place.
- `scanner.py` (incremental, flags missing instead of deleting), `metadata.py` (mutagen; `MANAGED_FIELDS`
  allowlist; frame-level writes only — Serato `GEOB`/`serato_*` and Traktor `PRIV` frames stay byte-identical;
  `clean_noise_frames`), `cover_art.py` (front cover only), `analysis.py` (Camelot mapping; librosa estimates
  behind the optional `analysis` extra, gap-filling only, user-confirmed), `waveform.py`.
- Formats: `serato_library.py` (crates only, never `database V2`), `traktor_library.py` (`collection.nml`
  streamed with `iterparse`; standalone single-playlist `.nml` export), `rekordbox_library.py` (`export.pdb`,
  hand-written from the crate-digger spec), `rekordbox_master.py` (rekordbox's own `master.db` and USB OneLibrary `exportLibrary.db`, paths relative to the stick: copied to a temp folder,
  opened by the optional `rekordbox` extra = pyrekordbox/SQLCipher, plain SQL; playlists for Import/Compare, history;
  never the DJ's file; tests use a plain SQLite file with the real table names), `history.py` (Serato/Traktor play history, read-only; Serato DJ Pro 4+ writes it to `~/Library/Application Support/Serato/Library/master.sqlite`, not `History/Sessions`: `serato_master.py` reads a copy of it and its `-wal`), `rekordbox_xml.py` (a playlist as
  Pioneer's published rekordbox XML import format, #441; new file only, untested in a running rekordbox;
  `read_playlists` reads one back, read-only, for Import / Compare, #446).
- Features: `playlist.py` (harmonic/BPM compatibility, simple draft order, receding-horizon mix path),
  `taxonomy/` (genre families, aliases, fuzzy suggestions never auto-applied), `smart_playlist.py`,
  `set_prep.py` (hand-ordered set, transitions, order proposal, generate from library, stage notes),
  `relink.py`, `duplicates.py` + `discard.py` (Trash only, via injectable trash function; never a hard delete),
  `dj_playlists.py` (repoint Serato crates / Traktor playlists after a preview, refused while the software
  runs, backed up in Snapshots) + `dj_playlist_repair.py` (finds dangling crate/playlist entries and their one
  replacement: change history, unique file name, unique title+artist; `DJMIDI_DJ_HOME` keeps tests off the
  real home),
  `drive_export.py` (#454: copy a playlist's files to a drive, never moving them, FAT-safe names, resume,
  space check, then a Traktor `.nml` of the copies; Serato/rekordbox drive layouts not written until documented),
  `health.py`, `stats.py`, `rename.py` / `organize.py` (inside library roots, never in protected DJ folders),
  `change_log.py` (every file write logged and revertible), `playlist_compare.py`, `gig_journal.py`.
- Performance at ~85k tracks matters: the table model sorts itself, the proxy only filters, no-op filter changes
  are skipped (`tests/test_library_perf_budget.py` counts operations, not seconds). Long work runs in `QTimer`
  slices or a worker thread; the SQLite connection stays on the GUI thread.

### Other services

- **Startup check** (golden rule): Qt-free `startup_check.check_startup` (ports vs catalog, captures, LED data, sync
  sets, macro ports; statuses ok/todo/blocking, one action per item, stable ids) → `gui/startup_check_dialog.py`
  (cards per device). Opens at startup instead of Helpful Notes when a non-dismissed item needs the DJ
  (`ui/startup_check_dismissed`, `ui/startup_check_show`); `MainWindow._on_startup_action` opens the matching tool. `startup_check.journeys(report)` = a `Journey` per device (known / checked / lights / scene, `next_item`) → the Dashboard's Your setup card (`IntroductionView.set_journeys`: ●●○○ 2/4, the next step's button; the step list below keeps the rest).
  Macro triggers bound in the controller's Serato XML (files named after it, `serato_files_for`, read-only) get
  **Move to <free pad>** (same pad mode, `free_pad`; `MainWindow.move_macro_trigger`). `watch_plugged_devices` (3 s,
  real app) re-checks when an input appears and opens only for items not shown yet.
- **Mix together from two places** (`remote_mix/`): phase 0 = Qt-free `remote_mix/probe.py` (`ProbeSession`, UDP
  `djmidi-mix/1` JSON ping/pong on port 47800, NTP-style round trip/offset, remote Link beat moved onto the local
  clock → phase gap; `summarise`/`verdicts`/`report_markdown`; host answers only its first peer) →
  `gui/remote_mix_dialog.py` (the Mix Together tab). Link via `link_reader_from(AalinkStateProvider)`.
  Phase 1 = `remote_mix/bridge.py`: `LinkFollower` (offset from the fastest recent round trip, tempo copy, beat
  jump ≥ 3 ms at most every 2 s, `AalinkStateProvider.set_tempo`/`force_beat`), one leader (host first, `take`
  message hands over), `phrase_position`. Phase 2 = Qt-free `remote_mix/audio.py`: 5 ms PCM16 packets (48 or 24 kHz,
  port + 1) stamped with the sender's Link beat; `BarAlignedPlayer.read(n, beat)` plays them at beat + one bar
  (cursor resyncs only beyond 8 ms); `program_mix` (constant-power crossfader) → `gui/remote_mix_audio.py`
  `RemoteAudioPanel` (injectable `AudioBackend`, real one QtMultimedia; a 5 ms timer pumps, never an audio callback).
  Phase 3 = Qt-free `remote_mix/controls.py` (`MixerControls`: Learn binds a CC or pitch bend to me / them /
  crossfader, kept in the workspace's `mix-together-controls.json`); `MainWindow._on_live_midi_event` feeds
  `RemoteMixDialog.feed_midi_event` (consumes only bound or learned events).
  Phase 4 = `remote_mix/opus.py` (PyAV libopus, 128 kb/s, 5 ms low-delay frames; `encode_opus` stamps each datagram
  with its packet `pts`, i.e. the encoder's look-ahead, so the grid holds; `audio.SendBuffer` sends whole packets;
  packet format v2 = signed positions). Bundled with `--collect-all av`, checked by `--self-check-opus`.
  Phase 5 = `remote_mix/eq.py` `ChannelStrip` (LR4 isolator 250 Hz / 4 kHz, knob 0..100 flat at 50, RBJ filter
  knob; SciPy `sosfilt` with carried state; bypass when flat) per DJ, knobs learnable (`controls.EQ_TARGETS`).
  Phase 6 = `remote_mix/table.py` `SharedTable`: the mixer's *settings* are shared over the control line
  (`ProbeSession.send` / `.inbox`, message `{"k": "mix"}`), wire names by owner (`host_*` / `guest_*`, crossfader
  0 = host), Lamport stamps (last gesture wins, host wins ties), a snapshot every second; the panel applies remote
  moves without echo and a learned controller picks up softly (`PICKUP_STEPS`). Mix Together is a top-level tab
  after Music (`MainWindow._ensure_remote_mix`, built on first visit; Tools → Mix Together… opens it), laid out
  as a `ResponsiveRow`: connection | `RemoteAudioPanel.table_widget` (vertical strips, the mixer) | sound settings.
  Phase 7 = the régie (control room): `SharedTable.claim_regie` / `regie_is_mine` (a stamped "regie" entry, host by
  default); only the régie writes the program output and records it (`remote_mix/recording.ProgramRecorder`, WAV in
  `Exports/`); `RemoteAudioPanel.makes_the_mix`.
  Phase 8 = listeners: `remote_mix/listen.py` (`ListenerServer` at the régie on port + 2: `listen` hellos, ≤ 16,
  5 s timeout, Opus program mix via `SendBuffer`/`encode_opus`; `ListenerClient` + `StreamPlayer`, 300 ms buffer) →
  `gui/remote_mix_listen.ListenerPanel`, shown by the dialog's **I listen** role instead of the three columns.
  Phase 9 = up to `probe.MAX_DJS` (4) DJs in a star: the host's `ProbeSession(max_peers=3)` admits guests, gives
  DJ ids (host 0) and a roster (`my_id`, `roster`, `peer_ids`), relays "mix" messages and keeps the lead; the
  audio header's source byte says which DJ (`AudioLink(hub=True)` stamps and relays, `PlayerBank` per DJ);
  `SharedTable(me)` names controls by DJ (`dj1_low`, `dj2_xf`, absolute crossfader, per-strip A/Thru/B assign);
  the panel maps slots me/them/x1/x2 onto DJ ids (`set_roster`, `_wire`/`_local`).
  Phase 10 = signals between DJs: Qt-free `remote_mix/signals.py` (`SignalBoard`: `{"k": "sig"}` sent 3 times,
  shown once per sender + serial; `SignalPads`: Note On pads, `mix-together-signals.json`; keys travel, never
  text) → `gui/remote_mix_signals.SignalsPanel` (banner, phrase countdown for `drop`); `SignalToast` = frameless always-on-top tool window shown when the app is not in front; the hub relays "sig" like "mix".
  Phase 11 = shared tracklist: Qt-free `remote_mix/tracklist.py` (`HistoryWatcher` re-reads only the newest
  Serato/Traktor history file when its mtime changes, plays since the session start, via `library.history`, read-only;
  `SharedTracklist` rows `{"k": "trk"}` resent every 5 s) → `gui/remote_mix_tracklist.TracklistPanel` (typed rows,
  copy, save to Exports). Tests pass `history_dirs` so the real `~/Music` is never read.
  Next-step banner (golden rule): Qt-free `remote_mix/next_step.next_step(State)` → step key, number of 4, one action;
  `RemoteMixDialog._show_next_step` / `_do_next_step`.
  Phase 12 = the tracklist for listeners: `ListenerServer.send_message` (JSON on the listening port) of
  `tracklist.for_listeners` rows (+ `who`) every 5 s from `RemoteMixDialog._tracklist_to_listeners`; `ListenerClient.inbox`
  → `ListenerPanel` list.
  Phase 13 = one track per DJ: `recording.StemsRecorder` (a WAV per DJ id, raw = before EQ/fader, padded with silence
  onto the mix timeline), written from `RemoteAudioPanel.pump` when `stems_checkbox` is ticked at record start.
  Shared controller: Qt-free `remote_mix/shared_surface.py` (`SharedSurface`: a Designer surface's layout as zlib parts `{"k": "srf"}`,
  last (version, sender) wins; moves `{"k": "ctl"}` by control index, sent twice, played once; `midi_for` = Note Off on release;
  `SurfaceDesigner.playTogetherRequested` → `MainWindow._on_play_surface_together` → `SharedSurfacePanel.pick`, `designerRequested` back) →
  `gui/remote_mix_surface.SharedSurfacePanel` (the board = `SurfaceCanvas` in play mode, `played` signal; local clicks go to the DJ's own
  software port and the others; the DJ's controller touches go to the others only; echoes from the output port ignored; the hub relays both kinds).
  Remembered choices: Qt-free `remote_mix/settings.py` (`mix-together-settings.json`, plain values) ↔
  `RemoteMixDialog._remembered_widgets` (saved on every change and at start; `settings_path` injectable).
  Phase 14 = talkback: `audio.TALK_FLAG` (0x80) in the source byte, `AudioLink.send_talk` / `talk_sink` (own Opus
  encoder and decoder per flagged source; the hub keeps the flag), Qt-free `remote_mix/talkback.py` (`TalkReceiver`:
  a 60 ms `StreamPlayer` per DJ, who talks; held pad = `pad_event` press/release) → `gui/remote_mix_talk.TalkPanel`
  inside `RemoteAudioPanel` (mic read in `pump`, voices added to the monitor output only).
  Beat without Link: Qt-free `remote_mix/beat_clock.ListeningClock` (tempo/phase heard in the sound sent) or
  `remote_mix/clock_beat.MidiClockBeat` (the DJ software's MIDI Clock, polled every 2 ms, least squares over
  four beats); both give `LinkSnapshot(quantum=1.0)`; `BarAlignedPlayer` keeps only the phase of beat numbers.
  Demo mode (Try alone): Qt-free `remote_mix/demo.py` (`DemoSession` stands for a hosting `ProbeSession` with
  "Demo DJ" as guest, `audio_link` → `DemoAudioLink` echoing your packets/voice as DJ 1, `DemoClock` without Link);
  the sound panel uses `session.audio_link` when present. `RemoteMixDialog.start_demo` / `.demo`.
  Cue / Mute: `RemoteAudioPanel.cue_buttons` (local, pre-fader to `phones_combo` output, else the monitor) and
  `mute_buttons` (shared `dj{n}_mute`, `table.HOST_ONLY`: receive ignores a mute not stamped with the host's rank;
  `_gain(side)` = 0 when muted).
  Console: per-strip `gain` (shared `dj{n}_gain`, `_trim`), `gui/led_meter.LedMeter` meters, `table.GLOBALS` (crossfader,
  master, fx_delay, fx_beats, fx_reverb), Qt-free `remote_mix/fx.py` (`BeatDelay`, Schroeder `Reverb`, chunks ≤ line
  delay) on the régie's mix; MIDI mode = `RemoteAudioPanel.eventFilter` picks a `_sliders` widget to learn.
  `tracklist.search_urls` (Find this track); `recording.FlacRecorder` / `Mp3Recorder` (LAME 320 kb/s, FIFO of 1152-sample frames) / `open_recorder` / `self_check` (FLAC and MP3 via PyAV, run by `--self-check-opus` in the packaged app).
  `RemoteAudioPanel` = `ConsoleMixin` (`gui/remote_mix_console.py`: master, FX, gain, mute, MIDI mode) +
  `SharedMixerMixin` (`gui/remote_mix_shared.py`: shared table, roster, régie, recording) + the sound engine; mixins
  use `QCoreApplication.translate("RemoteAudioPanel", …)` and are listed in `update_translations.sh`.
  Tab layout: `window_size.FoldingColumns` (3 columns, then right folds under left, then stacked).
  Controller on the console: `MixerTrigger.port` (+ `fits`: "" = any port, old files), `controls.BUTTON_TARGETS`
  (`{side}_cue/_mute/_xf`, `fx_beats`) bound by `button_from_event` (Note On), `MixerControls.presses` →
  `RemoteAudioPanel.press`; MIDI mode also picks those buttons; `export_mapping` / `import_mapping`.
  Plan and checklist: `docs/enduser/features/remote-mix.md`.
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
notes, CMD Micro / Studio 4a jogs (the Studio 4a's Traktor export binds one pitch bend per deck as an absolute
FaderOrKnob / Direct control, so probably its pitch fader, not its jog — #442), real LED probing and Pioneer colours, Serato
Play/Cue/Sync tag names (#194), Traktor default settings for more commands (#233), a Traktor import of the `.nml` export,
macOS notarization (Apple Developer account).
