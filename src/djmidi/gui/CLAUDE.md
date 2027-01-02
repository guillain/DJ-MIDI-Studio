# GUI — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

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
  `NavTabs.crumb` = the "you are here" line above the top tabs (`breadcrumb()`: the path titles + the page's tab tooltip; always takes its height, so tabs never jump).
  number of Controller Emulator docks (`Tools → New Controller Emulator…`; only the set of open controllers
  survives a restart).
- Editing goes through `edit_panel.py` + `commands.py` (`QUndoStack`); the Music Library has its own undo stack.
- Selecting anything highlights matching cells in all three `ControllerLayoutView`s (`_update_layout_selection`);
  cross-tab navigation lands on the raw `Control` in By Channel.
- Toggles with real side effects go in Preferences (`PluginPreferences`), not a menu. No View menu: the Live Dashboard and Stage Mode are top-bar buttons (`_live_dashboard_button`, `_stage_mode_button`), the expert view switches sit in Tools. Session-only view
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
  Mirroring: `listen_button` (Mirror my controller: live hits/LEDs/jogs shown, `_follow_real_state` copies the real SHIFT and pad mode) and `act_button` (Act on my controller: `_light_on_controller` lights the feature's LED on the controller's port, `_finish_act` puts it out after `LIGHT_FLASH_MS` then live-sends the press).
- `gui/controller_image_view.py`: the photo viewer with overlay, live flashes and jog notches.

### Live MIDI (`midi_io.py`, `gui/live_monitor.py`, `main_window_parts/live_midi.py`)

- `MidiMonitor.poll()` from a `QTimer` (never rtmidi callbacks: its ports are `midi_io.PolledInput`, rtmidi read with `get_message`, because mido's callback ports deadlocked CoreMIDI when a port opened while another received); `MidiEvent` strings match `model.Control`
  (1-based channel, `"Note On"`/`"Control Change"`, decimal data1). Notes, CC and **pitch bend** are converted:
  `midi_io.PITCH_BEND` events have data1 `"0"` and a 14-bit data2 (0-16383, `PITCH_BEND_CENTRE` 8192); note/CC
  consumers ignore them, the live path returns before the layouts (no selection change), the log, MIDI export,
  Stage Mode and hardware-session captures keep them.
- Live hits light only the controller of the event's port (`catalog.hits_heard_on` / `controllers_on_port`): a port that is no catalog controller (a drum machine on a MIDI interface) lights nothing.
- Live faders/knobs (#442): Qt-free `gui/live_values.value_keys_for_event` (a CC in `continuous_controls.table`, or a
  Pitch Bend in `continuous_controls.pitch_bend_name` — the CMD Studio 4a's pitch faders — scaled to 0-127, "(fine)"
  skipped, deck 3/4 → the deck 1/2 marker) → `set_value` on the layouts and `ControllerEmulatorView.set_value_from_key`,
  before the Pitch Bend early return; the event then goes on as usual.
- `_on_live_midi_event` order: jog ticks (`gui/jog.py`, per-controller tables, early return) → selection, flash,
  held state, knob values → consumers in priority (● Rec, profile check, hardware session capture, remap Learn,
  macro editor Learn, edit-panel Learn, else macro triggers). Output-direction events (`direction == "out"`, from
  the virtual monitor port Serato must be told to send to) drive latched LED state only.
- **MIDI outputs**: open every one with `midi_io.open_output` (`LockedOutput`: open, send and close hold `MIDI_LOCK`; the deck follow sends from its own thread). `tests/test_midi_lock.py` fails on a `mido.open_output` elsewhere.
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
  monotonic `t` (+ `wall_offset`). `djmidi --record-live-set` starts it at launch. Recording opens the virtual monitor too (`output_monitor_provider` ← `record_software_output`). Studio lamps: `gui/on_air.OnAirLamps`
  (menu corner + Stage Mode), polled each second from `MainWindow.on_air_lamps` (live set, ● Rec, Mix Together recording).
  **Machines Power-On…** (Qt-free `power_on.PowerOnSession`, `gui/power_on_dialog.py`): machines switched on one at a time while recording,
  settled after 3 s of silence (15 s while silent: an XDJ-XZ opens its two ports 10 s apart), `machine_ready` notes with counts and SysEx headers (`LiveMonitorView.power_on`).
  **Analyse a set…**: Qt-free `set_analysis` (presses per control, jogs via `gui/jog.py` tables, sequences ≤1.5 s,
  activity per 10 min; reads the standalone `bytes`/`b` formats too; faders/knobs named by Qt-free `continuous_controls.py`: official MIDI lists — XDJ-XZ, DDJ-XP2 and, via `_pioneer`, FLX4/REV1/800/1000/FLX10/REV5 (MSB + "(fine)" LSB, rows whose dec/hex disagree left out) — the DDJ-S1's capture (`data/controllers/ddj_s1.json`), the Mixtrack Pro FX's Mixxx mapping and the CMD LC-1's captured encoders) → `gui/set_analysis_dialog.py`.
  Qt-free `live_dataset.py`: `read_dataset` (machines in the order they appeared from `.events.jsonl` + rows, clock runs with tempo **counted** over the run — a median gap is wrong through a MIDI interface that bursts ticks — `off_tempo` vs the longest clock, ×2/½ allowed), `report` (Markdown, `LiveDataset` context), `create_dataset` (copies into `Datasets/<set>/` with `Sync/`, `analysis.md`, `dataset.json`) → Machines / Clocks tabs and **Save as a dataset** (`LiveMonitorView.save_dataset`); **Analyse this set** after a stop and Power-On's **Analyse the recording** call `LiveMonitorView.analyse_last` (flushes the running recording). Power-On polls new ports every 100 ms (`set_port_check_interval`). macOS: `capture_system_log` (real app only) runs `/usr/bin/log stream` (`system_usb_log.PREDICATE`) in a QProcess into the `.system.log` companion while recording; `system_usb_log.parse` → USB enumerated/destroyed events → `MachineStart.usb_at` (device name = port name or its prefix) and the USB tab.
- **My sets** (Tests → My Sets…, `MainWindow.open_set_catalogue`): Qt-free `set_catalogue` (`scan(Logs, Datasets)` → `SetEntry` from each
  recording's `.manifest.json` only; the DJ's `SetNote` in `Datasets/catalogue.json`; `filtered`, `totals`, `devices_of`) →
  `gui/set_catalogue_dialog.SetCatalogueDialog` (search, tag filter, notes, Analyse → `LiveMonitorView.analyse_set`).
  Qt-free `set_insights` (plays from `.tracks.jsonl`, styles via the taxonomy, `timeline`, `compare`, `track_index`,
  `transitions`, `alerts`, `audio_for`, `report_markdown`; BPM/key/genre from the library index opened read-only,
  `library_facts`) → `gui/set_insights_dialog` (Insights…, `MainWindow.open_set_insights`) and `gui/track_index_dialog`
  (My tracks…, `open_track_index`).
- Deck layers (#550, Qt-free `deck_layers.DeckLayers`): reads each controller's deck-switch message (XDJ-XZ CC 102,
  DDJ-XP2 Note 60, value 127 on the new deck's channel) → the Live Monitor's `decks_label` (where each side is, ⚠ when
  two controllers differ). Sends nothing. `DeckLayers.alert` → `LiveMonitorView.deckAlertChanged` →
  `MainWindow._on_deck_alert`: `StageWindow.set_deck_alert` + a `SignalToast` over every app until they agree.
  A following controller (`set_following`) is never compared; its own switches go to `lights` (the deck Serato's
  native support lights it for) and `lights_elsewhere` warns while they differ from the leader's deck.
- Live Monitor log filters (#447, Qt-free `live_filter.LogFilter`): port / direction / kind / hide jogs, applied
  with `setRowHidden` (the event is stored on each row's first item); display only, nothing else is filtered.
- MIDI Learn (`midi_learn.py`): opens no port, rides the Live Monitor via `_ensure_learn_listening`.
- `midi_latency.py`: round-trip probe (needs something that echoes).
- MIDI Clock without Link: Qt-free `tempo_source.py` (`ListeningSource` over `remote_mix.beat_clock.ListeningClock` + `mark_one`, `TapSource`, `SetTempoSource` (clock master: the BPM typed in `tempo_spin`, phase kept on change, saved as `setTempo`), `AutoSource` = Link if peers, else sound, else taps), each a `LinkStateProvider` driven by `LinkClockFollower` (ticks re-anchored on the source's beat beyond `PHASE_TOLERANCE_BEATS`, recounted on a jump); Clock panel sources + `Sound to listen to` / `Tap` / `This is the 1` (`MidiRoutingView._tempo_source`). Click: Qt-free `click_track.ClickTrack` (click or sync pulse, pulses per beat, accent on the bar, offset, no double click across blocks) rendered into a Qt Multimedia output by `MidiRoutingView._pump_click` (10 ms, 60 ms queued). One Link session for the whole app (`ableton_link.open_app_session`, ref-counted: Clock routes, click, Live Dashboard, Sync Console, Mix Together; `tempo_source.SharedProvider` per route), read with aalink's `quantum` = `BEATS_PER_BAR` (the default 1 put our bar about a beat off Serato's). Sync console: Qt-free `sync_check.py` (`ClockMeter`: tempo, jitter, offset from the reference's tick grid; `beat_offset_ms`; `verdict`) → `gui/sync_console_dialog.py` (Tests → Sync Console, reads every input's clock and a machine's sound, sends nothing; reference = `MidiRoutingView.clock_reference`). Top départ: Qt-free `top_depart.py` (`TopDepart`: learned Note On presses per port; `feed` → learned / start) ← `MidiRoutingView.feed_event` (first in `_on_live_midi_event`'s chain, consumes only a learn) → `top_start` = every route `start_on_next_bar`. Live Dashboard (View, Ctrl+Shift+L): Qt-free `live_overview.py` (`Master`, `RouteLine`, `HeardClock`, `ControllerLine`, `status` worst first) → `gui/live_dashboard.py` (own window or attached as a right panel: `MainWindow.attach_live_dashboard` reparents it into a `DashboardDock`, whose close is deferred through its `closed` signal (closing inside closeEvent crashed the next MainWindow), choice in `live_dashboard/attached`; catch-up buttons are glyphs ◀◀ ◀ ▶ ▶▶ ↻ 1 with tooltips; fed every live event by `_on_live_midi_event`, own `PolledInput`s for heard clocks; `Force this tempo everywhere` (`gui/force_tempo.ForceTempoRow` in the Dashboard and the MIDI Clock panel) = `MidiRoutingView.force_tempo` (set tempo + `AalinkStateProvider.set_tempo`, glided over `tempo_source.RAMP_SECONDS` by `tempo_ramp`: an instant jump made Serato's decks lose their phase; once, last writer wins); every start reads one bar per source for all routes (`MidiRoutingView._common_bars` → `start_on_next_bar(at_beat=)`; publishing Start moves Link's beat a bar between reads), `↻ All back on the 1` = `resync_all`; `clock_while_stopped` (panel box, `clockWhileStopped`, default on) ticks on the source's grid before Start; auto catch-up by ear = Qt-free `live_overview.AutoCatchUp` (Dashboard box, `live_dashboard/auto_catch_up`); catch-up = `LinkClockFollower.nudge` / `nudge_beats` (per-route `beat_offset`, kept by destination port in `midiRouting/clockOffsets`: `MidiRoutingView.clock_offsets` / `_remembered_offset`, given back on restore and to a route made again) / `resync` (Stop, Start on the next 1); `MidiRoutingView.master` / `start_or_stop_clock`; Mix Together's shared controller = `live_overview.VirtualControllerLine` from `SharedSurfacePanel.dashboard_line` via `RemoteMixDialog.virtual_controllers` / `MainWindow._shared_controllers`).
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

### The controller you work on (`gui/current_controller.py`)

`ControllerSelection` (names, plugged, `current`, `changed`, `set_current(by_user)` pins a choice, `refresh` = the plugged one unless the DJ picked) + `ControllerBar` (the "Working on" combo, plugged first marked ●) in the corner of the Controller tabs (`MainWindow._setup_controller_selection`). `_follow_controller` makes the three Mapping layouts, Images, Studio, the Dashboard and the Designer (`SurfaceDesigner.show_controller`: its existing surface, nothing created) show it; the Images and Studio pickers are hidden (`set_picker_visible`) and feed the selection back, so any tool that moves the controller moves the bar. Saved as `ui/current_controller`; refreshed when an input port appears (`watch_plugged_devices`). Simple mode narrows the list to the DJ's own controllers (`_selectable_controllers`).

### My controllers (`controller_hub.py`, `gui/controller_hub_view.py`)

First page of the Controller group. Qt-free `controller_hub.build_cards` (callables for captures, LED data, active scene per controller, `SurfaceInfo` from the Designer's surfaces, Serato mapping files named after it) → `Card`s of `Facet`s (buttons / lights / pads and sounds / sampler when it has a pad grid / DJ software; state ok / todo / optional; one action each). Cards: plugged first, then controllers with anything done, the worked-on one and the ones added with "Add it here". `MainWindow._hub_cards` feeds it, `_on_hub_action` selects the controller (`by_user`) and reuses `_on_startup_action` for check / lights / scene / sounds (mapping opens By Controller). One scene for the app: the Studio's own scene picker is hidden and `_refresh_sync_scene_combo` points it at the active scene (the top bar's).
- Clean test mode (Qt-free `automations.automations`, `PAUSABLE`): `MainWindow.current_automations` / `set_automations_paused` (session only) gate `_play_triggered_macros`, `_poll_plugged_controllers`, `light_sound_pads`, `_play_pad_sounds`; the Test Center's *Clean test* box and the `test_mode` on-air lamp.

**The app's own port to the DJ software** (#802): `midi_io.SOFTWARE_PORT` ("DJMidiStudio Monitor", the same name as the monitor's virtual input, so the DJ software shows one device) is a virtual output made once (`open_software_port`) and kept; `open_output(SOFTWARE_PORT)` returns it shared (close is a no-op), `list_output_ports` lists it first and `list_input_ports` hides it once made. It echoes nothing, unlike an IAC bus (Serato's lights came back as presses, 2026-12-27): Serato MIDI Learn defaults to it (a send there counts as heard), the startup check offers **Move them to the app's port** for macros on an IAC bus. Windows: no virtual ports, the IAC/loopMIDI choice stays.

**Controller twin** (#802, Studio phase 0): Qt-free `controller_twin.Twins` = one `ControllerTwin` per port (controls by `ControlKey(kind, channel, number)`: pressed, value, light + `light_by` app/software; `shift`, `decks` per side from `deck_layers.SWITCH_MESSAGES`, a switch isn't a press; names from `set_analysis.control_name`). `MainWindow.twins` is fed by `_on_live_midi_event` (hardware, DJ software) and `midi_io.watch_sent` (what the app sends, `feed_bytes`, thread-safe). `controller_twin.replay(read_recording(path), until=t)` = the state at any time of a recorded set. The Studio reads it (#805): `AtelierView.follow_twin(twin, others)` after each live event = photo's SHIFT layer (`PhotoPicker.follow_shift`), a **● Live** line (decks per side, ⚠ another controller on another deck that side); **Full screen** (`set_full_screen`, the Designer's `FullScreenBoard`) moves the photo + Live line alone on screen.
- Compact tool windows (maintainer, 2026-12-31: they needed a big screen): `gui/compact.py` (`button_flow` = buttons at
  their own width wrapping instead of one full-width row each, `compact_box`, `fit_list_to_rows`). Live Monitor:
  controls | log in a vertical `QSplitter` (`fit_controls_height` at first show), help button on the status line, the
  empty log's Start hidden while monitoring runs. Use the same helpers for the other tool docks.

### Live tools as machines (`gui/machine.py`)

A **look** (`machine.LOOKS`: `MACHINES` default, `CLASSIC`; `PluginPreferences.live_look`, Preferences → Look → Live tools, `machine.set_look` from `MainWindow`) = colour tokens per theme over `theme.colors()` (`look_colours`); custom looks (the DJ's own, virtual controller skins) are meant to be one more entry. Widgets restyle on `machine.signals.lookChanged` and `themeChanged` through a child `_Follower` (never a bare lambda: deleted widgets). `MachineFrame(title, classic="section"|"group"|"plain")` (faceplate, screws, engraved name + power LED `set_power`, content in `.body`; classic = the old action-section title or a titled frame); `LcdScreen` (`add_line` / `adopt` an existing label, `bare` = invisible in classic, fonts given back), `Led`, `LcdBar`, `hardware_key` (rubber keys in machines, the usual pill in classic), `machine_only` (hidden in classic), `classic_only` (hidden on a faceplate), `dress(frame)` (a faceplate painted behind a frame built elsewhere: Mix Together's strips and master). The theme's global `QWidget { background }` paints containers: the faceplate makes its plain containers see-through on show (their own rule: a renamed widget keeps its old style). Used by the Designer's Sampler / Loop what plays (`sampler_machine`, `loop_machine`, screens updated by `_show_sampler_screen` / `_show_loop_screen`) and the Live Dashboard (`master_machine` + beat LEDs, every box a `MachineFrame`), the Metronome (`transport_machine`, `screen_rate`, `tick_led`), Stage Mode (`set_machine` / `midi_machine`, screens adopted after the window's stylesheet: `LcdScreen.adopt` writes the size into the label's own stylesheet) Mix Together's console (`dress`), the MIDI Clock panel (`MidiRoutingView.clock_machine`, machines look only: `show_clock_screen` on a 100 ms timer when seen) the Live Monitor (`monitor_machine`, `_show_on_screen` per shown event; its Start keeps the accent colour) and MIDI Routing (`patchbay_machine`: `gui/patchbay.Patchbay` draws a cable per route between source and destination jacks, `cableClicked` selects the route's row, `_show_patchbay` after the table and on routing start/stop). **Components** (`machine.COMPONENTS` = `LIVE_COMPONENTS` + `PAGE_COMPONENTS` (every NavTabs page), + `EMULATOR + <controller>`): each shown as hardware on its own (`as_hardware`, defaults `HARDWARE_BY_DEFAULT` = the live tools; `PluginPreferences.hardware_views`, Preferences → Look **Live tools as hardware** / **Pages as hardware** (grid of tick boxes), `componentPicked` → `MainWindow._on_component_picked`); a whole component = a `MachineFrame(component=…)` inside its view (`machine.enclose`: Live Dashboard `dashboard_machine`, `routing_machine`, `clock_machine`, `monitor_machine`, `metronome_machine`, `emulator_machine`, Studio / Designer pages via `NavTabs.add_page(component=)`); everything inside asks `plated_at(widget)` (nearest component), `_Follower` re-asks on ParentChange / Show; `panel_stylesheet` = the parts on a plate (a view with its own stylesheet appends it, as MIDI Routing). A right-click on any `MachineFrame` = `look_menu` (every look, My looks…; `pick_look` → `signals.lookPicked` → `MainWindow._on_look_picked` saves it). **My looks** (Preferences → My looks…, `gui/look_editor.LookEditor`): Qt-free `looks.py` (`CustomLook` = six colours, `tokens` derives the rest, one `djmidi-look/1` JSON per look in the workspace's `Looks/`, `STARTS` with plain colour names; `export` / `import_file` = a file handed to another DJ, in the editor), registered by `machine.set_custom_looks` / `load_custom_looks` (id `custom:<file>`, same colours in both themes; a look in use that is gone → Machines). **Library** (Qt-free `looks.LIBRARY`: ready-made looks inspired by DJ gear finishes, plain names, never a maker's; ids `library:<slug>`, `Look.library`, registered at import, kept by `set_custom_looks`; `grouped_looks` / `fill_look_combo` = built-in | library | the DJ's own with a line between, the look menu's **Library** submenu, the editor's Start from; **Propose for the library…** = Qt-free `looks.library_issue_url` (pre-filled issue, label `look`, opened by `LookEditor.propose_look`, nothing sent by the app); `look_editor.LookGallery` = the pictures, `picked(look id)`, from the Designer's **Library…** (`open_skin_library` → `use_skin`) and Preferences (`open_look_library`)). **Skins**: `Surface.skin` (a look id, "" = usual board) → `SurfaceCanvas.palette_colours` = `machine.skin_palette` (faceplate per matrix tinted by its colour, keys; `USUAL_BOARD` = the old colours), `boardColourChanged` paints the scroll area around it (Designer, Mix Together), the Designer's **Look** combo (`skin_combo`, `_show_skins`; the word the DJ sees is always "look", never "skin"). Mix Together: `SharedSurface.share(surface, look)` puts the sharer's own look in the layout (`"look"`); the others draw it as a guest look (`machine.guest_look`, id `shared:<colours>`, never listed as theirs) and get **Keep the look …** (`SharedSurfacePanel.keep_look` → `machine.keep_look`).
