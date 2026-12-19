# Atelier — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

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
(`Panel.x/y` in board units = 8 px, `panel_width/height`, `GAP_UNITS`; old files' `at` in half cells ×5; `Surface.snap` = magnet, `make_room` pushes covered matrices down; `History` = undo/redo snapshots, reset by `SurfaceDesigner._open`, Ctrl+Z taken via ShortcutOverride so the Edit menu keeps the mapping's; `Panel.colour` background; files without `panels` read as one grid) holding `SurfaceControl`s: kind (incl. jog, crossfader, strip), panel, cell, span `width`×`height` (`SPANS`), next free Note/CC, a `Function(tag, slot)` per "layer/deck", a colour (+ `light`, the LED value of a named colour), `conflicts`, `status`; saved as
`Controllers/<slug>.surface.json`, a profile sidecar) → `gui/surface_designer.py` (palette drag, `SurfaceCanvas` drop/move/
select, settings panel, autosave; `SurfaceCanvas.zoom` scales the painting and `board()` maps points back,
full screen moves the zoom bar and the board's scroll area into `_FullScreenBoard`, listening). Functions = `function_names.FUNCTION_NAMES` only.
`SurfaceDesigner.feed_event` (live chain, before macros, only while on screen): Learn, select the control touched,
or `Surface.add_touched` (Add each control I touch); `listen` = `_ensure_learn_listening`.
**Lights everywhere**: `gui/pad_light.PadLighter` (MainWindow's `pad_lighter`, wired as `light_pad` on the Studio and the Designer):
a colour picked sends the feature's recorded LED Note On to the controller's own port (real app only) and `show_light` to every
emulator of that model (`EmulatorLayoutView.set_light_colour`, over painted colours). The Designer finds the feature through
`Surface.controller` (catalog surfaces, live sets via `controller_for_port`, or the port of the first Learn); named colours from
the LED data show as chips (`gui/colour_names`), else the app swatches light `on_value`; never a guessed value.

**Pad sounds**: `SurfaceControl.sound` (`sampler.PadSound`: file, mode once/loop/hold, volume; pads and buttons only, kept in the `.surface.json` and by copies). A file dropped on a pad (`SurfaceCanvas.drop_sound`, on a free cell it makes a pad) or chosen in the settings (Sound / Plays / Volume). Playing: Qt-free `sampler.py` (`Sampler` voices, 5 ms fades, decode with PyAV to 48 kHz stereo, cache) + `pad_sounds.PadSoundMap` (message → sounds, a catalog surface only answers on its controller's port) → `gui/sampler_output.SamplerOutput` (device opened on the first press, closed after 3 s idle; `MainWindow.sampler_output`, device = `PluginPreferences.sampler_output`, Preferences → Pad sounds) fed by `LiveMidiMixin._play_pad_sounds` (input events only, never consumed; map re-read on `SurfaceDesigner.surfaceChanged`). **Lights**: `PadSoundMap.lights()` (Qt-free: a catalog surface's sound pads that have recorded LED data, value = the colour picked in the Designer, else `led.on_value`; hand-drawn surfaces and pads without LED data are never lit) → `LiveMidiMixin.light_sound_pads(controllers)` through `PadLighter` (real pads and emulators): at launch after the startup Sync, 400 ms after a Designer edit (a removed sound puts its pad out), and when the controller is plugged in (`_pad_light_tracker`; the plug-in poll also runs for that when auto-sync on plug-in is off). **Offer**: `startup_check.check_startup(without_software=…, has_pads, has_sounds)` adds a `sounds:<controller>` item (action `SOUNDS`, only in the real app, when no DJ program runs and no pad of that controller has a sound) → `SurfaceDesigner.open_for_controller` (its surface, else one from the catalog) + the Designer tab. No LED change while a sound plays yet; latency unmeasured on hardware. **Knobs**: `SurfaceControl.sound_knob` (`surface.SoundKnob(job=VOLUME|FILTER, pad="" = every sound)`, knobs and faders sending CC only, `turns_sounds`; Designer **Turns** / **Of**, a renamed pad renames the knob's target) → `PadSoundMap.knobs` (`KnobEntry.scope` = prefix of the voice keys) → `Sampler.set_level` / `set_filter` (`knob_level`, `knob_filter`: 64 = off; volumes multiply, the most precise filter wins; 2nd-order Butterworth via scipy `sosfilt` per voice, level glided over a block).

**Templates**: Qt-free `atelier/surface_templates.py` (`MATRICES` filled matrices, `SURFACES` whole layouts, real tags only, next free
messages) → New surface menu / Add a matrix menu (+ Custom size…). Reuse: `Surface.duplicate_panel(id, deck_shift)` (new messages, functions
moved decks on), `duplicate_control`, `remove_panel(with_controls=True)`, `surface.delete`; This surface menu.
**From the catalog**: Qt-free `atelier/surface_from_catalog.surface_from_controller` (a catalog controller's controls with their exact messages, a matrix per section and deck, rows and columns of the real unit from its photo positions (`positions` = `surface_designer.photo_box`, `real_cells`; else pads in `pad_columns`), plain layer / first bank / decks 1-2, the SHIFT button kept, plus `extra_controls`: jogs from `gui.jog.jog_turn_messages` and faders/knobs from `continuous_controls.table`; controls without a photo place in a row under the matrix — `surface_designer._TEMPLATE_PLACES` (another marker's name) and `_SHARED_PLACES` (another control's place, side kept: jog touch, SHIFT-layer modes, selector positions); no function) → New surface → A controller of the catalog.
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
