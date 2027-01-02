# ToDo

This file is the project roadmap and delivery record. It distinguishes
implemented features from work that still requires development or validation.

Status rules:

- A phase is `COMPLETE` only when every item in that phase is complete.
- Hardware-dependent validation remains open until it has been verified on the
  target operating system, software, controller, and MIDI ports.
- Completed work is retained under **Delivered** as a historical record.
- **Open backlog** contains only unchecked work. The next phases are left
  intentionally undefined until they are agreed together.

## Table of Contents

- [Current roadmap status](#current-roadmap-status)
  - [Phase 0 — baseline plugin architecture](#phase-0--baseline-plugin-architecture)
  - [Phase 1 — plugin contracts and declarative profiles](#phase-1--plugin-contracts-and-declarative-profiles)
  - [MIDI Foundation — normalized MIDI 1.0 API](#midi-foundation--normalized-midi-10-api)
  - [Phase 2 — assisted integration detection](#phase-2--assisted-integration-detection)
  - [Phase 3 — multi-device MIDI engine](#phase-3--multi-device-midi-engine)
  - [Phase 4 — safe software/controller operations](#phase-4--safe-softwarecontroller-operations)
- [Delivered](#delivered)
  - [Recent evolution chapters](#recent-evolution-chapters)
  - [Core mapping workflow](#core-mapping-workflow)
  - [Mapping views and navigation](#mapping-views-and-navigation)
  - [Controller catalogs](#controller-catalogs)
  - [MIDI tools and live workflows](#midi-tools-and-live-workflows)
  - [Testing, documentation, and delivery](#testing-documentation-and-delivery)
  - [Phase 3 hardware validation](#phase-3-hardware-validation)
- [Open backlog](#open-backlog)
  - [Candidate DJ software integrations](#candidate-dj-software-integrations)
  - [Candidate controller catalogues](#candidate-controller-catalogues)
  - [Future MIDI API extensions](#future-midi-api-extensions)
  - [DJ layout visual fidelity](#dj-layout-visual-fidelity)
  - [MIDI controller emulation](#midi-controller-emulation)
  - [External tester feedback (2026-08)](#external-tester-feedback-2026-08)
  - [One-click controller "Sync" / initialization](#one-click-controller-sync--initialization)
  - [Next phases to define](#next-phases-to-define)

## Current roadmap status

The implementation roadmap is complete through Phase 4, and Phase 3's
hardware validation is now also complete (2026-09-04) — see [Recent evolution
chapters](#recent-evolution-chapters) for the full story. In short: the direct
`Ableton Link (DJ MIDI Studio)` → CoreMIDI follower path is verified on real
hardware (Serato, XDJ-XZ, DDJ-XP2, MIDIface 4x4, Ableton Live 12 as the Link
Start Stop Sync peer). The root cause of the initial failures was a real bug,
not a hardware limitation: `AalinkStateProvider` enabled plain Link but never
opted the app's own session into Start Stop Sync, so no peer's Start/Stop —
Serato's or Live's — could ever reach the follower regardless of what that
peer did. Fixed by enabling `start_stop_sync_enabled` on the app's session.
Along the way, Serato's own Ableton Link integration was independently
confirmed (via a raw `aalink` protocol probe) to publish tempo only, never
transport, and to expose no Clock/MIDI-output configuration of its own — so
Serato alone can never drive this path; some other genuinely Start-Stop-Sync-
capable Link peer (Ableton Live here) is required.

The current release is `v0.50.167` on `main`; each change since `v0.46.0` is
one milestone tag (`v0.4x.N-<slug>`) recorded in [Recent evolution
chapters](#recent-evolution-chapters). Those chapters are software-validated;
anything that still needs real hardware, a real DJ-software export or a
third-party document stays unchecked under [Open backlog](#open-backlog). What
is left there, and the order to finish it in, is in [Next phases to
define](#next-phases-to-define).

### Phase 0 — baseline plugin architecture — COMPLETE

- [x] Controller and DJ software registries discover built-in modules and Python entry points.
- [x] Controller and software lists are consumed dynamically by the current GUI.
- [x] Serato and Traktor are exposed as software plugins.

### Phase 1 — plugin contracts and declarative profiles — COMPLETE

- [x] Define and validate a versioned JSON plugin manifest for controllers and DJ software.
- [x] Add plugin capabilities and permissions to the manifest.
- [x] Support controller profiles from JSON first; defer YAML until a concrete need exists.
- [x] Define schema validation, duplicate-ID handling, and useful diagnostics.
- [x] Add plugin enable/disable state and preferences.
- [x] Add profile fixtures and contract tests that require no MIDI hardware.
- [x] Add plugin lifecycle operations: discover, validate manifest, register, enable/disable, reload, and report compatibility errors.

### MIDI Foundation — normalized MIDI 1.0 API — COMPLETE

- [x] Define normalized port identity/state and raw MIDI message types aligned with Web MIDI concepts.
- [x] Expose available mido ports through the normalized port API while keeping native MIDI 1.0 transport.
- [x] Preserve raw bytes, timestamps, port identity, realtime messages, and SysEx in the normalized message contract.
- [x] Add deterministic hardware-free tests for ports, messages, SysEx, and plugin detection adapters.

### Phase 2 — assisted integration detection — COMPLETE

- [x] Detect mapping software from file signature and extension, with a reason and confirmation when ambiguous.
- [x] Detect controllers from MIDI port names and return ranked plugin candidates.
- [x] Show confidence and detection reason before enabling an integration.
- [x] Keep explicit user selection as the fallback for unknown or ambiguous hardware/software.
- [x] Add MIDI Identity Reply/SysEx parsing, identity metadata hooks, and capability scoring where hardware permits it.

### Phase 3 — multi-device MIDI engine — COMPLETE

Implemented contract, runtime, test, and documentation work:

- [x] Adopt the W3C Web MIDI API as the conceptual compatibility model without adding a browser runtime dependency.
- [x] Keep the native implementation on MIDI 1.0 byte messages through `mido`/`rtmidi`.
- [x] Define the normalized MIDI message/port API, including realtime messages, timestamps, and SysEx.
- [x] Specify MIDI 2.0/UMP as a future adapter instead of mixing it into the MIDI 1.0 router.
- [x] Add a one-way MIDI router with port/channel/message filters and loop prevention.
- [x] Add monitoring/status for routes, dropped messages, latency, and errors.
- [x] Add MIDI Clock mirroring with Start/Stop/Continue handling, 24 PPQN forwarding, source selection, and jitter safeguards.
- [x] Document Serato, Traktor, and Rekordbox clock-specific behavior before cross-software synchronization.
- [x] Add virtual-port integration tests and deterministic fake-clock tests.
- [x] Reject empty, duplicated, self-referential, and feedback-loop Clock configurations.
- [x] Reset Clock jitter measurement at Start/Continue/Stop boundaries.
- [x] Add live Clock states for configured, waiting, inactive, and actively receiving sources.
- [x] Distinguish unopened sources, open sources without ticks, and transport-only input in diagnostics.
- [x] Separate MIDI input and output selectors so an input cannot be configured as a Clock destination.
- [x] Add the direct Ableton Link follower that emits Start/Continue/Stop and 24 PPQN MIDI Clock without changing Link tempo.
- [x] Add deterministic Link scheduler tests and a clear missing-optional-binding diagnostic.
- [x] Make `aalink` a default dependency so Link support is installed reproducibly with the standard environment.
- [x] Bridge the asyncio-based `aalink` runtime to the Qt routing poller and report Link follower activity correctly.
- [x] Package the `aalink` binding as a default dependency in local, CI, release, and PyInstaller builds so Ableton Link is available in native artifacts.
- [x] Move MIDI Clock configuration and diagnostics into an independent closable/floating dock while retaining the shared routing safety session.
- [x] Enable Start Stop Sync opt-in (`start_stop_sync_enabled`) on the app's own Link session, without which no peer's real Start/Stop can ever reach the follower.
- [x] Add a Serato Clock → Link transport bridge that republishes an external Clock producer's real Start/Continue/Stop onto the app's Link session.
- [x] Diagnose each configured Clock route (a plain Clock mirror and a Link follower) independently in the Clock status banner, so one never hides an unrelated problem with the other.

### Phase 4 — safe software/controller operations — COMPLETE

- [x] Add read-only software status and configuration capability declarations.
- [x] Add configuration updates only through backup, preview/diff, validation, and rollback.
- [x] Add the hardware-free safe-update engine with backup, preview/diff, validation, atomic apply, and rollback primitives.
- [x] Route GUI Save and Save As through validation, backup, and atomic safe-update writes.
- [x] Add preferences for enabled plugins, detection policy, routing policy, and trust decisions.
- [x] Support unknown devices and unsupported mapping formats through a generic MIDI profile.
- [x] Document plugin installation, updates, compatibility, trust, and troubleshooting.
- [x] Add rotating execution logs with configurable levels and CLI path override.

## Delivered

### Recent evolution chapters

- [x] **Pad grid sampler** (2026-12-31) — asked: "chenillard + pad grid + samples = sampler", use a pad grid
  (the CMD LC-1's) as a sample matrix and play it like a sampler. A Designer matrix ticked *Play it as a sampler*:
  lanes × steps (steps along the longer side: the LC-1's 4 × 8 = 4 sounds, 8 steps), a lane's sound = its first
  pad's sample, a pad press switches its step (heard once while stopped, saved, undoable), a light runs along in
  time (MIDI Clock master, else its own tempo) and the real pads show steps and light (only changed LEDs, one port
  held open). Start/stop from a controller button. **Waiting on hardware**: try it on the CMD LC-1 (lights, timing
  by ear); a lookahead for the output's ~30 ms queue if steps sound late against the DJ software.
  **Live loops** (● Rec, asked the same night): one sample per row, added while it plays: each hit sounds at once
  and goes on the nearest step, any pad of a row plays that row, each pass adds (the sampler loops); a hit just
  before its step isn't played twice.
  **Live tools as machines** (2027-01-02, « l'affichage des outils du live doit correspondre à des machines … proposer différents modes d'affichage … plus tard des customs, notamment pour les contrôleurs virtuels »): Machines / Classic look (Preferences); Sampler, looper, Live Dashboard done (#874); Metronome transport, Stage Mode set + live MIDI screens, Mix Together strips and master (`machine.dress`) done. My looks (Qt-free `looks.py`, `gui/look_editor.py`, `Looks/` folder) and the Designer's Skin (`Surface.skin`, `machine.skin_palette`) done. A shared controller carries its sharer's own look (`shared_surface` `"look"`, `machine.guest_look` id `shared:…`, **Keep the look …** = `machine.keep_look`). MIDI Clock panel (`clock_machine`, `show_clock_screen` every 100 ms when seen) and Live Monitor (`monitor_machine`, `_show_on_screen`) got machine screens (machines look only). Looks export/import as files (`looks.export` / `import_file`, My looks). MIDI Routing patchbay (`gui/patchbay.Patchbay`, `MidiRoutingView.patchbay_machine`): every live tool now has its machine. Each component shown as hardware on its own (Live Dashboard, Monitor, Routing, Clock, Metronome, Studio, Designer, each emulator by controller): whole window on its faceplate, Preferences **As hardware** + right-click **Show … as hardware**. Right-click on a machine = the looks (`machine.look_menu`, `lookPicked` saved by MainWindow). Sampler **Song** (`StepGrid.song` / `song_on`, one pass per pattern, `StepPlayer.link`) and **Swing of a sound** (`StepGrid.lane_swing`, `step_sampler.lane_swing`: its steps reached on their own time). Library of looks inspired by DJ gear finishes (`looks.LIBRARY`, plain names) with its gallery (`LookGallery`), every page as hardware (`PAGE_COMPONENTS`, on the metal), **Propose for the library…** (pre-filled issue), one look everywhere (**Also dress my drawn controllers**), #882-#884. Preferences reorganised (#885: **Look** tab, tick boxes on a grid, window sized to its tabs, no scroll bar but Expert's table). End-to-end pass (2027-01-02): one word, **Look**, everywhere (the Designer's Skin list renamed), a feature page `looks.md` in the three tables, **?** in Preferences and the library. Series closed; doc screenshots retaken after it.
  **Roll** (2027-01-02, « enchaîne sur la suite du sampleur »): hold Roll (or Roll with) = ½, 1 or 2 beats of steps repeat from the one playing, let go = back where the time is.
  **Mute a sound** (2027-01-02, « enchaîne sur la suite du sampleur »): a chip per sound mutes it live (steps kept, faded/dashed, dark on the pads); Mute sounds with = a button matrix, Nth button ↔ Nth sound, lit while it plays.
  **Accents** (2027-01-01, « go, fini tout tout seul »): Accent down = a press accents its step, the other steps at 70 % once a pattern has one; per pattern. **Patterns** (2027-01-01, « enchaîne sur la suite du sampleur »): four step patterns per sampler, an empty one starts as a copy; switched from the next pass while playing; a controller button goes to the next pattern with steps. **Sampler lights** (2027-01-01, « les lumières du sampleur sur le LC-1 »): steps and running light in colours of the recorded chart, the whole grid at once; a new sampler = green steps, red light on the LC-1. **Sampler button** (2027-01-01, « il est où le sampleur ? »): a Sampler line on each My controllers card (Simple mode too) opens the Designer on the pad grid set as a sampler; Sampler section titled, its next step under Play; Sampler settings… from a pad. **Echo throw** (2027-01-01, « un bouton pour lancer l'écho d'un coup »): a button held = all into the echo; **Cut the dry sound** (« couper le son sec »): held, only the echo is heard; **Cut the lows** (« couper les basses d'un coup »): a held kill; **Cut the mids** and **Cut the highs** the same for the other bands; **Switch the filter off** (« couper le filtre d'un coup »): held, the Filter knob is bypassed; **Mute** (« couper le volume d'un coup »): sounds and echo silent while held. **Live echo** (2027-01-01, asked "bouton d'écho en live"): an Echo knob job, ¾ beat at the app's tempo. **EQ knobs** (same night): Lows/Mids/Highs (EQ) as knob jobs. **Swing** (same night): 55-75 % on every second step. **Steps on the beat** (same night): step sounds leave 30 ms ahead (the output's queue), lights stay on the beat.
  **Audio looper** (2027-01-01, « enchaîne sur le looper audio »): Loop what plays under a sampler's settings
  records the pads' and samplers' sound for N bars (from the next bar when something keeps time), loops it, layers
  takes on top (undo per layer), one controller button cycles record → layer → end → play. **Save as a sample** (same day, « enchaîne sur la
  sauvegarde d'une boucle en sample »): WAV in `Sounds/Loops`, in Music › Samples at once. **Looper button lit** (same day): state
  in the button's own colours, blinking. **Loop in time with the clock** (same
  night): drift measured each 125 ms, put right where the loop comes round, snapped when far off. **Follows the tempo**
  (2027-01-01): like a record (varispeed, ½×-2×, pitch moves), layers land in loop time. **Keeps its pitch**
  (2027-01-02, « le time-stretch qui garde la hauteur »): WSOLA stretch by default, "like a record" as the other choice.
  **Shape the sound** (2027-01-01, « modifier le sample : égaliseur, effet, filtre »): per pad EQ, filter, pitch,
  reverse, echo, reverb, worked once on the decoded file (never written). **Echo in beats** (same night): follows the app's
  tempo. **A shape in the sample
  library** (same night); EQ and echo knobs: see the pad grid sampler above.
- [x] **Electribes in sync** (2026-12-28, v0.50.180-185, #823-#825) — live: after *start on the next bar* none of
  the four Electribes (MIDI4x4) was in sync, then the ER-1 played a beat late. The log showed each Clock route
  reading Link's beat on its own while Start was published in between (Link's count moved a bar): the routes
  aimed at bars 4 beats apart. Now one bar is read per source for every route (start, Top départ, resync);
  the Live Dashboard has ◀ Beat / Beat ▶ (24 ticks, kept) and ↻ All back on the 1 (#823); the clock ticks
  while stopped, so a machine knows the tempo before the Start (#824, ticked by default); the machine listened
  to with 🎧 can be put back on the beat by itself (#825, `AutoCatchUp`). **Waiting on hardware**: does the
  ER-1 still start a beat late with the clock while stopped? Song Position Pointer only with the Electribes'
  official MIDI charts.
- [x] **Studio epic #807, phases 0-3** (2026-12-27/28, v0.50.156-167) — asked after a live where Serato's MIDI went
  wrong: the Studio should support every light, every function and render live both ways.
  - Phase 0 (#802): ports plugged after launch seen (`watch_port_changes` on the GUI thread, #798); the startup check
    flags Serato's virtual MIDI loop on an IAC bus (#799) and blocks while **Enable Output Lighting** is ticked (#809:
    with it on nothing works, every test/learn done with it must be redone); a noisy input is marked as an instrument
    (#800); the app's own port to the DJ software instead of an IAC bus (#808); the controller twin (#810).
  - Set analysis crossed with Serato's own audio recording (#801, `set_audio.py`).
  - Phase 1 (#803): lights still to try per controller, **Try the lights left** (#811, `light_atlas`).
  - Phase 2 (#804): the Feature card says what a control does on the controller, in the Serato mapping and in the app,
    or Free (#812); never Free on a controller Serato drives natively (#814).
  - Phase 3 (#805): the Studio follows SHIFT and decks live, warns of a deck mismatch (#813), Full screen on stage (#815).
  - Not done: mirroring Serato's lights (macOS can't read another app's output and Output Lighting stays off), a
    latency figure (no arrival time), phase 4 (#806: set replay, tablet, habit suggestions — maintainer's choices),
    the XZ (26) / XP2 (8) lights and Pioneer colours (hardware session).

- [x] **Set insights, My tracks** (`feat/set-insights`) — the rest of the dataset ideas (2026-12-23). Qt-free `set_insights.py`
  reads each set's `.tracks.jsonl` / `.events.jsonl` (tried loads under 30 s dropped) and the library index read-only
  (`library_facts`: BPM, key, genre): `style_of` (taxonomy category on an exact/alias match, never fuzzy; else the genre
  tag, else the folder), `suggested_tags` (≥15 % of the playing time), `timeline` (lane per deck, gaps ≥30 s), `compare`,
  `track_index` / `transitions` / `followed_by` (the base of next-track recommendations), `alerts` (output not recorded,
  no tracks, only IAC buses, device missing since the previous set, port lost, gaps ≥2 min), `audio_for` (Serato
  `Recording/*.wav` overlapping the set, from the file mtime minus the WAV length), `report_markdown`.
  `gui/set_insights_dialog.py` (Overview / Timeline / Tracks / Compare, Export the report) and `gui/track_index_dialog.py`,
  opened from My Sets. Compare controls used: `feat/compare-controls` (`set_insights.compare_controls`, both recordings
  analysed in full on a `BackgroundReads` thread, known controllers only, ~18 s for two 400 MB sets). Since `feat/also-fits`,
  My tracks also recommends from BPM/key: `set_insights.also_fits` (the other tracks of the sets within 6 %, same /
  double / half time, no key clash, unknown keys last; through `style_blend.link`), tab **Would also fit after it**;
  checked on the maintainer's 41 sets (413 tracks, 278 with a BPM in the library).
- [x] **My sets, the catalogue of recorded sets** (`feat/set-catalogue`) — first step of the dataset management the
  maintainer asked for (record, catalogue, analyse, recommend; 2026-12-22). Qt-free `set_catalogue.py` lists the
  `Logs/live-*.jsonl` recordings from their small manifests only (date from the name, length, tracks, events, gear
  without the IAC buses, scene, whether Serato's output was recorded), keeps the DJ's title / tags / note / "this is a
  set" in `Datasets/catalogue.json` (recordings never touched; under 10 min = a test, hidden by default), searches
  accent-insensitively. `gui/set_catalogue_dialog.py` (Tests → My Sets…) opens the analysis through
  `LiveMonitorView.analyse_set`. Next: analyse across sets, then recommendations.
- [x] **Output monitor with the recording** (`feat/record-software-output`) — the 2026-12-20 live recorded no outgoing
  message (`software_output_monitor: false`: the virtual port was a manual Live Monitor checkbox). Recording now opens it
  (`PluginPreferences.record_software_output`, default on; a failure never blocks the recording). Serato still needs the
  port added once as an extra MIDI output.
- [x] **Lights not found vs no light** (`feat/lights-unfound`) — on the XDJ-XZ light check (2026-12-21) buttons that
  do have a light but did not answer any tried value were saved with the same "No light at all" as buttons without
  one, and 24 asked controls had no record at all. `LedRecord.unfound` (button **It has a light, not found**) keeps
  them apart (not dark, not verified, asked again, left out of the light show) and **Only the lights without an
  answer** asks just what has no record or is `unfound`. The 4 `librosa` analysis tests still segfault in numba 0.67
  on the maintainer's Mac (Python 3.14.7), not in CI: an environment problem, not fixed here.

- [x] **Check a Controller turns encoders** (`feat/check-encoders`) — after the 2026-12-20 live (LC-1 almost silent) the
  maintainer's unit was listened to read-only: all 8 encoders send CC 16-23 on channel 8, 63 per step left and 65 per
  step right (only encoders 1 and 4 had been seen in logs before). The check now asks them in an `ENCODER` category,
  turned instead of pressed (`CheckItem.turn`), for controllers in `profile_check.CHECKED_CONTINUOUS` (LC-1 only: the
  XDJ-XZ faders send an MSB and an LSB and need their own judging). No photo frame yet for encoders.

- [x] **Live Monitor log filters** (`v0.48.209-live-monitor-filters`, #447) — a **Show** row filters the log
  by port (ports seen so far), direction, kind (notes / CC / pitch bend) and **Hide jog wheels**, with a hidden
  count. Display only (`setRowHidden`): drawings, captures, macros and Save log… keep every message. The row
  lives in the top scroll area, so the dock still never extends past the window edge.
- [x] **rekordbox XML import** (`v0.48.208-rekordbox-xml-import`, #446) — `Import Rekordbox export…` now also
  takes a rekordbox XML file and the new `Compare with rekordbox…` takes either form. `rekordbox_xml.read_playlists`
  streams the COLLECTION (`iterparse`, cleared as it goes), resolves `KeyType` 0 (TrackID) and 1 (Location),
  names playlists inside folders `Folder / Playlist`, skips entries that resolve to nothing; what #441 writes
  reads back unchanged. The Traktor compare handler became a shared `_compare_with_file`.
- [x] **CMD Studio 4a pitch bend: evidence, not a jog** (#442, no release) — building pitch-bend jogs started by
  reading the maintainer's own `data/traktor/cmd-studio-4a.tsi.zip`: device `3- CMD Studio 4a`
  (`S4A_MAPPING`) binds `Ch01..Ch04.PitchBend` to command 4162 on decks A-D as **FaderOrKnob / Direct**
  (absolute), whereas Traktor maps jogs as Encoder / Relative. So the pitch bend is most likely each deck's
  pitch fader, and the earlier "pitch-bend jog" note was a guess. No jog was built on it; the Hardware
  Session check now asks to move the jog and the pitch fader and say which sends it.
- [x] **rekordbox XML export** (`v0.48.206-rekordbox-xml`, #441) — `Export as rekordbox XML…` in the Music
  Library's Playlists and Set panels writes a new file in Pioneer's published "XML file format for playlists
  sharing" (`DJ_PLAYLISTS` 1.0.0, a `COLLECTION` of the playlist's tracks with `file://localhost/` locations
  and the cached tags, a `ROOT` folder holding one `KeyType="0"` playlist), read from the PDF linked by
  rekordbox.com's developer page. rekordbox's library is never written; not yet imported in a real rekordbox.
- [x] **Layer edits on every copy** (`v0.48.205-layer-copies`, #440) — Serato's identical trigger copies
  (10 per trigger in the maintainer's file) must stay identical, but #434's layer edits touched only the
  selected copy. Every layer edit (conditions, remove layer, move into a layer) now runs on all controls with
  the same trigger and the same exported XML, as one undo step; the panel says how many copies it reaches,
  and a copy that already differs is left alone.
- [x] **Atelier macros: toggles and waits** (`v0.48.204-atelier-toggle-macros`, #435) — the Atelier's Macros tab
  gains a **Steps** choice (main steps / second steps of a toggle) and a **wait for a press** click: a wait step
  on that control's input address (value 0, like the macro editor's wait rows), its delay field relabelled
  **Wait at most** (the timeout). Waits are worded by control name ("Wait for BEAT SYNC (deck 1) (at most
  2000 ms)"), and a CC control without LED can still be waited for. Phase 10 complete.
- [x] **Editable Serato modifier / SHIFT layers** (`v0.48.203-editable-layers`, #434) — selecting a `Case`
  row edits its conditions (modifier, operator, value; add / remove; Apply), **Remove layer** turns its
  bindings back into ordinary ones, and an ordinary binding gets **Move into a modifier layer**. Each is one
  undo step that swaps the control's bindings and cases (`case_edit.py`, `SetControlLayersCommand`); edited
  conditions keep their other attributes and order, an unedited file still round-trips byte for byte. The
  modifiers / operators offered come from the loaded file ("equal" only is known from real files), values
  stay free text: no Serato vocabulary invented.
- [x] **Live pitch bend** (`v0.48.202-live-pitch-bend`, #436) — the Live Monitor reads pitch bend
  (`Pitch Bend`, data1 0, 14-bit value 0-16383, 8192 centre), as the mapping parsers already named it: logged,
  exported in the MIDI log, shown in Stage Mode and captured by the Hardware Session (the CMD Studio 4a jog
  check now shows it). Every note/CC consumer (Learn, macro triggers and steps, sync recording, profile
  check, catalog lookup) ignores it, and the live path returns before the layouts so a bend never clears the
  selection. Checked end to end on the IAC bus.
- [x] **Quality pass** (`v0.48.201-quality-pass`, #429) — `gui/main_window.py` 4,181 → 2,200 lines: dock
  windows, mapping views, live MIDI, files, macros and tools became mixins in `gui/main_window_parts/` (moved
  strings keep the `MainWindow` translation context; the FR/DE catalogues came out identical; methods using
  names the tests patch on `main_window` stayed). The test suite runs in parallel (`pytest -n auto`,
  pytest-xdist): ~125 s → ~21 s, the pre-commit smoke set 47 s → 8 s, coverage unchanged at 93 %. Going
  parallel exposed tests sharing one preferences file (one test only passed because an earlier one had
  written it): every test now gets its own. The theme stylesheet is no longer re-applied when unchanged (it
  re-polished every live widget, ~0.7 s per new MainWindow). CLAUDE.md went from 240 KB of history to a
  22 KB contributor map; the history stays here and in git.
- [x] **Atelier macros on the photo** (`v0.48.200-atelier-macros`, #428) — a **Macros** tab in the Atelier: pick a
  macro (the photo follows the controller it is about), choose what a click adds (LED on / off / value, or a
  tap / press / release / value it imitates, per `macro_target`), click controls; steps can be given a delay,
  reordered and removed, then saved like Manage Macros. Only a macro's main steps; plain-MIDI macros need a
  controller output or *simulates* first.
- [x] **Atelier scenes across several controllers** (`v0.48.199-atelier-multi-scenes`, #427) — switching the
  Atelier's controller or scene keeps unsaved edits per (controller, scene); a line under the lists names the
  controllers the scene covers (saved, or *(unsaved)*), bold in the controller list; **Save all** saves every
  edited controller, **Send all** sends the scene to all of them in one Sync. Also fixed: saving no longer
  risks reviving the just-saved draft when the scene list reloads.
- [x] **Guided hardware session** (`v0.48.198-hardware-session`, #426) — **Help → Hardware Session…** lists every
  check still waiting for real controllers or DJ software (DDJ-XP2 1/2X / 2X notes, CMD Micro / Studio 4a jogs, the
  Atelier's LED probe and Pioneer colours, the freeze fix, Serato MIDI-learn, Traktor import and Controller Manager
  exports), each with its steps and issue. A check can capture what the controller sends (for the DDJ-XP2 it says
  whether the notes agree with the official PDF or rekordbox), and is marked pass / fail / skip with a note; the
  session is saved in `Exports/hardware-session.json` and copied or saved as a Markdown report. Found while
  building it: the Live Monitor drops pitch bend, so the CMD Studio 4a jog check can only confirm it sends nothing
  the app reads yet.
- [x] **Atelier step 6: remap by clicking** (`v0.48.197-atelier-remap`, epic #413) — in the Atelier, pick a MIDI
  Routing route, select a control, click **Remap from this control** then the control it should act as (or **Block
  this control**): the rule lands in that route's transform, listed in words ("BEAT SYNC (deck 1) → QUANTIZE
  (deck 1)") with **Remove remap**. Editing a route's transform no longer moves the route to the end of the table
  (`MidiRouter.replace_route`). Also fixed: the Atelier's "(deck N)" and remap wording were never extracted for
  translation (their modules were missing from the translation sources).
- [x] **Atelier step 5: the LED probe** (`v0.48.196-atelier-led-probe`, epic #413) — **Probe this LED…** in the
  Atelier sends LED values to the plugged-in controller on the address being checked and records what was seen (the
  note that lights, on / off values, named colours) as verified LED data per controller; the feature model, the
  Atelier, macros and the feature card ("verified (LED probe <date>)") then use it instead of the "same note as the
  button" assumption. Built without the hardware (tested with fake senders); the actual probing waits for a session
  with the controllers.
- [x] **Atelier step 4: the scene designer** (`v0.48.195-atelier-scene-designer`, epic #413) — a new **Atelier** tab:
  pick a controller and a sync scene, click its controls on the photo (pad modes and SHIFT as in the emulator) and set
  each LED off / on / to a value; **Save to sync set** stores the scene as that controller's sync set for that scene,
  **Send to controller** tries it unsaved. Messages it doesn't recognise are kept in place. The photo clicks are now
  one shared helper (`gui/photo_picker.py`) with the macro step dialog; readable feature names now carry the deck
  ("BEAT SYNC (deck 1)") so two decks' controls never read the same; a deck-1 LED no longer lights the right-hand
  control on the photo.
- [x] **Atelier step 3 completed: photo picking and simulation macros** (`v0.48.194-atelier-step3`, epic #413) —
  **Add from controller…** opens on the controller's clickable photo (pad-mode buttons pick the bank, SHIFT latches,
  the right grid is deck 2, the clicked control stays lit) beside the filtered list. A macro whose output port is not
  a controller can now **simulate** one (`MidiMacro.simulates`, editor row "Simulates"): its steps read and are built
  as that controller's presses, releases and values towards the DJ software through a virtual port (a tap adds two
  steps), and are stored with their feature like LED steps. Built by two parallel agents, integrated and translated
  FR/DE here.
- [x] **Atelier step 3, second slice: macro steps from features** (`v0.48.193-atelier-macro-features`, epic #413) —
  **Add from controller…** in the macro editor picks one of the output controller's controls and an LED action
  (on / off / value) instead of typing numbers; and every step that drives a control now records it in the macro
  file beside the MIDI message (decision 3 of #413), so a later catalog correction of that control's note reaches
  saved macros. Old files load unchanged; a control that disappears falls back to the stored message.
- [x] **Atelier step 3, first slice: macro steps read as features** (`v0.48.192-atelier-macro-steps`, epic #413) —
  the macro editor's new **Feature** column names each step sent to a known controller by its own control
  ("BEAT SYNC: LED on", "Deck 1 Pad 1 (PAD MODE 1): LED value 42"), live as steps or the port change. Read-only: macro
  files are unchanged. Building macros *from* features (pick a control, choose an action) is the next slice.
- [x] **Atelier step 2: the feature inspector** (`v0.48.191-atelier-inspector`, epic #413) — clicking a control in
  the Controller Emulator now also shows it as a feature: its stable id, kind and deck, SHIFT layer and pad mode, the
  MIDI it sends and the LED message (flagged *assumed, not verified* when no document gives it), and the actions a
  macro or scene could apply. It follows the emulator's side, latched pad mode and SHIFT. FR/DE translated.
- [x] **Atelier step 1: the feature model** (`v0.48.190-atelier-feature-model`, epic #413) — Qt-free `djmidi.atelier`:
  one `Feature` per control, channel and layer of a controller (stable readable id, kind, deck, SHIFT, pad bank, input
  message, assumed-and-marked LED), and feature actions (tap / press / release / value, LED on / off / value) compiled
  to the MIDI messages macros and sync sets already use, and read back from them. Checked on the maintainer's six
  controllers (XDJ-XZ 701 features, DDJ-XP2 1,173, CMD LC-1 / Micro / Studio 4a, nanoPAD2).
- [x] **Native crash traces** (`v0.48.189-crash-log`) — the maintainer's app crashed (a Qt segfault on a list click,
  `v0.48.186`) leaving nothing in the log or the console. `faulthandler` now writes every thread's Python stack to
  `djmidi-crash.log` beside the log, copied into the main log at the next start; and at DEBUG every click on a
  list/tree/table is logged with its widget and item, since a crash inside Qt's click handling shows only the event
  loop in the Python stack. The crash itself wasn't reproduced (automated clicks on every list, offscreen and on the
  real macOS platform, with copies of the maintainer's settings): the next one will name its widget.
- [x] **Serato `<case>` blocks kept on save** (`v0.48.188-serato-case-blocks`) — reading DJ TechTools' Serato
  MIDI-hacking article (shared by the maintainer) showed hand-edited mappings put modifier / SHIFT layers in
  `<case><condition>` blocks, and the parser kept only a `<control>`'s direct `<userio>` children: opening such a
  mapping and saving it erased every conditional binding. Now modelled (`Case`, `Condition`), round-tripped byte
  for byte in their original order, and respected everywhere a binding is read (`model.iter_bindings`): By
  Channel shows `Case` rows, By Deck / function search / cheat sheet / mapping diff carry the condition, conflicts
  are only reported within one condition, deck copy keeps it, and a `<modifier_N>` definition no longer raises a
  false "missing deck_id or slot_id" error. Editing the conditions themselves is left for later. The article's
  tag names (`play`, `cue_point`, `cue_point_delete`, `reverse`, modifiers…) are recorded in
  `software/traktor/README.md` for #194.
- [x] **Night batch checked in the running app** (`v0.48.187-night-batch-fixes`) — every feature of
  `v0.48.179`–`v0.48.186` (#403–#410) screenshotted in the real `MainWindow` on a synthetic library. Three fixes:
  `Build a set from the library…` returned a one-track set whenever the slowest track had no compatible neighbour
  (it now also tries the best-connected openers, ~0.3 s worst case at 85k tracks); `Organize into folders…` showed
  two columns of identical, truncated absolute paths (now Status / File / Current folder / New folder, elided on
  the left, moves first); the BPM x Key heatmap cut its rotated BPM labels and its legend said "darker" where more
  tracks draw a *stronger* colour. Also published the missing `v0.48.186` release: the night batch's 8 tags were
  pushed together, and GitHub starts no workflow for a push of more than 3 tags.
- [x] **BPM x key compatibility heatmap** (`v0.48.186-bpm-key-heatmap`, issue #410) — a new `BPM x Key` tab in
  Library Statistics: a dense grid (BPM bins x the 24 Camelot codes), each cell shaded by how many tracks fall in
  it, to spot which parts of the collection are easiest to chain mixes within. `stats.compute_bpm_key_heatmap`
  (Qt-free, same binning/`missing`-counting discipline as the existing BPM/key charts) and
  `gui/library_stats_dialog.HeatmapWidget` (`BarChart`'s sibling for a 2D grid, no charting dependency). Eighth and
  last of the overnight brainstorm batch (issues #403–#410).
- [x] **"What's new" release notes dialog** (`v0.48.185-whats-new`, issue #409) — the silent background update
  check now shows a `WhatsNewDialog` (GitHub's own release notes, rendered as Markdown) the first time a given
  version is detected, instead of only the status-bar link; a manual `Help → Check for Updates…` keeps its
  existing dialog unchanged. `ReleaseInfo` gained a `body` field; `QSettings` `updates/last_announced_version`
  keeps it to once per version. Seventh of the overnight brainstorm batch (issues #403–#410).
- [x] **Export/import MIDI macros** (`v0.48.184-macro-sharing`, issue #408) — `Export…`/`Import…` in Manage Macros
  share the whole macro list as one versioned bundle file (`MACRO_BUNDLE_SCHEMA` = `djmidi-macros/1`). A name
  collision on import asks once whether to replace or keep both (the imported one renamed `"(2)"`, `"(3)"`...) —
  `merge_imported_macros`, Qt-free. Sixth of the overnight brainstorm batch (issues #403–#410).
- [x] **Mini-waveform in the audio preview bar** (`v0.48.183-waveform`, issue #407) — a precomputed amplitude
  envelope above the preview bar's transport controls, click/drag to seek. Only appears with the optional
  `analysis` extra (librosa) installed, like BPM/key estimation; computed off the main thread
  (`gui/waveform_loader.WaveformLoader`, mirroring the update checker's `QThreadPool` pattern) and cached by the
  file's mtime in a new `waveform_cache` table. Fifth of the overnight brainstorm batch (issues #403–#410).
- [x] **Auto-organize library files into category folders** (`v0.48.182-organize-into-folders`, issue #406) — a
  sibling to the template-based renamer (#260): `Organize into folders…` moves each selected track into
  `<its own library root>/Family/Name`, following its confirmed category (never a fuzzy one), filename unchanged.
  Reuses the renamer's guardrails (`in_protected_folder`, `is_within_roots`) and its `rename_track_paths` DB update
  directly; `gui.commands.RenameFilesCommand` was generalized (an optional `summary` override) rather than
  duplicated into a second command class. Fourth of the overnight brainstorm batch (issues #403–#410).
- [x] **Gig journal** (`v0.48.181-gig-journal`, issue #405) — a free-text note per gig, not tied to any track,
  below the Music Library History panel's play history: `library/gig_journal.py` (a plain `gig_journal` table in
  `LibraryDB`, newest-first, blank notes refused) and a list + text box + `Add journal entry`/`Delete entry` in the
  panel, double-click to edit. Kept only in this app's own index. Third of the overnight brainstorm batch (issues
  #403–#410).
- [x] **Generate a set from the library** (`v0.48.180-generate-set`, issue #404) — `Build a set from the library…`
  in the Set panel builds a set from scratch out of the whole indexed collection rather than reordering the
  hand-picked draft: pick a target duration (or no limit) and a direction, preview the chain and its running time
  (`set_prep.generate_set_from_library`, the same mix-path engine `Propose an order…` already used), then replace
  the draft with it on accept. Second of the overnight brainstorm batch (issues #403–#410).
- [x] **Time remaining on stage** (`v0.48.179-stage-time-remaining`, issue #403) — the Music Library Set panel and
  Stage Mode's set view have a running clock now: each file's own audio stream length (not a tag) joins the
  existing per-file metadata cache, and `set_prep.total_duration`/`format_duration` sum it from wherever you are in
  the set to the end, shown as `"Set 3/12 · 34:12 left"` on stage and as the set's total in the Music Library
  summary line. A `+` means at least one later track's duration isn't known yet (a lower bound, not the exact
  total) rather than silently under-reporting. Resolves the "no durations in the tag cache" limitation the Stage
  Mode docs used to call out explicitly. First of an 8-item brainstorm batch picked by the maintainer overnight
  (issues #403–#410) — see the entries below for the rest.
- [x] **Mixxx export checked against Mixxx's loader; help-label check fixed and extended to German**
  (`v0.48.178-checks`) — a test ports Mixxx 2.5's MIDI mapping loader (which silently turns an unparsable number
  into 0x00) and loads a generated mapping for every controller through it. The translated help-label check had
  been a no-op (a placeholder-only translation became a catch-all pattern); fixed, given a negative control and run
  for German too, it found four wrong German labels, a French one left in English (Exit) and an English help that
  quoted a non-existent "Replace" button (now the real checkbox label, in all three languages).
- [x] **Fix: freezes under live MIDI bursts** (`v0.48.177-live-midi-freeze`) — RCA: every live MIDI event redrew every
  controller drawing (hidden tabs too), ~12 ms each; a jog tick cost 248 ms, so the 614–9,378-event bursts in the log
  froze the window for minutes. Redraws are now coalesced to one per MIDI read and skipped on hidden tabs (jog
  0.07 ms/event). Logging added: slow/large MIDI reads with what flooded them, and a watchdog that logs the GUI
  thread's stack after 5 s without a response.
- [x] **German interface** (`v0.48.176-german`, phase 6 item 8) — the whole interface in German (Preferences →
  Language → Deutsch, or System on a German Mac): 1,976 messages, every placeholder and tag checked against the
  English, every audited window and main-window tab checked for squeezed or clipped text in German. Native review
  invited from the docs.
- [x] **Software plugin kit** (`v0.48.175-plugin-kit`, phase 6 item 7) — a guide
  (`docs/developer/design/software-plugins.md`), a contract check any plugin runs on its own sample files
  (`check_software_plugin`, `scripts/check_software_plugin.py`; Serato and Traktor pass it), and a complete example
  plugin in `examples/software-plugin`. The route for VirtualDJ or Engine DJ support from people who have the files.
- [x] **Cheat sheet as a web page** (`v0.48.174-cheat-sheet-web`, phase 6 item 6) — `File → Export → Cheat Sheet (Web
  Page)...` writes one offline `.html` (photos embedded) to open on a phone or tablet: tap a control to read what the
  mapping does there. Checking it in a browser showed the DDJ-XP2 pad markers were off; all 32 re-measured from pixel
  runs of the lit pads and checked in the running app (fixes the PDF and Controller Images too).
- [x] **Export every smart playlist at once** (`v0.48.173-export-smart-playlists`, phase 6 item 5) — one button
  re-evaluates the smart playlists and writes each as a Serato crate and/or Traktor playlist into a remembered folder;
  only those files are replaced.
- [x] **Music Library performance budget** (`v0.48.172-perf-budget`, phase 6 item 4) — tests that count the operations
  behind the old slowness (data() round trips, category resolutions, pathlib work, no-op re-filters) on 20,000 tracks,
  so a regression fails CI without flaky timings. It found one more round trip: filtering at 85k is now ~2x faster.
- [x] **Stage notes** (`v0.48.171-stage-notes`, phase 6 item 3) — a free note per track (Music Library Track panel),
  shown large in Stage Mode under the current track and with the next one. Kept in the library index, follows a
  relinked file, never written into the audio file.
- [x] **Propose an order for a set** (`v0.48.170-set-order`, phase 6 item 2) — the Set panel's `Propose an order…`
  shows the mix-path engine's order beside yours, with the clash count of each and an honest verdict; it is applied
  only on `Use this order`, and `Back to my order` restores yours. On an 80-track random set: 69 → 9 clashing mixes.
- [x] **BPM/key analysis in the background** (`v0.48.169-background-analysis`, phase 6 item 1) — each track's audio is
  decoded and analysed on a worker thread; the GUI only polls and stores the result, so the Music Library stays
  responsive during a long analysis. Also fixed: the progress bar started at the previous job's value.
- [x] **Mixxx mapping from a profile** (`v0.48.168-mixxx-export`, phase 5 item 8) — `File → Export → Mixxx Mapping from
  Profile…` lists a profile's buttons and pads, suggests a Mixxx function from each name (reviewed by the user), and
  writes a `.midi.xml` Mixxx loads. Only the ~40 deck functions Mixxx's own mappings bind to a button are offered;
  knobs/faders/jogs stay out (not in profiles). Not yet loaded in a running Mixxx.
- [x] **Music Library faster on a large collection** (`v0.48.167-library-speed`, phase 5 item 7) — measured on a
  synthetic 85,000-track index (`scripts/benchmark_library.py`): opening the tab 5.8 s → 1.2 s, a text filter
  1.9 s → 0.4 s, clearing it 3.5 s → 0.17 s. The table model sorts itself, the text filter reads cached row text,
  no-op filter changes are skipped, folder hints avoid pathlib, and categories are cached per top-two folders.
- [x] **Accessibility audit** (`v0.48.166-accessibility`, phase 5 item 6) — icon-only buttons (Controller Setup's
  toolbar, ⚙, ☰, ⟳, dock Close) now carry their tooltip as accessible name, kept in step when it changes; a test
  checks every button of the main window and of every audited dialog has a name, every control takes Tab focus, and
  every theme text colour reaches WCAG AA contrast in both themes (it already did).
- [x] **Mapping snapshots** (`v0.48.165-mapping-snapshots`, phase 5 item 5) — `File → Save Snapshot…` keeps the mapping
  as it is in the app under a name; `File → Snapshots…` compares one with the mapping diff, restores it (one undo step,
  Serato) or deletes it. Kept per mapping in the workspace's new `Snapshots` folder, covered by the workspace backup.
- [x] **Live Monitor log as a MIDI file** (`v0.48.164-monitor-midi-export`, phase 5 item 4) — `Save log…` can write a
  Standard MIDI File besides CSV: real timing, one track per port and direction, opens in any DAW or MIDI tool.
- [x] **Next-track suggestions in Stage Mode** (`v0.48.163-stage-suggestions`, phase 5 item 3) — under the set panel,
  up to five library tracks that would also mix after the current one (BPM within the set's tolerance, compatible
  Camelot key, closest BPM first; set tracks, missing files and untagged tracks left out), for when the night leaves
  the plan. Display only.
- [x] **Copy deck mappings** (`v0.48.162-deck-copy`, phase 5 item 2) — `Edit → Copy Deck Mappings…` copies every
  mapping of one deck onto another, each source channel to a chosen target channel (default: the target deck's own),
  with a preview; controls the target deck already uses are skipped or, on request, replaced. Each repeated
  `<control>` is copied, so the 10x repetition stays intact; one undo step. Serato mappings only.
- [x] **Community submissions become PRs** (`v0.48.161-community-submission-pr`, phase 5 item 1) — labelling a
  *Submit to community catalog…* issue `controller-submission` runs a workflow that validates its JSON (types,
  ranges, sizes, built-in names, conflicting triggers) and opens a PR adding the profile to
  `controllers/library/community/`; a bad submission gets the reason as an issue comment. In the library a community
  profile hides a rekordbox- or Mixxx-built one of the same name. The route for #11/#12 without owning the devices.
- [x] **Profile library: 115 other-brand profiles from Mixxx's mappings** (`v0.48.160-mixxx-library`, #12) — the
  controllers Mixxx maps (Hercules, Numark, Reloop, Denon, Allen & Heath, Akai, Behringer, Vestax, Stanton…), minus
  built-ins and rekordbox-library devices, as installable profiles: their buttons named after the Mixxx function they
  drive, grouped by Mixxx group; Source column in the library window. Coarser than the rekordbox ones (function names,
  not control names) and never checked on a unit. Fixed on the way: a name with runs of punctuation made an invalid
  plugin id (also for Controller Setup installs).
- [x] **Mixxx mappings: byte-safe trigger re-assignment** (`v0.48.159-mixxx-write`, #365 follow-up) — saving an edited
  Mixxx mapping rewrites only the `<status>` / `<midino>` text of the bindings that moved, in place, in the file's own
  hex style; comments and layout untouched. Checked on Mixxx 2.5's 142 real mappings: unedited exports byte-identical,
  one moved binding per file round-trips. Structural edits, key/deck edits and entity-spelled values are refused.
- [x] **DDJ-1000 pad markers re-measured** (`v0.48.158-ddj1000-pads`, #379 follow-up) — the one leftover of the overlay
  audit: both pad grids' markers were a few pixels off (the right grid narrower than its pads); re-measured and checked
  on the overlay.
- [x] **Layout markers re-measured on DDJ-REV1, DDJ-FLX10 and DDJ-1000** (`v0.48.157-geometry-remeasure`, #379) — an
  audit of every controller's Controller Images overlay in the running app found these three drifted since the
  `v0.48.46` image normalization (REV1's pad grids ran together, most FLX10 markers were off, DDJ-1000's top row,
  BEAT SYNC/KEY buttons and jogs). Every marker of the three was re-measured on zoomed, finely gridded crops of the
  current images and checked on the overlay; the other eleven controllers were already aligned.
- [x] **Numark Mixtrack Pro FX: markers for the new controls, existing ones re-measured** (`v0.48.156-numark-geometry`,
  #372 follow-up) — SHIFT, SCRATCH, PITCH BEND ±, the four pad-mode buttons, LOOP HALF/DOUBLE (each side) and LOAD 1/2
  placed on the reference diagram from zoomed, finely gridded crops; checking them in the running app showed the
  v0.47.89 pad and LOOP markers had drifted, so those were re-measured too. CUE/PFL stays unmarked (covered by the
  diagram's numbered badge).
- [x] **Numark Mixtrack Pro FX profile re-derived from Mixxx** (`v0.48.155-numark-from-mixxx`, #372) — the old
  "conservative community values" (pads on notes 36-43 of the deck channels, a LOOP button on note 3) contradicted
  the mapping Mixxx maintains for this device; the profile now follows it: deck buttons with their SHIFT notes, loop
  and pad-mode buttons, LOAD, and 8 pads (+SHIFT) on channels 5/6. Still not vendor documentation, and not checked
  on a unit — the guided profile check (#364) is how an owner can confirm it. New controls have no geometry marker yet.
- [x] **Per-control MIDI remapper** (`v0.48.154-midi-remapper`, #368, phase 4 item 6) — a route's transform gains
  remap rows (one note/CC in → another note/CC out, or blocked; value kept, Learn for the source), and a virtual
  output, *DJ MIDI Studio Remap*, to pick in the DJ software instead of the controller (macOS/Linux; Windows needs a
  loopMIDI port). Software-verified with fake ports; not tried with a DJ program reading the virtual port.
- [x] **MIDI macros step 2** (`v0.48.153-macros-step2`, #367, phase 4 item 5) — toggles (a B step list played every
  other time), scene conditions (a controller trigger fires the macro only in chosen sync scenes; one button can run a
  different macro per scene), and wait steps (pause until a given controller press, with a timeout). Old macro files
  load unchanged.
- [x] **Live set mode** (`v0.48.152-stage-set`, #366, phase 4 item 4) — Stage Mode shows the set prepared in Music
  Library → Set: position, current and next track (BPM / Camelot / energy), the transition into the next one (OK with
  its BPM change, or what clashes), moved by ◀ / ▶ or PageUp / PageDown (presenter remote); position kept for the
  session. No time left: durations aren't in the tag cache.
- [x] **Mixxx mapping plugin, read-only** (`v0.48.151-mixxx-plugin`, #365, phase 4 item 3) — `.midi.xml` mappings open
  in every view (both root shapes, detected by content), checked on the 142 real mappings Mixxx 2.5 ships (17,095
  controls, none rejected). Comparing the built-in profiles with Mixxx's mappings for the same devices confirmed the
  hardware-captured CMD profiles (96-100 %) and found the Numark Mixtrack Pro FX profile wrong (#372). Seeding library
  profiles from Mixxx (#12) is left: its descriptions aren't consistent control names.
- [x] **Guided profile verification** (`v0.48.150-profile-check`, #364, phase 4 item 2) — `File → Controller Profile →
  Verify Profile with the Controller…` asks for each physical control (and its SHIFT layer), judges the press against
  the profile (ok / mismatch naming what came and who the profile gives it to / skipped) and builds a report that
  opens as a pre-filled `profile-check` issue — the route for owners to verify the `Not yet` profiles (#11).
- [x] **Place a profile's controls on a picture** (`v0.48.149-profile-geometry-editor`, #363, phase 4 item 1) — an
  installed profile (library or Controller Setup) gets a picture and marker boxes, drawn by the user in a placement
  editor (drag a box, or click; auto-advance through the layout's controls) and stored in the profile JSON; they feed
  `CONTROL_GEOMETRY`, so Controller Images, the real-position views, the emulator, live highlights and the cheat sheet
  all show it like a built-in. Checked end to end in the real window with a synthetic picture.
- [x] **Profile library: uninstall, and an offer for plugged-in controllers** (`v0.48.148-profile-library-suggest`) —
  follow-up to `v0.48.147`: the library window uninstalls a profile, and at launch a connected controller whose
  profile is in the library but not installed (matched by its port name, as a whole word) gets one question
  offering to install it; "No" is remembered per device.
- [x] **Controller profile library from rekordbox's mappings** (`v0.48.147-rekordbox-profile-library`) — agreed with
  the maintainer: 46 more Pioneer DJ / AlphaTheta devices (DDJ-400/FLX6/REV7/SX…, DJM-S7/S11…, XDJ-RX3, OPUS-QUAD…)
  as JSON profiles built from rekordbox 7's bundled mappings (buttons and pads, rekordbox's names in catalog
  convention), installed on demand from `File → Controller Profile → Install from Library…` rather than registered
  at startup. Found on the way: a profile registered mid-session stayed hidden by the startup enabled-controller
  filter (Controller Setup's Install too), and the plain card grid keyed static pads differently from live hits;
  both fixed. Source is rekordbox's default mapping, not vendor documentation, and nothing was checked on a unit.
- [x] **MIDI macros: trigger sequences and step Learn** (`v0.48.146-macro-trigger-sequences`) — requested by the
  maintainer: a macro's controller trigger can be a series of presses (each within a configurable *Max gap*, 1 s by
  default) instead of one, and both the trigger and the steps are filled by Learn — every captured press is added
  to the trigger, every captured Note On/Off/CC becomes a step with the delay actually waited. Old macro files load
  unchanged (a one-press trigger keeps its JSON shape). A sequence that is part of another macro's is refused, since
  it would fire in the middle of it. Software-verified (fake events with timestamps); not tried on a controller.
- [x] **Controller Setup imports rekordbox mappings with names** (`v0.48.145-controller-setup-rekordbox-import`) —
  hardware-free follow-up to the rekordbox plugin. Serato/Traktor imports only seed raw triggers, but a rekordbox
  `.midi.csv` names every control and groups it under `# Title` rows, so `rekordbox.profile_rows` turns it into
  named, sectioned profile rows (buttons and pads only), with ` [command]` / ` (Deck N)` / ` #N` suffixes where
  rekordbox reuses a control name for several notes. Checked on all 67 files rekordbox 7 ships: every
  `(section, name)` is unique after `merge_by_channel`, no trigger conflict (DDJ-XP2: 1,261 rows → 324 entries in
  3 sections). Gives a named starting profile for any of those devices without a PDF.
- [x] **rekordbox MIDI mapping plugin, read-only** (`v0.48.144-rekordbox-mapping-plugin`) — phase 2 of the
  backlog plan. `software/rekordbox.py` reads rekordbox's `.midi.csv` mappings as decoded in phase 1
  (`software/rekordbox/README.md`): one `Control` per decoded address and deck (`click` input, `output` LED),
  command = `MappingElement.tag`, deck 1-4 = `deck_id`, control name / type / option / comment in `extra_attrs`;
  disabled rows and `Fx` internal parameters skipped. Detected by its `@file,` first line through a new optional
  `SoftwareDefinition.signature` sniffer (`software.signature_matches`; detection scores any signature match
  100, an extension-only guess 70). Saving raises a readable error — writing waits on a user-customized export.
  Two fixes found on the real files: `validator`'s "missing deck_id or slot_id" error is now Serato-only (it also
  flagged every Traktor `.tsi` binding: 380 false errors on the CMD Studio 4a export), and `live_ready.tag_words`
  splits camelCase so `PlayPause` counts as Play. All 67 bundled rekordbox 7 files parse (37,880 controls) with
  no validation issue; Ready for live only warns where a device really has no Play/Cue (DDJ-XP2). Tests use a
  synthetic CSV; File → Open / Compare filters list `*.csv`.
- [x] **Issue #19 re-audit on macOS, Music Library side panel** (`v0.48.143-library-side-panel-width`, issue #19) —
  every main tab (and the four tool docks) checked on the real `cocoa` platform at the default (1280x820) and
  smallest default (1100x720) size, in English and French, with a throwaway script (scratch `DJMIDI_*` paths, no
  QSettings, MIDI ports patched out). Two real defects, both in the Music Library side panel: its pages were plain
  `QScrollArea`s that ask for almost no width, so in French the Track panel was 21 px short and its `?` sat half
  under the scroll bar; and the Playlists panel's three-column button grid (~610 px EN / ~710 px FR) was wider than
  the side panel in every language, its third column off the right edge. Fixed with `_SidePanelScroll` (vertical
  scrolling only, minimum width = panel + scroll bar) and a two-column grid. Trade-off: in French below ~1160 px
  wide the whole tab now scrolls sideways (~60 px at 1100) instead of hiding buttons. Remaining audit hits are
  cosmetic (menu-bar corner and dock title-bar buttons are 28 px tall against a 32 px hint, text whole) or Qt's own
  tab scroll arrows. Issue #19 (closed 2026-10-06) is ticked in External tester feedback.
- [x] **Emulator pad-mode banks for DDJ-FLX4/DDJ-800/DDJ-REV5, DDJ-REV5 catalog gaps**
  (`v0.48.142-pad-modes-rev5-gaps`, issue #350) — `gui/pad_mode.py` maps each of their mode buttons to the bank
  token their pad names carry (DDJ-800: page 1); with SHIFT latched, FLX4/REV5 mode buttons pick the SHIFT-layer
  mode (`_SHIFT_PAD_MODE_TOKENS`; DDJ-800's PDF doesn't name its SHIFT modes, so none). DDJ-REV5 gained D24 HOT CUE
  (note 38), D25 SCRATCH BANK (39) and B3 LOAD DECK 1–4 (ch 7, 70–73 — one plain press per target deck, so the
  old "multi-message" docstring reason was wrong), read from a 300 DPI render, with markers on both decks
  (`LOAD DECK 1/3` / `LOAD DECK 2/4`), crop-checked and screenshotted on cocoa. Controller profiles table: REV5 and
  Inpulse 500 now ✅.
- [x] **Inpulse 500 live jogs** (`v0.48.141-inpulse-500-jogs`, issue #347) — the MIDI COMMANDS sheet's
  D1-16/D2-16 rows (300 DPI render) give the jog turn as CC 0x09/0x0A on B1/B4 (deck 1, +Shift) and B2/B5
  (deck 2) in two's complement (01..3F clockwise, 7F..40 counter-clockwise), unlike the 0x40-centred Pioneer
  jogs: `gui/jog.py` gains `decode_twos_complement_delta`, an Inpulse channel table (2/5 left, 3/6 right) and
  `decode_jog_delta_for_key`, which `MainWindow` now applies per jog key. SHIFT + Autoloop / Browse pushes
  (`"(+SHIFT press)"`) now flash their `"(press)"` marker. Not verified on hardware.
- [x] **DDJ-FLX4 and DDJ-800 real layout** (`v0.48.140-geometry-flx4-ddj800`, issue #338) — the last two
  registered controllers without geometry: every catalog control has a `CONTROL_GEOMETRY` marker on its flat
  `reference.png`, both decks (`" (R)"`) and both pad grids, located as saturated / near-black connected
  components and crop-checked, identity from each MIDI Message List's callouts (300 DPI renders). Both join
  `_RIGHT_GRID_DECKS` (geometry.py and layout.py) and get `_RIGHT_SIDE_CHANNELS` `DECK`/`MIXER` splits; their
  documented jog CCs turn both jogs live side-aware. Catalog fixes found on the way: `catalog/ddj_flx4.py`
  re-transcribed from the official list (the community profile had PLAY/PAUSE on note 0, pads on channels
  6/7 and KEYLOCK/SLIP/REVERSE/QUANTIZE buttons the FLX4 doesn't have), and the DDJ-800's `VIEW` is note 122
  (103 was its long press). Tests that needed a controller without geometry use the new
  `geometry_free_controller` conftest fixture. Not done: a hardware check of either profile.
- [x] **DDJ-REV5 catalog fix** (`v0.48.139-ddj-rev5-catalog`, issue #346) — BPM TRANSITION SELECT (D9) moved to
  MIDI channel 7 note 62, as the bundled MIDI Message List prints it (status `0x96`); the catalog had it on deck
  channels 1-4, where note 62 is DECK1/3 / DECK2/4's deck-on/off indicator (D26), so a live press resolved to
  nothing. Every other static entry re-checked against a 300 DPI render and matches (pinned by a test); the PDF's
  own contradiction (BPM TRANSITION SELECT +SHIFT and FX1-1 +SHIFT both on channel 7 note 48) is documented, both
  rows staying out as `+SHIFT` rows. Geometry labels unchanged.
- [x] **DDJ-REV5 and Inpulse 500 real layout** (`v0.48.137-geometry-rev5-inpulse500`, issue #339) — every
  catalog control of both controllers has a `CONTROL_GEOMETRY` marker on its flat `reference.png`, both decks
  (`" (R)"` copies) and both pad grids, each tied to its catalog name through the bundled PDF's callouts
  (DDJ-REV5 MIDI Message List; Inpulse 500 MIDI COMMANDS sheet), 300 DPI renders. Both join
  `_RIGHT_GRID_DECKS` in `geometry.py` and `layout.py` (a test now checks the two tables match).
  DDJ-REV5's jog CCs are documented and 0x40-centred, so its jogs turn live side-aware (`gui/jog.py`
  `_TWO_JOG_RULES`, shared with XDJ-XZ); the Controller Images overlay now spins a controller's own
  `"Jog wheel (R)"` marker when it has one instead of always the left one. Left out: the Inpulse jogs
  (two's-complement CCs, `decode_jog_delta` reads 0x40-centred only), DDJ-REV5's CROSSFADER REVERSE
  (front panel). Found in passing: the REV5 PDF prints BPM TRANSITION SELECT on channel 7, the catalog
  has it on channels 1-4 — not changed here.
- [x] **Accent-insensitive search** (`v0.48.135-accent-insensitive-search`, issue #343) — the command
  palette and the reverse function search share one Qt-free normaliser (`search_text`: NFKD, combining marks
  dropped, casefold, Unicode letter/digit tokens) for index text and queries, so `pref`, `préf` and `PRÉF` all
  find `Préférences` and `bibliotheque` finds `Bibliothèque`; scoring is unchanged.
- [x] **French UI: missed windows and undo/redo labels** (`v0.48.132-french-missed-windows`, issue #337) — the
  command palette, Helpful Notes, Report a Problem (window only; the report stays English for GitHub), Review
  mapping changes, Stage Mode (and its ON/OFF), the sync set editor, Preferences' `(not connected)` suffix and
  Help menu document titles are translated; Edit → Undo/Redo texts too, while the change log keeps its English
  summary. `tests/test_untranslated_strings.py` now fails on a literal passed to a widget text API outside `tr()`.
- [x] **Macros share their output port** (`v0.48.131-macro-port-sharing`, issue #336) — overlapping macro runs
  on one port share a single ref-counted handle, and a run closes the port before a delay longer than 500 ms
  (`HOLD_PORT_MAX_DELAY_MS`), reopening it after, so Sync, Live send and other macros can reach a Windows
  controller (one client per output) while a macro waits; undelayed bursts still open the port once.
  `run_macro` releases the port during long sleeps too. Not verified on a real Windows driver.
- [x] **Plug-in Sync port identity** (`v0.48.130-plug-in-port-identity`, issue #335) — the trailing port
  index is stripped only on Windows, where it is appended; on macOS/Linux the full port name identifies a
  device, so controllers whose names end in a model number (`DJControl Inpulse 500` / `300`) are no longer
  counted as one, and plugging one never re-syncs the other.
- [x] **French cheat sheet and mapping comparison** (`v0.48.129-french-cheat-sheet-diff`, issue #333) — the
  cheat sheet export window and the PDF it writes (page titles, glossary, column headings, `Page N`, legend,
  footer, PDF title) follow the interface language; the mapping comparison window and its report (group names,
  counts, `platine`/`slot` labels, change details) too, via a `MappingDiff` translator passed to `diff_configs`.
  Its group names left `test_french_help_labels.py`'s exception list. The English docs capture now opens the
  mapping like File → Open, so the regenerated `dashboard.png` names it in "Your files".
- [x] **French UI: last leftovers** (`v0.48.128-french-last-leftovers`, issue #331) — the Dashboard's
  `(640 commande(s))`, the Preferences Plugins prefixes and Controller sync hint, the statistics'
  `Sans catégorie` / `(sans genre)` bars, the cheat sheet and Layer Map slot suffix (through the
  `FunctionNames` translator), and the French help of MIDI Macros (its French labels) and Find function /
  command palette (the French keywords); the macro labels left `test_french_help_labels.py`'s exception list.
  The Live Monitor's virtual-destination label now wraps (its check box forced ~100 px of extra width in
  French; checked on cocoa at 1000x650 with `qtbase_fr`). `Mapping : aucun ouvert` in
  `interface-language-fr.png` was the capture script setting `current_path` without File → Open's refresh, not
  an app bug: the capture now opens the file like File → Open (from a `/tmp` demo folder) and the PNG is
  regenerated.
- [x] **French UI: visual audit on macOS** (`v0.48.127-french-visual-audit`, issue #327) — every tab, tool dock
  and main dialog grabbed in French on the real cocoa platform at 1280x820, 1000x650 and 900x600. Fixed: the Music
  Library's content minimum now follows its layout (French squeezed `Réinitialiser les filtres` at 900x600), its
  genre/key/Camelot combos fit their `Toutes les …` entry, and the edit panel's empty prompt wraps. Regenerated
  `interface-language-fr.png` (the Dashboard is now French throughout). Still English: the MIDI Macros dialog
  (#326), the Plugins tab's `Controller:`/`Software:` prefixes, and `Uncategorized` in Statistics.
- [x] **French UI: validation, detection, Controller Setup errors, macros, French search keywords**
  (`v0.48.126-french-messages-search`, issue #326) — `validator.validate`, the detection reasons
  (`integration_detection`), `function_names.function_label`'s slot suffix, `session_player._parse_int` and
  `midi_macros`' editor errors take an optional `translate` (English by default); Controller Setup's MIDI output
  errors and `Source` column and the whole MIDI Macros dialog are translated. Function search (and the command
  palette) accepts `platine N` / `emplacement N` / `clic`, `appui` / `sortie`, `voyant` alongside the English
  keywords. Checked on `cocoa` with the French catalogue and `qtbase_fr`.
- [x] **French help texts name the French labels** (`v0.48.125-french-help-labels`, issue #325) — the French
  `?` help bodies quote the buttons and labels as the French UI shows them (Actualiser les ports, Envoi live,
  Disposition, Démarrer le routage, ...); `tests/test_french_help_labels.py` fails when a bold label of a French
  help text is not a French UI translation, except an explicit list (Serato names, keys, still-English windows).
- [x] **French UI: contextual help texts** (`v0.48.124-french-help-texts`, issue #320) — every `?` help popup
  (title, rich-text body, tooltip, `Open full guide`) is translated through the `HelpTexts` catalogue context at
  show time; Controller Setup's four panel texts moved into `help_texts.py` to share it. The linked guides stay
  English; still-English buttons keep their English names in the French texts (to align once #317/#318 land).
- [x] **French UI: computed reports and messages** (`v0.48.123-french-computed-text`, issue #319) — the
  Ready-for-live findings, the latency statistics line, change-history entries (kind, status, per-file
  changes, revert reasons, and the stored summaries this app writes) and macro results follow the interface
  language through an optional `translate` argument on the Qt-free builders; `main_window.py`'s remaining
  message boxes, status-bar messages, file dialogs, menu tooltips and dock title bars are wrapped in `tr()`.
  CSV exports stay English. Checked in French on cocoa.
- [x] **French UI: mapping tabs, Controller Images, Controller Setup, Dashboard** (`v0.48.122-french-mapping-tabs`,
  issue #318) — the By Channel / By Deck / By Controller tabs (trees, deck filter, display layers, Live send),
  the edit / validation column, Controller Images, Controller Setup (and its submission dialog) and the Dashboard
  cards are translated. The deck filter and the TSI device picker no longer read translated labels; three Qt-free
  helpers take the #313 `translate` argument. The cocoa check also widened Controller Setup's send fields and the
  edit panel's fields (they scroll instead of shrinking) and let the submission dialog's fields grow.
- [x] **French tool windows** (`v0.48.121-french-tool-windows`, issue #317) — Live Monitor, MIDI Routing
  (and its route-transform dialog), MIDI Clock, Metronome and Controller Emulator (incl. its Pad colours row)
  are translated, as are the tool docks' title bars (titles, Dock/Undock, Close) and their ☰ Window menu.
  Checked in French on the real cocoa platform; the widest rows got shorter French labels.
- [x] **Stop waiting macros on close** (`v0.48.120-stop-macros-on-close`, issue #314) — closing the main
  window now calls `MacroPlayer.stop_all()`, and closing the macro editor stops its Test player, so a macro
  waiting between steps releases its output port right away instead of at process exit. Follow-up of #308.
- [x] **French UI: remaining English** (`v0.48.119-french-ui-remaining`, issue #313) — the Music Library's
  duplicates and health-report windows, the Live Monitor lock tooltip shown while `● Rec` records, and text built by
  Qt-free modules (Sync result summary, Set panel summary and transition notes, smart-playlist rule summaries and
  sort names, health issue labels) are now translated. Qt-free modules mark English templates with
  `i18n.QT_TRANSLATE_NOOP` and take an optional `translate` callable (identity by default), so they stay Qt-free
  and testable. Checked in French on macOS (cocoa): no clipped text; the duplicates tier titles now span the tree
  and the smart-playlist fields grow so placeholders aren't cut.
- [x] **Macros open their port once per run** (`v0.48.118-macros-open-port-once`, issue #308) — a macro no
  longer opens and closes its output port for every step: `run_macro` and the GUI `MacroPlayer` open it once
  through `midi_io.open_midi_output` and keep it open across the step delays, closing it when the run ends,
  fails, is stopped (`stop_all`) or the player is destroyed. Follow-up of Sync's #297.
- [x] **● Rec freezes the Live Monitor** (`v0.48.117-rec-live-monitor-changes`, issue #307) — stopping the Live
  Monitor mid-recording silently dropped the ports ● Rec read from its stream, and starting it (by hand or the
  mapping-load auto-start) tried to open ports ● Rec held, refused on Windows. `LiveMonitorView.set_locked`
  greys out Start/Stop and the inputs with a tooltip until `■ Stop`; an auto-start requested meanwhile runs
  right after it. Chosen over handing ports back and forth: no window where a port is closed by one listener
  and not yet opened by the other.
- [x] **French UI leftovers** (`v0.48.116-french-ui-leftovers`, issue #306) — the ● Rec / Sync / sync-scene
  tooltips, ● Rec status-bar messages, replace prompts and quit prompt, the MIDI Latency Test echo warning, the
  Rename files relink warning and the whole Music Library tab (side tabs, panels, table headers, filters, status
  line, its dialogs, the Set panel and the preview bar) now go through `tr()` and are translated. Filter and
  mix-path combos read their item data, never the translated label. Still English: the duplicates and
  health-report windows, and text built by Qt-free modules (Sync result summary, Set summary, smart-playlist
  rule summaries).
- [x] **Plug-in Sync ignores a Windows port renumbering** (`v0.48.115-plug-in-sync-renumbering`, issue #305) —
  `PlugInSyncTracker` compared raw output-port names, so a controller Windows renumbered when another device came
  or went (`DDJ-XP2 1` → `DDJ-XP2 0`) looked plugged in and was synced again. It now counts ports by
  `controller_sync.port_identity` (trailing index stripped); a real replug or a second identical unit still syncs.
  Verified with fake port lists only, not on a real Windows machine.
- [x] **● Rec collapses CC traffic** (`v0.48.114-rec-collapse-cc`, issue #298) — a fader, knob or jog moved
  during `● Rec` no longer adds hundreds of Control Change messages to a set replayed at every launch:
  `controller_sync.collapse_control_changes` keeps the last value per (channel, CC) at its last position, notes
  untouched, and the status bar says how many were collapsed. Controller Setup's `sync_set_from_events` still
  keeps every row (the user reviews them there).
- [x] **Sync opens each output port once per set** (`v0.48.113-sync-open-port-once`, issue #297) —
  `run_sync` sent every message through `send_midi_message`, which opened and closed the port each time (slow
  for a 100+ message set, and some drivers drop messages on reopen). `midi_io.open_midi_output` now opens the
  port once and yields a sender; launch, plug-in, scene-switch and manual Sync all go through it. A port that
  fails to open still only fails its own set. The sync set editor's `Send selected` sends one message, so it
  keeps `send_midi_message`; macros (with per-step delays) are unchanged.
- [x] **● Rec suspends macros and MIDI Learn** (`v0.48.112-rec-suspends-macros`, issue #296) — a press recorded for
  a sync set also played the macro bound to it, and a pending MIDI Learn could take it. While `● Rec` records,
  `MainWindow._on_live_midi_event` now skips both; the start status message says so.
- [x] **● Rec through the Live Monitor stream** (`v0.48.111-record-via-live-monitor`, issue #295) — on Windows a
  MIDI input has one client only, so ● Rec failed on every input the Live Monitor had auto-opened. It now takes
  those ports' events from the Live Monitor's stream (like MIDI Learn) and opens only the other ports itself; no
  port is recorded twice. Tested with fake monitors only, not on real Windows.
- [x] **Workspace page Preferences table** (docs-only, no tag, issue #299) — `features/workspace.md` listed the
  General tab twice; merged into one row matching the real dialog (adds language, plug-in and scene-switch sync).
- [x] **Controller sync recording review** (`v0.48.110-controller-sync-record-review`, review of PR #181) —
  `● Rec` named an unknown same-maker device after a known controller (its set replaced the real one and Sync
  then sent to the real controller), collapsed two ports of one controller into one set, dropped every
  recording on a declined replacement, and missed Windows output ports. Now: exact catalog matches only, one
  set per port, No keeps the stored sets but saves new controllers' sets (maintainer-confirmed), output found by
  controller at send time. Maintainer decisions: only recognized controllers are recorded (IAC/unknown ports
  ignored, named in the status bar), and quitting mid-recording asks Save / Discard / Cancel. Also: menu-corner
  relayout on ● Rec → ■ Stop, Dashboard files card refresh, failed inputs named, docs. Left open: Windows
  exclusive inputs (record through the Live Monitor stream), per-message port open/close at launch Sync
  (done, issue #297), recording size cap, macros / pending MIDI Learn firing during ● Rec.
- [x] **Visual check on macOS (cocoa), English and French** (`v0.48.109-cocoa-visual-check`, issue #290) —
  the main window (every tab at 1280x820 / 1000x650 / 900x600, every menu), Preferences, Stage Mode and every
  #282 window (default and minimum) grabbed on the real `cocoa` platform in both languages. Found and fixed:
  main tabs elided to "Pa…" / "Par ca…" in French and the Dashboard's controller tabs to "DD…" (now whole titles
  with scroll arrows, `window_size.keep_tab_titles_whole`, plus shorter French titles); Music Library side tabs
  cut to "Tr…" / "Hi…"; wizard sync checkbox clipped in French; Layer Map minimum 963 px wide in French; MIDI
  Latency Test minimum 617 px tall (both languages); Preferences minimum 1118 / 1243 px wide because of the
  workspace path. French regression tests added to `tests/test_small_windows.py`.
- [x] **Doc screenshots for the v0.48.90–v0.48.107 features** (docs-only, no tag, issue #289) —
  `scripts/capture_docs_screenshots.py` now also captures First-run setup (both list pages, demo port
  names + copies of the fixture in a throwaway `/tmp` home), Layer Map, Ready for live, MIDI Latency Test
  (a simulated in-process loopback, illustrative timings), the command palette, the Music Library's
  cover art / statistics / smart-playlist rules / rename preview / change history (on the synthetic demo
  library), and Interface language (French Dashboard + a Preferences crop that stops above the
  path rows). Stage Mode already had its screenshot. Each PNG checked by eye before being linked.
- [x] **Emulator KEY SHIFT fix** (`v0.48.108-emulator-key-shift`, issue #288) — `layout.pick_default_variant`
  used a plain "shift" text match, so on DDJ-1000 / DDJ-FLX10 / DDJ-800 the Controller Emulator with SHIFT
  latched picked a plain KEY SHIFT pad-mode variant as the SHIFT one. The bank-aware rule from #280 moved
  from `cheat_sheet` to `gui/layout.py` (`is_shift_variant` / `is_plain_variant`), shared by the emulator,
  live send, the cheat sheet and Layer Map; regression tests on the real catalog entries.
- [x] **Small-window audit** (`v0.48.107-small-window-audit`, issue #282) — every window of the
  v0.48.90–v0.48.103 batch grabbed offscreen at its default and minimum size (Stage Mode and the Music
  Library at 1280x820 / 1000x650 / 900x600). Found: default sizes up to 1100x640 opened past a 1000x650
  screen; Layer Map / Ready for live / Statistics / Rename / Change history tables collapsed to a sliver
  at minimum size; MIDI Latency Test and the Smart playlist editor squeezed their spin boxes and combos
  (Qt's window minimum ignores word-wrapped labels), Rename files clipped its warning; Layer Map's section
  combo truncated to "All sect"; the Statistics tab bar scrolled behind arrows; Stage Mode out of full
  screen crushed the controller to a sliver. Fixed with `gui/window_size.py` (`fit_to_screen`,
  `usable_minimum`, `keep_wrapped_text_visible`); `tests/test_small_windows.py` is the regression check.
  First-run wizard and the cover-art row were already fine; the Command palette's results list got a floor. Not done: a check on the real
  `cocoa` platform (offscreen only).
- [x] **French UI follow-up** (`v0.48.106-french-ui-followup`, issue #281) — `tr()` on the
  menu entries added in parallel with #263 (Help → First-Run Setup, Edit → Ready for Live,
  View → MIDI Latency Test / Layer Map / Stage Mode, the Macros menu's fixed entries), the four
  windows they open, and the #256–#261 Music Library buttons and windows (cover art, statistics,
  smart playlists, rename files, change history); 196 new French strings. Layer Map's section
  filter now goes by index. Still English: the rest of the Music Library tab and the tool docks.
- [x] **Cheat sheet KEY SHIFT fix** (`v0.48.105-cheat-sheet-key-shift`, issue #280) — the
  cheat sheet treated every pad of the DDJ-1000/DDJ-FLX10/DDJ-800 `KEY SHIFT` pad mode as a
  SHIFT variant (the bank's own name contains "SHIFT"), printing its plain functions on
  `SHIFT:` lines. The Layer Map's bank-aware rule moved to `cheat_sheet.is_shift` and is now
  shared by both (`layer_map.is_shift` is the same function); `_is_plain` strips the bank too.
  Regression test on DDJ-1000's real `KEY SHIFT, PAGE 1` variants.
- [x] **Change history: cover art and renames** (`v0.48.104-change-history-hooks`, issue #279) —
  `Set cover…` / `Remove cover` and `Rename files…` (and every undo/redo of them) are now logged in the
  persistent Change history. A cover entry keeps the previous picture so `Revert…` can put it back, but
  only while the file still holds the cover this app wrote (else "its cover changed since"); a rename
  entry reverts through the existing `rename` reverter (moves back, relinks index and playlists).
- [x] **Faster startup** (`v0.48.103-faster-startup`, issue #264) — Qt-free
  `startup_timing.py` (`StartupTimer`; `djmidi.main()` starts it before the GUI import,
  `gui.app.run()` marks each phase and logs `Startup: time to first window … ms` with a
  per-phase breakdown on the first event-loop turn). Measured offscreen on a loaded machine:
  `MainWindow()` 0.78 s → 0.48 s, by deferring the two costs that dominated — the Dashboard's
  14 controller-card photos (2000 px PNGs smooth-scaled, ~0.3 s; now loaded when a card is
  first shown) and four `LiveSendControl` MIDI output-port scans (~25 ms each; the By… and
  Controller Images views now pass `defer_port_scan=True`, scanning on first show or first
  `selected_port()`). The tab widgets themselves stay eagerly built: live MIDI, selection
  sync and controller detection drive the By… and Controller Images views from any tab, and
  Music Library already opens its DB lazily.
- [x] **French UI translation** (`v0.48.102-french-ui`, issue #263) — Qt `.ts`/`.qm` pipeline
  (`scripts/update_translations.sh`), a `Language` preference (System / English / Français, default English,
  applied at launch) and French for the menus, main tabs, menu-bar buttons and the Preferences dialog (plus Qt's
  own standard buttons). Tab content, tool windows, messages and help texts stay English for now.
- [x] **macOS signing and notarization plumbing** (`v0.48.101-macos-signing`, issue #262) —
  `scripts/macos_signing.sh` (import certificate into a throwaway keychain, inside-out hardened-runtime
  signing with `packaging/macos/entitlements.plist`, `notarytool` + staple + `spctl`, cleanup), called
  from `build.sh` and `draft-release.yml`; every step skips cleanly without secrets, partial secrets
  fail. Secrets listed in `docs/developer/cicd/macos-signing.md`; dry-run tests in
  `tests/test_macos_signing.py`. Real Developer ID signing/notarization still needs the Apple account.
- [x] **Change history for risky library writes** (`v0.48.100-change-history`, issue #261) —
  Qt-free `library/change_log.py` over two new `LibraryDB` tables (`change_log`,
  `change_items`, before/after JSON per file): every tag write (single, bulk, analysis,
  and their undos, via a `recorder` hook on `WriteTrack(s)MetadataCommand`) and every
  duplicate moved to the Trash (`trash_file` now returns the path inside the Trash) is
  logged; the Music Library tab's `Change history…` window inspects and reverts entries
  after a restart. Reverts only touch files still in the state this app left them in
  and are logged themselves. `record_change` / `record_renames` / `register_reverter`
  are the hooks for cover art (#256) and renaming (#260), built in parallel.
- [x] **Template-based file renaming** (`v0.48.99-rename-files`, issue #260) — Qt-free
  `library/rename.py` (`plan_renames`/`plan_from_db` preview with conflict, missing-tag and
  refused statuses; `apply_renames` re-checks then renames inside each file's own folder and
  updates the index via `LibraryDB.rename_track_paths`; `export_mapping_csv` old → new CSV)
  behind the Music Library's `Rename files…` dialog and an undoable `RenameFilesCommand`.
  Never renames outside library roots or inside `_Serato_`/`PIONEER`/`_Traktor`/… folders.
- [x] **Smart playlists** (`v0.48.98-smart-playlists`, issue #259) — Qt-free
  `library/smart_playlist.py` (`SmartRules`: category/family, genre, text, BPM range, Camelot
  key exact or compatible, not played for N days, order, limit; `evaluate`; JSON round trip)
  stored as a `"smart"` playlist row plus a `smart_playlists` rules table in `LibraryDB`, the
  evaluation written into `playlist_tracks` so export/compare need no change. Re-evaluated after
  every scan, every history load and on `Refresh smart playlists`; `New smart playlist…` /
  `Edit smart rules…` open `SmartPlaylistDialog`. Loaded history's play counts now persist in a
  `play_stats` table for the not-played rule.
- [x] **Library statistics** (`v0.48.97-library-stats`, issue #258) — Qt-free
  `library/stats.py` (`compute_library_stats`: confirmed categories, genre tags grouped
  case/space-insensitively, 5-BPM histogram, Camelot wheel distribution, files added per
  month by file mtime, most/never played from loaded play history #227) behind a
  `Statistics…` button in the Music Library tab opening `LibraryStatsDialog` — `QPainter`
  bar charts, one tab per statistic, scoped by the table's filters, read-only snapshot.
- [x] **Near-duplicate track suggestions** (`v0.48.96-near-duplicates`, issue #257) — the
  duplicates finder gains a third, suggestion-only tier: `duplicates.find_version_variants`
  groups tracks by artist + title once trailing version markers (`(Radio Edit)`,
  `(Extended Mix)`, `[Remastered 2011]`, `- Club Mix`, remixes…) are stripped, keeping a group
  only when it holds two different versions. Listed in their own section of the Duplicate
  tracks window with each file's title, never tickable, and ignored by `discard.plan_discard`.
- [x] **Cover art in the Music Library** (`v0.48.95-cover-art`, issue #256) — Qt-free
  `library/cover_art.py` (`read_cover_art` for display with a fallback to any embedded picture,
  `read_front_cover` for the managed slot, `write_cover_art` replacing/removing only the front
  cover: ID3 `APIC` type 3, FLAC picture type 3, Vorbis `metadata_block_picture` type 3, first MP4
  `covr`; JPEG/PNG by magic bytes, 16 MB cap). Track panel preview + `Set cover…`/`Remove cover`
  through the undoable `WriteTrackCoverCommand`; Serato/Traktor frames and other pictures tested
  byte-identical.
- [x] **MIDI round-trip latency monitor** (`v0.48.94-midi-latency`, issue #255) — Qt-free
  `midi_latency.py` (`LatencyProbe` state machine with injected send/receive/clock, `run_probe`,
  `compute_stats`: min/median/max/mean + jitter, `open_port_pair` for real mido ports) behind
  `View → MIDI Latency Test…`. Per-ping velocity matching so late echoes aren't miscounted; Note Off
  after each ping; the worker thread keeps Qt timer granularity out of the timing. The dialog and
  the feature page both state the result only means something with an echoing port/device.
- [x] **"Ready for live" mapping checker** (`v0.48.93-live-ready-check`, issue #254) — Qt-free
  `live_ready.py` (`check_live_ready` → `ReadyReport` of `ReadyFinding`s with severity, message
  and plain-language hint): per-deck missing `ESSENTIAL_FUNCTIONS` (Play/Cue/Sync/Load,
  recognised from tag words since no real Serato export maps them — warning), trigger
  conflicts reused from `validator.find_deck_conflicts` plus disagreeing copies (error), and
  input bindings without an output mapping when the function is known to have LED feedback
  (info). `gui/live_ready_dialog.py` report window (severity filters, Show control, Copy
  report) from a new button strip above the validation table and `Edit → Ready for Live…`.
  Read-only, never auto-fixes. Docs: `docs/enduser/features/live-ready-check.md`.
- [x] **Layered mapping overview** (`v0.48.92-layer-map`, issue #253) — `View → Layer Map…`:
  Qt-free `gui/layer_map.py` (`build_layer_map`: one row per physical control, one column per
  layer — Normal, SHIFT, other qualifiers, each pad bank ± SHIFT — all derived from
  `layout.reverse_lookup()` names, never invented; cells `mapped`/`partial`/`free` from
  `cheat_sheet.build_function_index`, LED-only sections excluded) behind a thin read-only
  `LayerMapDialog` (controller/section filters, *Only controls with a free layer*, *Refresh*).
- [x] **MIDI Learn for macros** (`v0.48.91-macro-midi-learn`, issue #252) — `MidiMacro.trigger`
  (`MacroTrigger`: Note On/CC, channel, data1, input port; persisted in the macro's JSON only when
  set), learned by a `Learn` button in Manage Macros (live events routed to the open dialog via
  `MainWindow._macro_dialog`, reusing `midi_learn.trigger_from_event` and the Live Monitor
  auto-start of #220). A live press fires `macros_for_event` through the existing `MacroPlayer`;
  validation refuses shared triggers and self-retriggering macros on a loopback port.
- [x] **First-run setup wizard** (`v0.48.90-first-run-wizard`, issue #251) — Qt-free
  `first_run.py` (first-launch gate, controller detection by port name merged per controller,
  read-only listing of `~/Music/_Serato_/MIDI/Xml`) behind a skippable `QWizard`: pick the
  detected profile for the Dashboard, open the newest Serato mapping, start a `● Rec` sync-set
  recording. Shown once, only in the real app with no preferences file (QSettings flag
  `ui/first_run_wizard_done`), never under `--startup-screenshot`; `Help → First-Run Setup…`
  reopens it.
- [x] **Hercules DJControl Inpulse 500 profile fix** (`v0.48.89-inpulse-500-profile-fix`, issue #247) — the
  catalog is re-transcribed from the bundled official MIDI Commands sheet (300 DPI renders): deck buttons on
  ch 2/3 (+SHIFT 5/6), the 8-mode pad banks on ch 7/8 (+8 with SHIFT), PAD MODE 1-8 and long-press notes,
  PFL/FX/crossfader-curve/browse/LOAD buttons. Four self-contradictory sheet rows are dropped (Guides and
  Assistant share `90 01`; deck 2 Mode 4A and Load 2 +SHIFT have mismatched channel/status). `pad_colours`
  now derives its LED notes from the catalog's `pad_trigger()`, and the emulator's PAD MODE buttons steer
  pad clicks to the chosen bank. Hardware verification still pending.
- [x] **Stage Mode** (`v0.48.88-stage-mode`, issue #230) — `View → Stage Mode` (`Ctrl+Shift+F`)
  opens a full-screen, high-contrast window with only a Controller Emulator and a compact Live
  Monitor (latest event large, last six below, jog ticks excluded); Esc exits; session-only.
  Qt-free `stage.py` (line formatting, bounded log) + `gui/stage_window.py`; every live emulator
  update now goes through `MainWindow._emulator_views()` so the stage emulator follows the
  hardware like a dock. Docs: `docs/enduser/features/stage-mode.md` + `stage-mode.png`.
- [x] **Command palette** (`v0.48.87-command-palette`, issue #222) — Cmd+K (`Ctrl+K`) opens one
  keyboard-only search over every enabled menu action, every tab, the loaded mapping's functions
  (reusing `function_search`) and the Music Library's tracks; Enter runs/opens, Esc closes. Qt-free
  ranking in `command_palette.py` (exact > prefix > substring > subsequence, kind order breaks ties),
  thin `gui/command_palette.py` dialog; tracks only once the library tab opened its index.
- [x] **MIDI Learn in the mapping editor** (`v0.48.86-midi-learn`, issue #220) — Qt-free
  `midi_learn.py` (`trigger_from_event`: only a Note On with velocity > 0 or a CC, input
  direction; `find_trigger_conflicts`/`describe_conflicts`; `find_parent_control`) behind a
  `Learn` button in the edit panel's Control, function and By Deck group forms. Events come from
  the Live Monitor (`MainWindow._on_live_midi_event` → `EditPanel.feed_learn_event`, auto-started
  via `_ensure_learn_listening`); 10 s timeout, the button doubles as Cancel; a conflicting
  trigger asks first. The reassignment is a `QUndoStack` macro of the existing
  `SetAttrCommand`/`SetGroupAttrCommand` (one undo step; group-aware, also updating the
  `MappingGroup`'s own trigger fields).
- [x] **Pad LED colours** (`v0.48.85-pad-colours`, issue #232) — research first: of the 14 bundled
  controller PDFs (300 DPI renders), only the Hercules DJControl Inpulse 500 sheet prints a
  velocity → colour table (p. 5/14, 19 colours); every Pioneer/AlphaTheta list only says "color
  number (1-127)". Qt-free `pad_colours.py` registers that one palette, with pad LED notes from the
  same sheet (ch 7/8, `16·(mode-1) + (pad-1)` +8 SHIFT — not the community catalog's ch 1/2 notes
  40-47, which contradict it: catalog fix left as a follow-up). Controller Emulator gains a Pad colours
  row (deck / mode / SHIFT / colour, *Paint*, *Save to sync set*) that merges Note Ons into the
  active scene's sync set; colours read back from it.
- [x] **CI startup screenshot** (`v0.48.84-build-smoke-screenshot`, issue #231) — the app's new
  `--startup-screenshot PATH` flag grabs the main window 2 s after startup;
  `scripts/smoke_test_executable.py --screenshot` waits for that PNG and fails on an early exit or a
  missing picture, and `Build Executables` uploads it (plus logs and console output) per OS as
  `djmidi-studio-<os>-startup-screenshot`, even when the job fails. The release workflow is unchanged.
- [x] **Playlist comparison** (`v0.48.82-playlist-compare`, issue #229) — Qt-free
  `library/playlist_compare.py`: an app playlist vs a Serato crate or one playlist of a Traktor `.nml`,
  matched by NFC-normalized path occurrence by occurrence; reports tracks only on each side and the
  shared tracks out of order (complement of a longest increasing subsequence, so one move flags one
  track). Music Library: *Compare with crate…* / *Compare with Traktor…* + a read-only three-tab
  `PlaylistCompareDialog`; export stays separate.
- [x] **MIDI macros** (`v0.48.81-midi-macros`, issue #228) — Qt-free `midi_macros.py`: named sequences of
  `SyncMessage`s with an optional per-step delay, one JSON file each in the workspace's new `Macros` folder,
  port resolved like Sync. A `Macros` menu plays them (optional per-macro keyboard shortcut, app-wide);
  `MacroPlayer` schedules delays on `QTimer`s so nothing blocks; `MacroManagerDialog` creates/edits them
  (refuses shortcuts the app's menus already use, can append a recorded sync set, `Test` button).
- [x] **Played-tracks history** (`v0.48.80-played-history`, issue #227) — Qt-free
  `library/history.py` reads Serato `History/Sessions/*.session` (crate chunk framing, numbered `adat`
  fields) and Traktor `History/*.nml` (`EXTENDEDDATA` start date/time, deck, `PLAYEDPUBLIC`) read-only,
  both formats confirmed on the maintainer's real folders first; the Music Library tab's new History
  panel lists sessions newest first and selects the indexed tracks never played. Fixtures synthetic.
- [x] **Report a problem** (`v0.48.79-report-a-problem`, issue #226) — `Help → Report a Problem…`:
  Qt-free `problem_report.py` collects app/OS/Python/Qt versions, enabled plugins and the last 40 log
  lines (home paths rewritten to `~`, no mapping/library content) into an editable preview
  (`gui/report_problem_dialog.py`); the edited text is copied to the clipboard and opened as a
  pre-filled GitHub issue, the log block dropped from the URL when it would exceed 6000 chars.
- [x] **Library health report** (`v0.48.78-library-health`, issue #225) — Qt-free
  `library/health.py`: `iter_health_check` opens each present indexed track once with mutagen
  (header + tags, read-only) and reports unreadable/corrupt, zero-length (0 bytes or 0 s),
  empty title/artist, missing embedded artwork and low bitrate (≤128 kbps) as `HealthIssue`
  rows; `filter_issues`/`export_csv` back the filters and CSV export. Music Library tab gains a
  `Health report…` job (same `QTimer` slice pattern as duplicates) opening
  `gui/health_report_dialog.py` (per-kind check boxes with counts, text filter, sortable
  table, Show in library / Reveal in Finder / Export CSV…).
- [x] **Background BPM/key analysis** (`v0.48.77-background-analysis`, issue #224) — Music Library
  `Analyse BPM/key` estimates tempo/key (librosa, optional `analysis` extra; 60 s clip per track) for
  tracks missing either tag, as a stoppable `QTimer`-sliced job. Estimates are stored as suggestions
  only (`analysis_suggestions` table, keyed to the file's mtime), shown amber `? value`, and written
  only through `Apply analysis suggestions…` (empty tags only, one undoable `WriteTracksMetadataCommand`).
  Disabled with an explanatory tooltip when librosa is missing.
- [x] **Live conflict detection** (`v0.48.76-live-conflicts`, issue #223) — Qt-free
  `validator.find_deck_conflicts`: a trigger whose `click` mappings bind two or more distinct
  `(tag, slot_id)` functions on the same deck (identical 10x duplicates collapse to one, so the
  real fixture reports none; output mappings ignored). Live Monitor flags such an input's row in
  amber with a `CONFLICT deck N: …` prefix and counts hits/triggers under its status; Clear log
  and loading a mapping reset the counter.
- [x] **Set preparation** (`v0.48.74-set-preparation`, issue #221) — Qt-free `library/set_prep.py`:
  a hand-ordered set draft (paths) resolved against the library rows into `SetTrack`s (BPM, Camelot,
  energy parsed from the `Energy` tag, 1–10), one `Transition` per adjacent pair using
  `playlist.is_bpm_compatible` (± % tolerance) and `is_camelot_compatible` — `incompatible` only on a
  known clash, `unknown` when a BPM/key is missing; order helpers (`insert_paths` dedups, `move_rows`,
  `remove_rows`); the draft + tolerance persisted in `library_settings`. GUI `gui/set_preparation.py`:
  a fourth Music Library side tab, `Set` — table rows drag in (`LibraryTableModel.mimeData`,
  `SET_TRACKS_MIME`), the list reorders by internal drag or Move up/down, a painted BPM/energy curve
  (red = incompatible, dashed = unchecked), `Save as playlist…` (source `set`), and direct Serato crate
  / Traktor playlist exports through the existing exporters. Never reorders on its own.
- [x] **Readable function names** (`v0.48.72-readable-function-names`, issue #209) — Qt-free
  `function_names.py`: `FUNCTION_NAMES` maps the only four tags the real Serato exports contain
  (inventoried from `data/xdj_xz-ddj_xp2-4decks.xml` + `data/serato/*.xml.zip`; a test keeps the table
  equal to that set) to labels built from the tag's own words — `Auto loop`, `Loop roll`,
  `Codfather ST`/`FX` (re-cased only: their meaning was never confirmed). Slots stay numbers
  (`Loop roll · slot 3`), never loop lengths, since slot→length isn't documented; alias values (LED
  levels) aren't used; unknown tags (Traktor commands included) stay raw. Used by the By Channel /
  By Deck / By Controller trees (raw tag in each row's tooltip; `tree_model.MappingFilterProxy` keeps
  the By Channel filter matching raw tags), Find function (readable words searchable too, raw tag in
  the tooltip), Compare mappings (`DiffEntry.old_raw`/`new_raw`/`raw_summary()` → tooltip; sorting
  stays on raw tags) and the cheat sheet (`function_text`; a final `Function names` glossary sheet
  maps each short name to its tag, since paper has no tooltip).
- [x] **Docs screenshots for the 2026-10 features** (`v0.48.71-docs-screenshots-2026-10`, issue #213) —
  `scripts/capture_docs_screenshots.py` now also captures the cheat-sheet export dialog and a rendered page, the mapping
  diff window, Find function, the duplicates and relink dialogs, the audio preview bar and the sync scene combo, all from
  the data/ fixture mapping or the synthetic demo library (never real preferences/library); each image is referenced
  from its `docs/enduser/features/` page. `tests/test_capture_docs_screenshots.py` covers the script's helpers.
- [x] **Sync when switching scene** (`v0.48.70-sync-on-scene-switch`, issue #212) — new
  `PluginPreferences.sync_on_scene_switch` (default off), a Preferences checkbox next to the other sync
  options; when on, changing the sync scene combo sends the new scene's sets to connected controllers right
  away through the same `active_sync_sets()` + `run_sync` path (status bar only, nothing when the scene did
  not change or has nothing to send).
- [x] **Mix path tolerance and length controls** (`v0.48.69-mix-path-controls`, issue #211) — `Auto: mix path…` now opens
  `MixPathDialog` (BPM direction, BPM tolerance ±%, maximum length) with a note that only the currently filtered tracks
  are used; `workspace.generate_playlist_path` passes `max_length` through to `build_playlist_path`. Last values are a
  `workspace.MixPathOptions`, clamped on load and stored in a new `library_settings` table of the library index
  (`LibraryDB.get_setting`/`set_setting`), so tests on the `:memory:` index never touch the real settings.
- [x] **Audio preview controls** (`v0.48.68-audio-preview-controls`, issue #210) — the Music Library preview bar
  gained a volume slider and an Auto-advance box (off by default), both remembered via an injected
  `QSettings`-like object (`MainWindow._layout_settings()`, `None` in tests); Space = play/pause and Left/Right =
  seek ±10 s while the track table has focus (event filter → `AudioPreviewBar.handle_key`, modified keys fall
  through); at end of track, auto-advance plays the next non-missing row.
- [x] **Duplicates: move copies to the Trash** (`v0.48.66-duplicates-trash`, issue #208) — the Duplicate tracks
  window's file rows are checkable; `Move ticked to Trash…` → Qt-free `library/discard.py`: `plan_discard` pairs
  each ticked copy with a kept one and refuses a group that would keep none, `move_to_trash` uses an injected
  trash function (`QFile.moveToTrash` in the app, never a hard delete) and flags moved rows missing, and
  `repoint_playlists` (offered only when this app's playlists list a moved copy) reuses #190's `relink_tracks`, collapsing a playlist that listed both copies to the first occurrence.
  Tests use tmp_path files and a fake trash only.
- [x] **New version notice** (`v0.48.65-update-notice`, issue #193) — Qt-free `update_check.py` asks GitHub's
  `releases/latest` API (urllib, 5 s timeout, no auth) and compares the tag's numeric `X.Y.Z` prefix with
  `importlib.metadata.version("djmidi")`; every failure is silent (debug log). `gui/update_notice.UpdateChecker`
  runs it in a `QThreadPool` worker. At launch (real app only, `PluginPreferences.check_for_updates`, default on,
  at most once per 24 h via QSettings `updates/last_check`, only successful checks counted) a newer release shows
  a status bar message plus a permanent `Update available: vX.Y.Z` link; `Help → Check for Updates…` checks now
  and reports the result in a dialog. Never downloads or installs; `build.sh` gained `--copy-metadata djmidi` so
  frozen builds know their own version.
- [x] **Quick audio preview in the Music Library tab** (`v0.48.64-library-audio-preview`, issue #192) — a
  `gui/audio_preview.AudioPreviewBar` under the library table (play/pause, stop, seek slider, position/duration,
  "Start at 30%") plays the current track through QtMultimedia's `QMediaPlayer` + `QAudioOutput`. Guarded import:
  without QtMultimedia the bar is disabled with a tooltip; the player is created on the first Play only. Selecting
  another track while playing switches to it; leaving the tab (non-spontaneous hide) or `close_db()` (app close)
  stops it. PyInstaller's stock `hook-PySide6.QtMultimedia` already collects the `multimedia` plugins, so
  `scripts/build.sh` is unchanged.
- [x] **Playlist path mode** (`v0.48.63-playlist-path-mode`, issue #191) — issue #131's deferred follow-up:
  `playlist.build_playlist_path` chains tracks so every step is BPM- (±6 %) and Camelot-compatible and the BPM
  rises, falls or stays steady, via a deterministic receding-horizon beam search (beam 8, lookahead 3) over a
  per-Camelot-key BPM index (3,000 synthetic tracks well under 2 s, tested); unplaceable tracks are returned as
  leftovers. Music Library: `Auto: mix path…` (direction prompt, starts from the selected track) writes the path
  plus a separate `… (leftovers)` playlist. Simple mode stays the default.
- [x] **Relink missing library tracks** (`v0.48.62-library-relink`, issue #190) — a moved file used to stay in the
  index as one `missing` row plus a new one. Qt-free `library/relink.py` proposes, per missing track, indexed or
  not-yet-scanned files under the roots with the same name (casefold) and size (confident when unique and not claimed
  by another missing track), the same name only, or the same cached title+artist; `LibraryDB.relink_tracks` moves
  playlist entries and cached tags to the found row and drops the stale one in a single transaction. Music Library's
  `Relink missing…` opens a review dialog (confident rows pre-ticked) and asks for confirmation. Index only, no undo.

- [x] **Sync scenes** (`v0.48.61-sync-scenes`, issue #188) — several named sync sets per controller (Tek / DnB /
  Warm-up…), picked with a scene combo between `● Rec` and `⟳ Sync` (`New scene…` adds one). Sync, launch and
  plug-in sync send each controller its set for the active scene, falling back to its Default set; `● Rec` and
  Controller Setup record into the active scene. Existing sets and files load as scene "Default" unchanged;
  other scenes are stored as `<controller>.<scene>.json`. Preferences → Controller sync shows a Scene column.
- [x] **Visual diff between two mappings** (`v0.48.60-mapping-diff`, issue #189) — Qt-free `mapping_diff.diff_configs`
  reduces both sides to a multiset keyed by trigger `(channel, event_type, control, userio event)` and function
  `(tag, deck_set, deck_id, slot_id)`, counting each translation/alias signature, so Serato's load-bearing 10x
  duplication diffs cleanly (a lost copy is one `duplicates` entry, `x10 -> x9`). Kinds: re-assigned / added /
  removed (one per trigger), changed values / duplicate count (one per function, with field-level details such as
  `alias on: 127 -> 100` or `on 1 of 10 copies`). `File → Compare Mapping With…` and `Compare With Previous Version`
  (the `.bak`, disabled when absent) open the non-modal `MappingDiffDialog` grouped by kind with catalog names;
  selecting a row highlights the trigger on the layouts and selects it in By Channel like a layout click. The open
  mapping is compared as it is in the app, unsaved edits included; `Control.extra_attrs` (Traktor blob positions)
  is ignored. Page: `docs/enduser/features/mapping-diff.md`.
- [x] **Edit sync set messages** (`v0.48.59-sync-set-editor`, issue #186) — Preferences → Controller sync →
  `Edit messages…` (or double-click a set) lists a set's messages (type/channel/data1/data2), edits them with
  validation, deletes and reorders them, and can send one as a test; saved with the Preferences dialog, no
  re-recording needed. Qt-free `messages_from_rows` / `move_message` / `ControllerSyncSet.with_messages`.
- [x] **Workspace backup and restore** (`v0.48.58-workspace-backup`, issue #187) — `File → Back Up Workspace…` /
  `Restore Workspace…` (also buttons beside Preferences' files folder) zip `Documents/DJ MIDI Studio`, preferences.json
  and, when asked, the library index (SQLite online backup API, consistent while open) with a `manifest.json`. Qt-free
  `djmidi.backup`: restore is a dry-run plan by default (what it adds/overwrites, zip-slip and symlink-escape refused,
  JSON/SQLite payloads validated before any write), only adds/overwrites, and asks the user to restart afterwards
  rather than hot-reloading preferences/profiles. Backups already in the workspace are never nested.

- [x] **Reverse function search** (`v0.48.57-function-search`, issue #185) — a **Find function** field at the top
  of the editing column (By Channel/Deck/Controller) answers "which control triggers function X?". Matching lives
  in the Qt-free `djmidi/function_search.py`: one result per (tag, userio event, deck, slot), Serato's 10x
  duplicates collapsed into distinct triggers; tokenized, case-insensitive match over the tag with underscores as
  spaces, `deck N`/`slot N` pinning the ids, `click`/`output` filtering, ranked exact word > prefix > substring,
  click before output. Selecting a result selects its first control in the current tab (the exact deck/slot row
  on By Deck) and outlines every bound control on the three layouts. The edit panel now scrolls inside that
  column (it needs ~850 px and was overlapping itself at 1100x700, checked on an offscreen `MainWindow.grab()`).
- [x] **Duplicate track detection** (`v0.48.56-library-duplicates`, issue #184) — Qt-free
  `library/duplicates.py`: a *metadata* tier (normalized artist + title: NFKD/accents, casefold, `feat.`
  credits and `(Original Mix)`-style suffixes dropped, every other version marker kept, punctuation squashed;
  no artist or title → never grouped) and an *exact* tier (same size → 64 KB prefix hash → full chunked
  `blake2b`, a generator yielding per chunk). Music Library's `Find duplicates…` runs it on the tab's `QTimer`
  job slicer and opens a read-only `DuplicatesDialog` (path/format/size, bitrate read lazily on expand, Reveal in
  Finder). First slice deliberately read-only (no Trash/delete); duration comparison deferred (not in the tag
  cache).
- [x] **Sync on plug-in** (`v0.48.55-sync-on-plug-in`, issue #183) — output ports are listed every 2 s in the
  real app; when a port appears that a stored sync set resolves to, that set is sent once. Never re-sent while it
  stays connected, sent again after unplug/replug; the launch Sync seeds the Qt-free `PlugInSyncTracker` so nothing
  is sent twice. New `auto_sync_on_plug_in` preference (default on) next to "Sync controllers at launch".
- [x] **Printable mapping cheat sheet** (`v0.48.54-mapping-cheat-sheet`, issue #182) — `File → Export ▸ Cheat Sheet
  (PDF)...`: per chosen controller, the clean photo with each mapped pad/button's function written on it (resolved
  like the emulator's dry run, but listing every deck layer and the SHIFT layer), one page per pad bank in use, and
  a section / control / function table for controllers without `CONTROL_GEOMETRY` or controls with no marker.
  Qt-free core `gui/cheat_sheet.py`, `QPdfWriter` renderer `gui/cheat_sheet_pdf.py`. The controllers are ticked in
  a dialog (pre-ticked: connected + shown in Controller Images) because a mapping alone can't say which controller
  it targets — the real fixture's 64 triggers resolve on four Pioneer models.
- [x] **Record button + Sync at launch** (`v0.48.53-controller-sync-record`) — requested by the maintainer ("un
  bouton 'record' pour sauvegarder le setup et le jouer automatiquement"; placement and trigger chosen by them):
  a checkable `● Rec` beside `⟳ Sync` listens to every MIDI input and, on `■ Stop`, saves one sync set per port
  that sent a note/CC (`controller_sync.sync_sets_from_recording`; controller named by `catalog.detect_controller`,
  else the port name; one confirmation lists every set it would replace). `PluginPreferences.auto_sync_on_startup`
  (default on, Preferences → General) sends the stored sets once, 1.5 s after launch — real app only, silent
  without sets.

- [x] **Confirm all suggestions** (`v0.48.52-library-confirm-all-suggestions`) — requested by the maintainer: the
  Music Library's Track panel gains `Confirm all suggestions (N)`, which records every visible track's genre as an
  alias of its suggested (fuzzy) category in one go — listing the genre → category pairs and asking first, one
  table reload at the end. Scoped to the filtered rows so a user can review a subset; the count follows the filters.
- [x] **Dashboard files column + generic mode buttons** (`v0.48.51-dashboard-files-and-mode-buttons`) — maintainer
  feedback: "Your files" now sits first on the Known controllers / MIDI tools row (its actions in a 2×2 grid), and
  Controller Setup's MIDI Output no longer always shows eight hard-coded DDJ-XP2 pad-mode buttons — a leftover from
  the project's start: the "Mode buttons" column lists the draft's own rows whose section contains MODE, rebuilt
  on every row change, sent on their own channel; a hint shows when there are none.
- [x] **File management, phase 3: visible workspace + reopen at launch** (`v0.48.50-workspace-folder`,
  issue #175) — `Documents/DJ MIDI Studio` (`user_paths.ensure_workspace`, with a README) holds `Controllers`,
  `Sync`, `Drafts`, `Logs` and `Exports`; Controller Setup drafts, Live Monitor logs and Music Library exports
  default there, and Preferences shows the folder with `Open folder`. Sync sets are now one JSON file per
  controller in `Sync` (`sync_store.py`): adopted from `preferences.json` once at launch, then mirrored on every
  preferences save. Requested in the same session: the app **reopens the last mapping** with its software,
  skipping the detection prompt (`_load_mapping_from_path(..., software_id=)`), and hands the last saved/opened
  Controller Setup draft to that tab — new `reopen_last_files` preference, on by default.
- [x] **File management, phase 2: install a controller profile** (`v0.48.49-install-controller-profiles`,
  issue #175) — Controller Setup's `Apply now (this session)` became **Install**: the draft is saved as a JSON
  profile (the existing `catalog/profile.py` format, new `profile_document` / `save_controller_profile`) in
  `Documents/DJ MIDI Studio/Controllers` (`djmidi/user_paths.py`, `DJMIDI_WORKSPACE` override, fresh per test)
  with a copy of its picture, registered as `user.<slug>`, and `load_user_profiles` reloads every installed
  file at launch — a built-in name is skipped, never replaced. Re-installing your own profile under the same
  name asks first. `.py` generation is relabelled for developers; `File → Controller Profile` gains
  `Install Profile` and `Show Installed Profiles`.
- [x] **File management, phase 1: File menu by object + "Your files"** (`v0.48.48-file-menu-by-object`,
  issue #175) — the File menu now groups the mapping (`Open Mapping…`, `Open Recent Mapping`, `Save Mapping`,
  `Save Mapping As…`, `Restore Previous Version…`, `Show Mapping in Finder`), the controller profile (new /
  open / save draft, learn triggers) and `Import ▸` / `Export ▸` (Music Library crates/NML/Rekordbox,
  Live Monitor log), each entry switching to its tab. Mapping dialogs start in the last folder or the DJ
  software's mapping folder (`file_locations.py`, Qt-free); recent mappings persist in QSettings. Restore
  now uses the `.bak` every save keeps, so it works in a later session too. The Dashboard gets a "Your
  files" card (mapping + folder, previous version, recents, sync sets, one action each), and Controller
  Setup's `Import` is renamed `Learn triggers from a mapping…`.
- [x] **CMD LC-1 artwork and real layout** (`v0.48.47-cmd-lc-1-images`) — the maintainer added the CMD LC-1's
  photo and MIDI picture (a stray heading fragment beside the device was blanked), normalized with
  `scripts/process_controller_images.py`, attached as its `reference_image`, and its 52 buttons measured on
  the processed photo (every button is lit: 13 rows of 4 saturated outlines). Checked in the Controller
  Emulator. The small sources (448 and 434 px) are enlarged to 2000 px, so they're a bit soft.
- [x] **Controller images normalized** (`v0.48.46-controller-images-cleanup`) — requested by the maintainer:
  all 28 bundled pictures processed by the new `scripts/process_controller_images.py`. Photos get a
  transparent background (only outside the filled device silhouette, so the Numark line drawing keeps its
  white inside), MIDI pictures stay on white (their dark titles/callouts were unreadable when made
  transparent), and both are cropped (1 % margin) and resized to 2000 px wide with Lanczos — the
  maintainer's chosen size, so the small sources (CMD Micro, nanoPAD2, Pro 3…) are enlarged and a bit
  soft. Every `CONTROL_GEOMETRY` entry of the 9 measured controllers (367) was remapped from its crop
  box and checked on screen with the overlay on. The repo script reproduces the committed images pixel
  for pixel.
- [x] **Controller / MIDI / Layout display layers** (`v0.48.45-controller-view-layers`) — requested by the
  maintainer: every controller view (Controller Images, the By… drawings, every Controller Emulator) now
  shows the same three layer checkboxes from `gui/layer_toggles.py` instead of its own `MIDI info` /
  `Show real layout` / `Controller photo` boxes. Rule chosen by the maintainer: one photo at a time
  (Controller and MIDI exclude each other, both may be off) and Layout greyed out while MIDI shows, since
  the markers were measured on the Controller photo and the MIDI pictures are other crops — so photo
  only, layout only (new), photo + layout, or MIDI alone. Ticked state persists across controller
  switches; a ticked MIDI on a controller without one falls back to the photo. Photo layers are offered
  in the By… views and emulator only for controllers with a measured layout. The old checkbox
  attributes stay as aliases of the new boxes.
- [x] **Contextual `?` help everywhere** (`v0.48.44-contextual-help`) — requested by the maintainer. A
  shared `gui/help_button.py` (compact `?` button → short rich-text explanation + `Open full guide` to
  the bundled `docs/enduser/features/` page) and `gui/help_texts.py` (all 17 texts in one place,
  summarizing the feature pages). Placed on the Dashboard (overview, MIDI tools), Controller Images,
  the By Channel/Deck/Controller layouts, the edit panel, every Music Library area (folders, filters,
  Track, Categories, Playlists), Live Monitor, MIDI Routing, MIDI Clock, Metronome and every Controller
  Emulator; Controller Setup's existing help buttons now use the same component. A test asserts every
  tab and tool window has one and every linked guide is bundled; the macOS clipping audit is clean.
- [x] **No more freeze after a bulk tag write** (`v0.48.43-library-post-write-freeze`) — reported by the
  maintainer after v0.48.42: once both progress windows closed, the app stayed unresponsive long enough
  to look crashed. Cause: re-selecting the rewritten tracks one `select()` call per row, each one
  emitting `selectionChanged` and refreshing the Track panel (500 of 2,000 tracks: 1.6 s; minutes on
  real selections). Now one `QItemSelection` of merged contiguous ranges (0.02 s; 5,000 of 20,000:
  0.13 s). The read-back progress window also stays up through the table reload ("Refreshing the
  table…", ~1 s per 20,000 tracks), and a single-track write shows the wait cursor during its reload.
- [x] **Progress for bulk tag writes** (`v0.48.42-library-tag-write-progress`) — requested by the
  maintainer: `Write tags to selection…` on thousands of files ran inside one blocking `QUndoStack.push`
  with only a wait cursor. `WriteTracksMetadataCommand` now takes a `progress_factory(label, total)`
  called afresh for every redo/undo pass; its per-file callback returning False stops the pass
  (`cancelled`), keeping what's written, which is exactly what undo restores. The Music Library shows a
  `QProgressDialog` (window-modal, appears after 400 ms) for writing, restoring and the non-cancellable
  re-read of the written files' tags.
- [x] **nanoPAD2 real layout + scenes as pad modes** (`v0.48.41-geometry-nanopad2`, issue #13) — the
  catalog now models the 4 scenes like a Pioneer pad grid's pad modes: a 16-pad `pad_lookup` (pads 1–8
  top row, 9–16 bottom) named `Pad N (SCENE S)`, replacing 64 static `Scene S Top/Bottom Pad C` entries,
  so layouts, the emulator and live flashes group the scenes onto the same physical pad. 16 geometry
  markers measured from the unlit pads' thin black outlines on luminance profiles (exact pixel bounds),
  checked in the running app's Controller Emulator.
- [x] **CMD Studio 4a real layout** (`v0.48.40-geometry-cmd-studio-4a`, issue #13) — `CONTROL_GEOMETRY`
  for all 67 buttons, same pixel-outline measurement as the CMD Micro. Each side's catalog names cover
  both deck layers, so one marker per button resolves either layer; the right LOOP arrows are placed by
  their printed arrow (catalog notes 55 `>` / 56 `<`). Checked in the running app's Controller Emulator.
- [x] **CMD Micro real layout** (`v0.48.39-geometry-cmd-micro`, issue #13) — `CONTROL_GEOMETRY` for all
  20 CMD Micro buttons, measured on its flat render by detecting each lit button outline as a connected
  component of saturated pixels (pixel bounds, not eyeballed), keyed by the catalog names so live hits
  resolve on both decks. Verified by screenshotting Controller Images ("Show real layout") and a
  Controller Emulator in the running app. First of the hardware-captured controllers to get geometry.
- [x] **macOS glyph buttons no longer cut off** (`v0.48.38-macos-glyph-buttons`, issue #19) — first
  clipping audit run on the real macOS `cocoa` platform (every tab and tool dock at 1280×820 down to
  700×500, widget minimums vs geometry) instead of offscreen Linux renders. Nothing lay outside the
  window, but three glyph-only buttons rendered cut: the `⚙` Preferences corner button, the live-send
  `⟳` refresh, and the dock title-bar Window button, which also showed the Qt logo (macOS's
  `SP_TitleBarMenuButton`). A `compact` property drops the theme padding and menu arrow for them; the
  Window button became a `☰` glyph. Regression test fails on the pre-fix source.
- [x] **Behringer CMD Studio 4a profile** (`v0.48.37-catalog-cmd-studio-4a`) —
  `catalog/behringer_cmd_studio_4a.py`, 106 buttons captured on the maintainer's unit in all four deck
  layers by dictated presses. A deck layer only changes the channel (left A/C = 1/3, right B/D = 2/4),
  so each side's 30 buttons are one entry per label with two channels; the deck-select buttons send on
  their own layer only, BROWSE `<`/`>`/ENTER always on channel 1. Right LOOP arrows are reversed vs the
  left (55 `>`, 56 `<`), re-checked alone on the unit. Every note of the real Traktor export's
  `S4A_MAPPING` device resolves to exactly one captured button.
- [x] **Behringer CMD Micro profile** (`v0.48.36-catalog-cmd-micro`) — `catalog/behringer_cmd_micro.py`,
  20 buttons on channel 1, captured on the maintainer's unit by dictating presses one at a time (a
  first self-paced pass skipped and swapped buttons; re-asking each button alone fixed it). The decks
  aren't mirrored (deck B `1`/`2`/LOAD = 34/36/37, note 35 unused), confirmed by the real Traktor
  export's `CMD MICRO Mixer` device, which also maps notes 1–2 that no button sent — left out.
- [x] **Korg nanoPAD2 profile** (`v0.48.35-catalog-korg-nanopad2`) — `catalog/korg_nanopad2.py`,
  captured on the maintainer's unit in all four scenes (the scene change shows up as Korg's documented
  Scene Change SysEx, which split the capture). All four scenes send on channel 1 with disjoint notes
  (scene bases 0/4/48/52; per row two runs of four notes 24 apart), so one profile covers them all:
  64 pads, sections `SCENE 1`–`SCENE 4`. The HOLD/GATE ARP/TOUCH SCALE/KEY/RANGE/SCALE/TAP buttons
  were pressed too and send nothing. A Korg editor screenshot showing notes 36–51 (also what the
  Traktor export maps) doesn't match the unit; it's bundled as the "MIDI info" image at the
  maintainer's request, documented as showing pad positions, not this unit's notes.
  Captured by dictating presses one at a time against a background `mido` recorder — see the
  CMD LC-1 entry for the earlier, self-labelled loop.
- [x] **Controller assets grouped by vendor** (`v0.48.34-controllers-by-vendor`) — every
  bundled controller folder moved from `controllers/<slug>/` to
  `controllers/hardware/<vendor>/<Model>/` (e.g. `hardware/pioneer/DDJ-XP2/`), following the
  maintainer's own `hardware/behringer/CMD-micro/` layout; every `reference_image`, local document
  path, test and docstring updated, docs screenshot file names unchanged. Also archives the
  CMD Micro and CMD Studio 4a artwork and vendor PDFs ahead of their hardware-captured profiles.
  Older entries below still name the pre-reorg paths, kept as a historical record.
- [x] **Controller Setup imports Traktor `.tsi` mappings**
  (`v0.48.33-controller-setup-tsi-import`) — step 1 of the guided-capture
  recipe for the next no-docs candidates (CMD Studio 4a, nanoPAD2), whose only
  real material is a Traktor export. `controller_setup.read_mapping_file`
  picks the Serato or Traktor parser by suffix; `tsi_device_labels` names each
  Traktor device with bindings (comment or name, plus its input port). A
  `.tsi` holding several devices asks which one to import, because the
  maintainer's "CMD Studio 4a" export also carries a CMD Micro and a nanoPAD2
  device — importing everything would merge three controllers' triggers.
  Rows are tagged `tsi-import` with the Traktor device as their Device. The
  default-file preference accepts `.tsi` too (every device). Findings from the
  exports, to confirm on hardware: nanoPAD2 scene = 16 contiguous notes 36-51
  on channel 1; CMD Studio 4a (`S4A_MAPPING`) repeats one note/CC layout on
  channels 1-4 (one per deck, with gaps in the numbering), plus a pitch bend
  per channel.
- [x] **Music Library filters** (`v0.48.32-library-filters`) — requested by
  the maintainer: Genre, Key, Camelot (with `+ compatible`, reusing
  `playlist.is_camelot_compatible`) and an inclusive BPM `min`–`max` range
  under the search box, combined with the existing text/category filters in
  `LibraryFilterProxy` (AND), plus `Reset filters`. Genre/Key lists are
  rebuilt from the library on every reload, keeping the current choice;
  combos are sized from a few characters so a long genre can't widen the
  table panel (issue #19's squeeze test caught exactly that, and the
  filters needed two rows to fit at 700 px).
- [x] **Documentation reorganized by audience** (`v0.48.31-docs-reorganization`)
  — requested by the maintainer: `docs/enduser/` (feature showcase + one page
  per feature: Controller Setup, Controller Sync, Live Monitor, Music Library,
  Controller Emulator, mapping editor, Traktor mappings, Controller Images,
  MIDI Routing/Clock/Metronome, workspace) and `docs/developer/` (services
  overview, `setup/`, `design/`, `cicd/`, `agent/`); root `README.md` now
  leads with the four highlight features. One page template (breadcrumb,
  TOC, Related / In this section) enforced with every link and anchor by
  `tests/test_docs.py`. Stale content fixed along the way (`Settings` menu →
  ⚙ button, jog/LED live feedback, controller lists, REV5/800 status,
  Traktor `.tsi` instead of NML, architecture modules). Real bug found:
  `docs/` was never bundled into release builds, so the `Help` menu's
  documentation entries were all broken in packaged apps — now bundled.
  Screenshots regenerated (with default preferences instead of the
  capturing machine's), plus two new ones: the bulk tag dialog and
  Preferences → Controller sync.
- [x] **Controller Setup: start from a catalog controller + default file**
  (`v0.48.30-controller-setup-start-from`) — requested by the maintainer
  while building the CMD LC-1 profile ("on ne peut pas importer directement
  la logique de mapping en sélectionnant le type de contrôleur ?").
  `Start from controller…` fills the draft from any registered controller
  via the new Qt-free `codegen.definition_entries` (static entries + every
  pad-bank variant, enumerated over pad_lookup's bounded domain like
  `layout.reverse_lookup`) under `"<name> (copy)"`, since Apply hard-blocks
  reusing a built-in's name. `PluginPreferences.controller_setup_default_file`
  (Preferences → General) names a session JSON or Serato XML that the tab
  loads the first time it's shown, if the draft is empty; failures only log.
- [x] **Behringer CMD LC-1 catalog module** (`v0.48.29-catalog-cmd-lc1`) —
  the first controller built from a hardware capture rather than a vendor
  PDF (none exists). The maintainer plugged the unit in and read triggers off
  Controller Setup's live learning; `catalog/behringer_cmd_lc_1.py` covers all
  52 buttons on channel 8 as static entries (NUMBER 1-8 = notes 16-23, a 4x8
  GRID = 32-63, MUTE/SOLO/RECORD = 64-75; 24-31 unused) and
  `tests/test_catalog_cmd_lc1.py` checks every one of the 30 triggers in the
  real Serato export (`data/serato/cmd-lc1.xml.zip`) resolves to exactly one
  named control. The 8 encoders (CC 16+, no push switch) are out of catalog
  scope. Side finding: that export repeats each trigger **9** times, not 10
  like the XDJ-XZ/DDJ-XP2 file, so the duplication count is not a Serato
  constant (still load-bearing, still not deduplicated). LED feedback
  checked on the unit (a Note On on the button's own note lights it). Not
  yet done: a reference image / geometry for Controller Images.
- [x] **Write tags to the whole selection** (`v0.48.28-library-bulk-tag-write`)
  — requested by the maintainer: the Music Library Track panel's new
  `Write tags to selection…` opens a dialog listing every managed tag
  (pre-filled from the Track panel, pre-checked for the fields just edited)
  and writes only the checked ones to every selected, present track.
  `commands.WriteTracksMetadataCommand` makes the batch one undo step, skips
  tracks already holding the value, keeps going past a file that fails
  (reported at the end; dropped from undo), and marks itself obsolete when
  nothing was written. Writes stay synchronous behind a wait cursor —
  fine for a few hundred files; a very large batch would want the tab's
  `QTimer` job slicing.
- [x] **Export a playlist as a Traktor `.nml`**
  (`v0.48.27-traktor-playlist-export`) — the Music Library tab's new
  `Export as Traktor playlist…` writes a standalone single-playlist `.nml`
  (Traktor → `Import Playlist`) at a user-chosen path, never into
  `collection.nml`. Structure copied from Traktor Pro 4's own single-playlist
  files (`History/*.nml`, read-only); path encoding is the inverse of the
  import side (`traktor_location`, boot volume = the `/Volumes` symlink to
  `/`). Re-exporting every real playlist of the maintainer's collection
  reproduced 219/219 track keys byte-identically; an actual import inside
  Traktor remains to be confirmed by the maintainer.
- [x] **One-click controller Sync** (`v0.48.26-controller-sync`) — a
  `⟳ Sync` button in the menu bar (beside the Preferences gear) and a
  `Sync controllers` button in Live Monitor send each connected controller
  its recorded initialization set. Sets are recorded in Controller Setup
  (`Save as controller sync set`, one per controller name, replacing asks
  first) and stored in Preferences, whose new `Controller sync` tab lists
  them, picks each set's output port (or automatic name matching) and
  removes them. Qt-free core in `controller_sync.py`; a disconnected
  controller or failing port is reported in the status bar without stopping
  the others.
- [x] **Independent MIDI Clock tool** — move Clock configuration and diagnostics
  into a closable/floating dock while retaining shared routing safety and
  `Ableton Link (DJ MIDI Studio)` support. Commit `4e85483`, follow-up fixes
  `ea00a64`, `9fb8a7c`, and `f35fe3d`; milestone tag `v0.46.1-midi-clock-tool`.
- [x] **DJ performance visual language** — apply the dark theme across the
  application, style mapping trees/layouts, and preserve generic fallbacks.
  Commits `cd2bc72` and `454242c`; milestone tag
  `v0.46.2-dj-performance-theme`.
- [x] **Responsive controller workspace** — improve dashboard/controller setup
  composition, center pad layouts, keep MIDI output readable, and allow
  narrower windows. Commits `5c27d90` and `aed5aa9`; milestone tag
  `v0.46.3-responsive-workspace`.
- [x] **Helpful Notes onboarding** — provide a startup popup with persistent or
  session-only dismissal and a View-menu reopen action. Commit `2fdffc`;
  milestone tag `v0.46.4-helpful-notes`.
- [x] **Visual documentation refresh** — regenerate canonical dashboard,
  mapping, MIDI tool, docked, and floating screenshots from the offline fixture.
  Commit `fc9192f`; milestone tag `v0.46.5-visual-docs`.
- [x] **Evolution documentation** — record the architecture, user workflows,
  validation boundaries, screenshots, and chapter-to-commit mapping in
  [Recent Evolution Chapters](docs/development/evolution.md).
- [x] **Diagnostic logging overhaul** — apply the Preferences log level live,
  instrument Ableton Link, MIDI routing/Clock/router, MIDI I/O, safe-update,
  XML parse/export, validation, and the controller/software plugin
  registries with INFO/DEBUG/WARNING/ERROR logging, escalate sustained Clock
  inactivity to an ERROR log, and fix the Controller Setup Capture port list
  height and the MIDI Tools dock Float menu state after closing a floating
  window. Commits `aade77d` and `1a35c6e`; milestone tag
  `v0.47.1-diagnostics-logging`.
- [x] **Custom log path preference and Controller Setup UI fixes** — add a
  persisted log file path preference (with Browse… dialog) that a CLI
  `--log-file` flag still overrides, preserve the active log file when
  Preferences are saved without a custom path, restore visible text labels
  on Controller Setup's icon buttons, and remove hardcoded light-theme
  colors that fought the dark theme. Commit `4b64acf`; milestone tag
  `v0.47.2-log-path-and-setup-ui-fixes`.
- [x] **Controller Setup panel density and View menu flattening** — give
  Session/Capture/Import/Apply-Export compact icon-only title-bar actions,
  split Message and playback controls into a readable two-column layout,
  widen the PAD 1–8 buttons back to legible size, make the Capture
  status indicator a distinct badge, and flatten the View menu's MIDI
  Tools submenu (dropping the per-dock Float actions in favor of each
  dock's native float button) into top-level toggles. Commit `f9afe85`;
  milestone tag `v0.47.3-controller-setup-density`.
- [x] **On-demand help popups, minimal Session width, visible Dock/Undock,
  and a revived Metronome dock** — collapse Capture/Import/Apply-Export's
  always-visible description labels into a title-bar "?" button that
  pops the same text up on click, cap the Session panel to its icon
  column's minimum width instead of an equal grid share, replace each
  tool dock's tiny native float button with an explicit "Undock"/"Dock"
  title-bar button, and pull the loop-oriented Controller Setup session
  player back out of MIDI Routing's "Controller Setup playback" panel
  (merged there in `d1e1f1d`) into its own View-menu "Metronome" dock.
  Commit `8a43e12`; milestone tag `v0.47.4-help-popups-metronome-dock`.
- [x] **3-column Message and playback controls, fixed panel row height** —
  arrange Send message/Playback/Pad modes as three side-by-side columns
  instead of two columns plus a separate pad row, and fix the
  Session/Capture/Import/Apply-Export row rendering ~100px taller than
  any panel needed (QListWidget's `sizeHint()` ignores `setMinimumHeight`
  and was inflating the whole shared grid row; `setMaximumHeight` on the
  Capture port list pins it). Commit `959c768`; milestone tag
  `v0.47.5-three-column-output-compact-row`.
- [x] **Dashboard Metronome shortcut and optional per-route MIDI transforms** —
  add "Open Metronome" to the Dashboard's MIDI tools alongside the View
  menu entry, and let a MIDI Routing route carry an optional
  `MidiValueTransform` (channel override, note/CC offset, invert value)
  applied after filtering and before forwarding, edited via a new "Edit
  transform…" dialog and summarized in the routes table. Deliberately
  scoped down from general MIDI-translator tools (e.g. Bome MIDI
  Translator): value remaps only, no scripting/conditionals/non-MIDI
  triggers/message-type conversion. Commit `87decab`; milestone tag
  `v0.47.6-metronome-shortcut-route-transforms`.
- [x] **Taller Dock/Undock buttons and persisted MIDI Routing/Clock/Metronome
  view state** — grow each tool dock's title-bar `Dock`/`Undock` and close
  buttons from 22px to 28px so the label isn't cramped, and add
  `save_state()`/`restore_state()` on `MidiRoutingView` and `MetronomeView`,
  wired into `MainWindow`'s existing window geometry/state persistence.
  Previously only the window/dock arrangement was saved: routes, Clock mirror
  configuration (source/destination ports, Ableton Link followers, `Enable
  Clock mirror policy`, `Create virtual input for Serato Clock`), and
  Metronome's output port/value/Hz lived in memory only and reset on every
  restart. Commit `70dad89`; milestone tag
  `v0.47.7-dock-buttons-and-view-state-persistence`.
- [x] **Bulk Section/Name assignment in Controller Setup** — add `Set section
  for selected rows…` and `Set name for selected rows…` row-buttons so a whole
  pad grid can be labelled in one step instead of one row at a time. The Name
  action offers auto-numbering (`PAD 1`, `PAD 2`, …) across the selection.
  Both go through one `_apply_bulk_edit` helper that resyncs the table, marks
  the draft dirty, restores the selection, and re-runs `find_trigger_conflicts`
  so a colliding bulk edit is flagged immediately. Resolves
  [#15](https://github.com/guillain/DJ-MIDI-Studio/issues/15); milestone tag
  `v0.47.8-bulk-section-name`.
- [x] **Adaptive default window size** — replace the fixed first-run
  `resize(1100, 700)` with `_default_window_size()`, derived from
  `screen().availableGeometry()` (preferred `1280x820`, scaled down to fit
  smaller displays, never below `1100x720`), and center the window on first
  launch when there is no saved geometry to restore. The tiny absolute
  minimum size from `v0.47.7` is kept so the window can still be dragged
  narrower than the controller-selector content. Partially addresses
  [#19](https://github.com/guillain/DJ-MIDI-Studio/issues/19) (the "default
  size" half); a per-panel scroll-wrap pass waits on the reporter's
  screenshot. Milestone tag `v0.47.9-adaptive-window-size`.
- [x] **"Show all controllers" escape hatch and Preferences bulk toggles** —
  the mapping tabs, Dashboard, and Controller Images selector already honoured
  the per-controller Preferences enablement (`catalog.set_enabled_plugin_ids`,
  `CONTROLLER_NAMES` computed from `active_controller_names()`); add the parts
  [#18](https://github.com/guillain/DJ-MIDI-Studio/issues/18) still asked for:
  a persisted `View -> Show all controllers` toggle that bypasses the filter
  without discarding the checkboxes, `Enable all` / `Disable all controllers`
  buttons plus a hint in the Preferences dialog, and an autouse test fixture
  that resets the global enablement filter (and a stray frozen
  `catalog.CONTROLLER_NAMES`) between tests. Milestone tag
  `v0.47.10-enabled-controllers`.
- [x] **User-attached controller reference image** — `Attach reference
  image…` in Controller Setup's Import panel picks a local PNG/JPG and stores
  its absolute path in `self._reference_image`, persisted in the session JSON
  (`reference_image` key), threaded through `codegen.build_definition` and
  `generate_module_source` (basename only, so a bundled
  `assets/controllers/<basename>` resolves), and rendered by the Controller
  Images tab after `Apply now`. `controller_image_view._resolve_image_path`
  now accepts an absolute path as well as a bare bundled filename. Images are
  never copied into the repo — the export dialog points at
  `assets/controllers/` and flags the licensing responsibility. Resolves
  [#16](https://github.com/guillain/DJ-MIDI-Studio/issues/16); milestone tag
  `v0.47.11-reference-image`.
- [x] **Community catalog submission (minimal)** — `Submit to community
  catalog…` in Controller Setup's Apply / Export panel. `catalog/community.py`
  (Qt-free, tested) builds a versioned `controller-submission/1` JSON payload
  from the draft's `ControllerDefinition` plus optional contributor metadata
  (small dialog), then `submission_issue_url()` produces a pre-filled
  `github.com/<repo>/issues/new` link — payload inlined in the querystring
  when it fits under ~6 kB, otherwise a paste placeholder with the JSON put on
  the clipboard. The handler validates first (same gate as Apply/Export),
  always copies the JSON, opens the browser, and warns if it can't be opened.
  Reference images are deliberately excluded from the payload. Resolves
  [#17](https://github.com/guillain/DJ-MIDI-Studio/issues/17) (the minimal,
  no-backend option); milestone tag `v0.47.12-controller-submission`.
- [x] **Consistent Controller Setup panels and a context-aware edit column** —
  route the Session, Import, and Apply/Export panels through one shared
  `_icon_button_grid` helper so all three place their icon actions in a
  compact body grid (Import/Apply-Export previously crammed them into the
  panel title bar); only Capture keeps its buttons in the header and grows
  with the window. Hide the central edit/validation column
  (`MainWindow._right_splitter`) unless the active tab is By Channel / By
  Deck / By Controller, and drop EditPanel's "select a node…" prompt once an
  edit form is shown. Milestone tag `v0.47.13-setup-panels-and-edit-column`.
- [x] **Selectable Light / Dark / System theme** — one QSS template with two
  colour palettes plus a "follow the OS" mode, chosen in `Settings ->
  Preferences` (`theme` = `system` | `light` | `dark`, persisted). Applied on
  save and at startup, and re-applied live when the OS flips light/dark while
  in `system` mode. `apply_theme` also drives Qt's colour scheme
  (`setColorScheme` / `unsetColorScheme`) so native controls and `QStyle`
  standard icons match, and the dark theme's buttons got a lighter fill and a
  higher-contrast border so icon-only buttons stand out. A few MIDI-tool /
  Controller Setup panels still carry hard-coded dark inline styles that a
  follow-up will tokenise; the controller schematic canvas stays dark by
  design. Milestone tag `v0.47.14-theme-selector`.
  **Follow-up started in `v0.47.74-theme-live-mapping-trees`**: found while
  actually switching to Light and looking, rather than assuming the one
  flagged-but-unverified sentence above was the whole story -- it wasn't.
  Every By Channel/Deck/Controller mapping tree turned out to build its own
  `QTreeView` styling from a *literal hardcoded copy* of the dark palette's
  hex values (`_style_mapping_tree`), not just "a few panels" -- so Light
  theme left all three tree tabs' trees stuck dark, the single most-used
  surface in the app. Worse, this wasn't only a look-wrong bug: even a
  properly tokenised widget would still show whatever mode was active at
  its *construction* time only, because nothing told already-built widgets
  to rebuild when the user picked a different theme in Preferences later in
  the same session -- switching Dark -> Light live would leave every
  already-open tree, dock, and panel showing the old colors until restart.
  Fixed the second problem generally: `theme.py` now tracks the resolved
  mode (`current_mode()`), exposes it as a plain token dict any widget can
  substitute its own scoped QSS from (`colors()`), and emits a
  `signals.themeChanged` Qt signal on every `apply_theme()` call a widget
  can reconnect to and rebuild live. Fixed the first problem for the tree
  case: `theme.mapping_tree_stylesheet()` builds `_style_mapping_tree`'s QSS
  from `colors()` instead of a frozen string, and each tree reconnects to
  `themeChanged` to restyle itself immediately on a live switch (verified:
  Light after a live switch actually renders white/light trees, Dark still
  renders pixel-identical to before this fix). One real trap along the way:
  a tree can be destroyed out from under a still-connected `themeChanged`
  closure (reloading a mapping replaces the whole column splitter --
  `splitter_utils.replace_splitter` -> `deleteLater()` -- without
  disconnecting anything, and a plain closure isn't a bound QObject method
  PySide auto-disconnects the way it would a `view.some_method` slot) --
  reproduced by reloading, then switching theme, which crashed on a
  `RuntimeError` from the deleted `QTreeView`; fixed by having the restyle
  closure swallow that specific `RuntimeError` (nothing left to restyle) instead of
  trying to track disconnection by hand, which turned out to fight PySide's
  own (bound-method-only) auto-disconnection and raise a different
  `RuntimeError` of its own. Still hardcoded and dark regardless of theme,
  confirmed by screenshot sweep: **MIDI Routing** (`_apply_dj_style`, also
  reparented onto the **MIDI Clock** panel), **Controller Setup**'s Draft
  toolbar and "MIDI input" panel, and **Live send**'s off-state pill --
  each is its own follow-up.
  **MIDI Routing/Clock fixed in `v0.47.75-theme-live-midi-tools`**:
  `theme.midi_tools_stylesheet()` replaces `_apply_dj_style`'s hardcoded QSS
  the same way `mapping_tree_stylesheet()` did for the trees (two new
  semantic tokens for the one pairing with no existing equivalent --
  `table_selected_bg`, and `clock_accent`/`clock_accent_border` for the
  Clock action button's distinct teal, since it isn't `accent`/`accent2`),
  reconnected to `themeChanged` the simple way this time: a persistent
  singleton view (unlike a per-reload tree) has no stale-QObject risk to
  guard against, so a plain bound-method connection is enough. `MidiClockView`
  (the dock `_clock_panel` is reparented into) had the same bug on its own
  one-line background QSS, fixed the same way. Two more spots turned out to
  be the *same* live-switch gap wearing a different hat: `_clock_status`'s
  idle/unconfigured/waiting states aren't covered by the 10ms routing-poll
  timer that otherwise keeps it current, since that timer only runs once
  routing has actually *started* -- reconnecting `_refresh_clock_status`
  itself to `themeChanged` (rather than writing a narrow one-state special
  case, tried first and then discarded once it was clear the other static
  states had the identical gap) fixes every status at once, semantic
  color preserved, only the `header_bg` token refreshed. And `clock_intro`'s
  muted hint-text color is a per-widget inline override that the
  `#midiToolsSurface QLabel` cascade in `_apply_dj_style`'s stylesheet can't
  reach, so it gets its own explicit line there too. New `hint_text` token
  (a muted "subtitle" shade distinct from `label_text`, matching a
  convention already reused hardcoded across several other panels) added
  for this and future follow-ups. Verified: a live switch actually renders
  both docks light, live; dark stays pixel-identical to before this fix.
  Remaining: **Controller Setup**'s Draft toolbar and "MIDI input" panel,
  and **Live send**'s off-state pill.
  **Controller Setup fixed in `v0.47.76-theme-live-controller-setup`**: its
  "Draft"/"MIDI input" panel frames (a QGroupBox-styled `QFrame` with no
  native title row, since `QGroupBox` can't host header buttons), their
  titles, the muted hint labels, the toolbar group captions, and the
  learn-status pill all had the same hardcoded-dark-snapshot bug. Kept the
  QSS Templates local to `controller_setup.py` this time rather than adding
  more to `theme.py`: each is a single-rule snippet specific to one element
  here, unlike `mapping_tree_stylesheet()`/`midi_tools_stylesheet()`'s
  shared multi-selector blocks. `_toolbar_row`/`_column_label` had to become
  instance methods (were a classmethod/staticmethod) so they could register
  each label they create for the live restyle -- the one existing test that
  called `_toolbar_row` as an unbound class call was updated to construct a
  real instance. Verified: a live switch renders both panels light; dark
  stays pixel-identical to before this fix. Remaining: **Live send**'s
  off-state pill.
  **Live send fixed in `v0.47.77-theme-live-live-send`, closing out this
  chantier**: the "off" toggle pill (`LiveSendControl._apply_toggle_style`)
  had the same hardcoded-dark-snapshot bug; the "on" pill's vivid red is
  deliberately theme-invariant (a hardware-LED-style warning, like
  `theme.py`'s own `accent` pink being the same hex in both palettes) and
  was left alone. This instance is embedded in both persistent views
  (`ControllerLayoutView`, `ControllerImageView` -- live for the app's
  session) and dynamic ones (`ControllerEmulatorView`, destroyed by
  `_close_emulator_instance` on dock close), so it needed the same
  stale-QObject guard as the mapping trees despite being a plain
  bound-method `themeChanged` connection -- reproduced and fixed the same
  way (a `RuntimeError` guard in the restyle method), confirmed with a
  dedicated regression test this time rather than only a one-off manual
  script. With this, every custom-styled panel the original `v0.47.14`
  theme-selector docstring flagged (plus the ones only actually switching
  to Light and looking found) is theme-aware and updates live on a
  Settings -> Preferences switch, with no restart required. One more small
  leftover, `v0.47.78-theme-helpful-notes-title`: the Helpful Notes popup's
  heading had the same hardcoded `title` color -- fixed the same way, but
  without the themeChanged wiring the other fixes needed, since this dialog
  is a fresh instance each time it's shown (not a persistent singleton), so
  reading `theme.colors()` once at construction is enough. Previously
  untested; a small test file was added alongside the fix.
  One more, found by re-scanning every remaining hardcoded hex color
  app-wide rather than trusting the sweep was exhaustive
  (`v0.47.79-theme-dashboard-availability`): the Dashboard's per-controller
  "MIDI: not checked"/"not detected" labels (`IntroductionView
  .refresh_midi_availability`) used a plain `#777` that was never tuned per
  palette (unlike `disabled_text`, whose light/dark values are each chosen
  for contrast against their own `window_bg`) -- tokenized to
  `disabled_text`. The "MIDI: available" green and the controller-photo
  frame's dark background were left alone: the green matches MIDI
  Routing's already-established semantic status-color convention, and the
  photo frame is a deliberately always-dark backdrop, the same design
  choice as the layout schematic canvas. This one also needed its own
  `themeChanged` reconnect, not just a token swap:
  `refresh_midi_availability` only reruns on a MIDI port-list change (a
  relatively rare event, live_monitor_view.portNamesChanged), so a live
  theme switch with no port change around the same time would otherwise
  leave the old color in place. The rest of the codebase's remaining
  hardcoded colors (the layout/emulator schematic canvases, the
  controller-photo overlay markers, and MIDI Routing's own semantic
  status colors) are deliberate and theme-invariant by design, not bugs.
  Two more findings while widening the audit to floating docks and more
  window sizes, both fixed in `v0.47.80-by-controller-collapsed-rows`:
  - **A real, separate bug**, not a color-token gap: **By Controller**'s
    collapsed sections (`DECK`, `EFFECT`, ... -- anything without a used
    leaf, since `_apply_controller_expand_state` only expands the ones
    that have one) stayed rendered with the *previous* theme's dark
    background after a live switch, even though `view.styleSheet()`
    itself was already correctly light -- the stylesheet text was right,
    the rendered pixels weren't. Root-caused to a genuine Qt repaint-cache
    quirk: `QTreeView.setStyleSheet()` alone leaves a row's already-laid-
    out area showing whatever was cached the *last* time that row's
    expand state changed, and collapsed rows never get that nudge from a
    plain `setStyleSheet()` call. By Channel/Deck never showed this
    because `expandToDepth(0)` touches every top-level row's expand state
    once at construction, well before any later theme switch -- by then
    Qt has nothing stale left to redraw there. Fixed with
    `_refresh_tree_row_layout()`: toggles each *visible* branch row's
    expand state off and immediately back (a UI no-op) to force the
    repaint, bounded to the viewport rather than a recursive full-model
    walk (an off-screen row has nothing stale to fix -- scrolling to it
    afterwards already repaints correctly on its own, confirmed directly).
    Reproduced and fixed with pixel-sampled screenshots, not just a
    stylesheet-string check, since the string was never the problem.
  - **A genuine pre-existing leak**, found while stress-testing the fix
    above: reloading a mapping (`_load_tree()`) replaces
    `_channel_model_owner`/`_deck_tree_views`/`_controller_tree_views`
    wholesale, but the *old* trees' individual `theme.signals
    .themeChanged` connections (one per tree, from `_style_mapping_tree`,
    since `v0.47.74`) were never disconnected -- a plain closure isn't a
    bound QObject method PySide auto-disconnects on the tree's
    destruction. Each dead connection kept costing a full restyle on
    every future theme switch for as long as the underlying widget
    lingered (Qt's own deferred-deletion timing, not instant), measured
    directly: a live theme switch after repeated `_load_tree()` calls on
    one window went from ~0.25s to ~1.5s over 8 reloads before this fix.
    Fixed by centralizing to **one** connection, `MainWindow
    ._restyle_mapping_trees`, made once (bound to `self`, tied to
    `MainWindow`'s own real app-session lifetime) and iterating the three
    always-current view lists directly instead -- there's nothing to ever
    go stale, since an old tree simply isn't in them anymore once
    something rebuilds the columns. Confirmed the same repeated-reload
    benchmark now grows a small, roughly-flat amount instead (~0.25s ->
    ~0.35s over 8 reloads) rather than compounding; the remaining residual
    wasn't fully traced to a single cause and is left as a known, low-
    severity loose end -- not blocking, since a real session has exactly
    one `MainWindow` and reloading a file a handful of times costs at most
    a couple of seconds on the *next* theme switch, not a growing tax on
    every one after it.
- [x] **Controller Setup input/output row and merged Draft toolbar** — merge
  the separate `Session`, `Import`, and `Apply / Export` panels into one
  `Draft` panel: a single horizontal icon toolbar (`_toolbar_row`) with a
  caption in front of each group (`Session`, `Import`, `Apply / Export`) and
  the groups spread across the window width. Rename `Capture` to `MIDI input`
  and move it (unchanged: input port list, `Start learning`, status) to the
  start of the same row as `MIDI Output`, top-aligned so it stays as tall as
  its content. Milestone tag `v0.47.15-controller-setup-io-layout`.
- [x] **Per-controller schematic proportions and framed zones** (issue
  [#13](https://github.com/guillain/DJ-MIDI-Studio/issues/13), "DJ layout
  visual fidelity", part 1) — a `LayoutMetrics` per controller (cell width,
  margins, glyph sizes; default = unchanged for the six other controllers)
  gives DDJ-XP2 a compact pad-forward look and XDJ-XZ a wide airy one. Every
  physical zone is now drawn as a rounded, labelled panel behind its cells
  (`_draw_zone_frames`), replacing the free-floating section titles that
  collided with a neighbour's cells, and the `_PRO_LAYOUTS` anchors were
  re-placed to echo each device's real topology with a row gap between
  vertically-adjacent zones. Parts 2 (MIDI-value animation) and 3
  (performance mode) remain. Milestone tag `v0.47.16-controller-geometry`.
- [x] **Ableton Link Start Stop Sync fix and hardware validation** (closes
  [#10](https://github.com/guillain/DJ-MIDI-Studio/issues/10)) —
  `AalinkStateProvider` enabled plain Link but never opted the app's own
  session into Start Stop Sync (`start_stop_sync_enabled`), so no peer's real
  Start/Stop could ever reach the `LinkClockFollower`. Fixed, plus a Serato
  Clock → Link transport bridge (`AalinkStateProvider.publish_transport`,
  `MidiRoutingSession._bridge_serato_transport`) for relaying a genuine
  external Clock producer's Start/Stop onto Link, and a Clock status banner
  fix that diagnoses each configured route independently instead of letting
  a Link route mask an unrelated problem elsewhere. Verified end-to-end on
  real hardware (Serato, XDJ-XZ, DDJ-XP2, MIDIface 4x4, Ableton Live 12).
  Milestone tag `v0.47.19-link-start-stop-sync`.
- [x] **Controller Setup import clarity** — every help affordance in the tab
  (a new per-group help button plus a persistent hint under the "Draft"
  panel) now says explicitly that Controller Setup builds a *controller
  profile*, never a Serato mapping for editing (`File → Open` does that).
  Importing an existing Serato XML now offers, on success, to also open that
  same file as an editable mapping (`openMappingRequested` signal →
  `MainWindow._on_open_mapping_requested`, landing on `By Channel`) — the one
  deliberate exception to the tab staying otherwise self-contained. Milestone
  tag `v0.47.18-controller-setup-import-clarity`.
- [x] **Pad/button flash on a live MIDI hit** (issue
  [#13](https://github.com/guillain/DJ-MIDI-Studio/issues/13), "DJ layout
  visual fidelity", part 2, pads only) — `ControllerLayoutView.flash_key(key)`
  briefly (220ms) turns a discrete pad/button glyph white on a live MIDI hit,
  independent of the persistent red selection border already drawn by
  `set_selected_keys`, mimicking a real pad lighting up. Wired from
  `MainWindow._on_live_midi_event` alongside the existing selection update, on
  all three `ControllerLayoutView` instances. Continuous controls (knob/fader/
  jog/VU) don't react yet — animating an actual value, not just a discrete
  hit, is a separate follow-up. Visually verified with the app running
  (offscreen `QApplication` + `MainWindow.grab()`, same technique as
  `scripts/capture_docs_screenshots.py`) before delivery, per the "don't build
  visual-polish features blind" guidance. Milestone tag
  `v0.47.20-pad-flash-animation`.
- [x] **Knob rotation and fader thumb animation from live MIDI values** (issue
  [#13](https://github.com/guillain/DJ-MIDI-Studio/issues/13), "DJ layout
  visual fidelity", part 2 continued) — `ControllerLayoutView.set_value(key,
  value)` records the last known 7-bit MIDI value for a knob/fader glyph: a
  knob's marker rotates across a typical 270-degree pot sweep (-135 to +135
  degrees), a fader's thumb moves within its track. Unlike a flash, this is a
  level, not a pulse — it persists like a real control staying wherever it
  was left. Wired from `MainWindow._on_live_midi_event` (`event.data2`)
  alongside the existing flash/selection updates. Also fixes a pre-existing
  z-order bug where the knob's marker line was always painted but the dial's
  yellow ellipse, added after it, fully covered it — the marker was never
  actually visible even before this chapter. Jog wheels (rotation is
  relative, not an absolute position) and VU meters (no glyph exists yet) are
  out of scope. Visually verified with the app running before delivery, same
  technique as the pad-flash chapter above. Milestone tag
  `v0.47.21-knob-fader-animation`.
- [x] **Multi-output selection in Controller Setup's MIDI Output** — requested
  directly by the user, matching `MIDI input`'s existing multi-select. The
  "Available output ports" list is now a checkbox `QListWidget` (shared
  `port_list_utils.refresh_checked_port_list` helper, same as `MIDI input`)
  instead of a single-selection list; `_selected_output_ports()` returns
  every checked port, and "Send once", "Send double-click", "Play selected/
  all session row(s)", and "Replay recorded session" all loop over the full
  list instead of one `currentItem()`. Unlike a fresh `MIDI input` list
  (nothing pre-checked), `_refresh_output_ports()` auto-checks the first
  port whenever none are checked, preserving the old single-output
  convenience default. Milestone tag `v0.47.26-multi-output-selection`.
- [x] **Auto-start Live Monitor when a mapping is loaded** — requested
  directly by the user: pressing a controller button should update the
  `By Channel`/`By Deck`/`By Controller` layouts without a separate
  `Live Monitor` tab visit and manual `Start monitoring` click first.
  `LiveMonitorView.ensure_monitoring_started()` opens every currently
  available MIDI input and starts the poll timer, called from
  `MainWindow._load_tree()` on every mapping load. New
  `PluginPreferences.auto_start_live_monitor` (default `True`, a checkbox in
  `Settings -> Preferences...` per explicit user follow-up request, not a
  View-menu toggle) gates it off entirely for anyone who wants the old
  manual step back. Never overrides an already-running hand-picked Live
  Monitor session, and a port that fails to open is skipped and logged
  rather than blocking the rest or popping a dialog — this runs silently in
  the background, unlike the manual "Start monitoring" button. Milestone tag
  `v0.47.27-auto-start-live-monitor`.
- [x] **Music-library scan/index foundation** (`v0.47.98-library-scan-index`,
  issue #125) — first delivered piece of a new, separate initiative from
  everything else in this project: managing the maintainer's actual audio
  collection (674 GB, 85,607 files across `/Users/guillain/Music`) rather
  than MIDI mappings, after their own real collection proved too
  disorganized to build BPM/key-compatible playlists from by hand. Scoped
  into milestone "Music library management" (#5) and tracking issue #133
  (full feature breakdown, feasibility summary, and sequencing). New
  `src/djmidi/library/`: `db.py`'s `LibraryDB` (a local SQLite index of
  `path`/`size`/`mtime`/`missing` per track, never file content or tags)
  and `scanner.py`'s incremental `scan_root()` (skips a file whose
  size/mtime haven't changed, flags a disappeared file `missing` rather
  than deleting it so a temporarily-unmounted drive or a rename doesn't
  lose history, filters to real audio extensions while skipping macOS
  AppleDouble sidecars and hidden directories — both found throughout the
  real collection). Deliberately Qt-free like `model.py`/`parser.py`, and
  strictly read-only against real files: no code here touches an audio
  file, a tag, or any DJ software's own library/playlist file. An
  investigation pass this same session located real fixtures in the
  maintainer's own `_Serato_` (`database V2` + 426 crates), `_Traktor`
  (`collection.nml`, 44,564 entries), and `PIONEER/rekordbox`
  (`export.pdb`) folders — unblocking #129/#130/#134's "no real fixture
  yet" concern before those sub-issues even started; see #133's own
  investigation-update section for the full findings.
- [x] **Non-destructive audio metadata read/write** (issue #126) —
  `library/metadata.py`, a `mutagen` wrapper exposing a normalized
  `TrackMetadata` (title/artist/album/genre/bpm/key/comment/rating/energy)
  via `read_metadata()`/`write_metadata()` across MP3/AIFF (ID3),
  FLAC/OGG (Vorbis comments), and M4A (MP4 atoms). Writes are frame-level
  and surgical — only the touched field's frame/key is ever replaced, so
  Serato's `GEOB:Serato *` blobs (Overview/Analysis/Autotags/Markers_/
  Markers2/BeatGrid), `PRIV:TRAKTOR4`, and FLAC's `serato_*` Vorbis-comment
  equivalents survive byte-identical, proven by tests that write a managed
  field and assert those frames are unchanged before/after. `MANAGED_FIELDS`
  is the explicit allowlist this app touches; `clean_noise_frames()` is
  dry-run by default and only strips confirmed real-world noise (duplicate
  ID3v1 `COMM` mirrors, `COMM:Songs-DB_Preference`/`MusicMatch_Preference`,
  `WM/*` `PRIV` frames, `replaygain_*`, `TXXX:LABELNO`/Vorbis `labelno`) on
  an explicit non-dry-run call, never the protected blobs or managed
  fields. Deliberately cut: decoding Serato's proprietary Autotags binary
  blob to read its embedded BPM/key (undocumented format, would mean
  guessing structure) — standard `TBPM`/`TKEY`/Vorbis/MP4 tags are read
  instead, left for the BPM/key analysis sub-issue (#128) if ever needed.
- [x] **Rekordbox export.pdb library read support** (issue #134, part of
  milestone "Music library management" #5) — new `src/djmidi/library/
  rekordbox_library.py`: `parse_export()` (tracks, resolving artist/album/
  genre/label/key names) and `parse_playlists()` (the playlist/folder tree,
  each playlist's track IDs in real order) against a Rekordbox USB/device
  export's `export.pdb`. Investigation found `pyrekordbox` — this project's
  preferred, actively-maintained dependency for every *other* Rekordbox
  format — does not read this one at all (confirmed from its installed
  source: it covers `master.db`, RekordboxXML, ANLZ and My-Settings only,
  and its own README points elsewhere, to `rekordcrate`/`crate-digger`, for
  device exports); the one PyPI-named alternative found doesn't actually
  exist on PyPI, only as a two-star single-commit GitHub repo, too thin to
  depend on for real personal library data. So this is a from-scratch
  binary parser instead, hand-written against Deep Symmetry crate-digger's
  published `rekordbox_pdb.ksy` Kaitai Struct spec (a factual byte-layout
  reference, not copied code) and verified byte-for-byte against the
  maintainer's own real `export.pdb` (6,513 tracks, 27 playlists/folders,
  correct titles/artists/albums/genres/labels/keys/BPM/comments/paths) —
  read-only, nothing under `/Users/guillain/Music` was ever written.
  `tests/test_rekordbox_library.py` covers the DeviceSQL string codec
  directly plus a full parse of a hand-built synthetic `export.pdb` fixture
  (real page/row-index binary layout, not just a wrapper-logic unit test).
- [x] **Traktor `collection.nml` read support** (issue #130) —
  `src/djmidi/library/traktor_library.py`: `parse_collection()` (streaming
  `ET.iterparse`, `NmlTrack` per entry: title/artist/bpm/musical
  key/album/location) and `parse_playlists()` (name → ordered list of
  Traktor's own `VOLUME+DIR+FILE` track keys, matching `NmlTrack.key`,
  real `PLAYLIST` nodes only — `SMARTLIST` saved-search nodes have no
  explicit track list and are skipped), both verified read-only against
  the maintainer's real 51.7MB/44,564-entry `collection.nml` (all entries
  parsed in ~0.5s, ~61MB peak RSS — bounded, not a full-file DOM load).
  Writing a `.nml` playlist back out was deferred here, then delivered in
  `v0.48.27-traktor-playlist-export` (see Recent evolution chapters).
- [x] **BPM/Camelot-key analysis** (issue #128) — new
  `src/djmidi/library/analysis.py`: a dependency-free `to_camelot()` lookup
  covering every notation the issue's own investigation found tagged on
  real tracks (plain note names with `#`/`b` and an `m`/`min`/`minor`
  suffix, Mixed In Key's Open Key numbering like `7m`, and Camelot codes
  passed straight through), plus `estimate_bpm`/`estimate_key` audio-analysis
  fallbacks (`librosa` beat tracking / Krumhansl-Schmuckler chroma-profile
  key estimation) for the genuine tag gaps, and a `resolve_bpm_key()` helper
  that only reaches for audio analysis when a tag value is missing.
  `librosa` is a new optional `analysis` extra, not a base dependency — per
  the issue's own dependency-feasibility investigation, it pulls in 18
  transitive packages (`numpy`/`scipy`/`scikit-learn`/`numba`/`llvmlite`/...)
  and `numba`/`llvmlite`'s JIT is a known `PyInstaller`-bundling risk for a
  project that ships release builds. Tests use a synthetic click-track WAV,
  never a real file from the maintainer's actual collection.
- [x] **Dock window management and a Preferences corner icon** (issue #137)
  — the `&Settings` menu is gone, replaced by a `⚙` corner-widget button on
  the menu bar; every dock (the four fixed tool docks and every Controller
  Emulator instance) gained a compact "Window" menu button next to the
  existing Dock/Undock and Close, offering Maximize/Restore (floats +
  `showMaximized()`s the dock, Restore returns to its prior floating
  geometry — confirmed with the maintainer before building, since Qt has no
  native per-dock maximize), Reduce/Expand (collapses to just the title-bar
  strip), and four snap-to-side actions. One menu button rather than six
  separate buttons, after the six-button version regressed the two existing
  `..._never_extends_past_the_window_edge` tests by pushing the title bar's
  minimum width past the window edge at narrow sizes. Even that one
  button's footprint mattered: the same emulator regression test still
  failed on Linux CI (560 vs 550, passing locally on macOS) from
  platform font-metric differences — fixed by shrinking the button to
  22x22 and tightening the bar's own margins/spacing.
- [x] **BPM/key/genre-aware playlist generation, simple mode** (issue #131)
  — new `src/djmidi/library/playlist.py`: `PlaylistTrack` deliberately
  decoupled from `LibraryDB`/#127's `Category`/#128's analysis types (a
  caller resolves those and passes plain values), `is_camelot_compatible()`
  (standard harmonic-mixing rule: same key, +/-1 on the wheel, or same
  number/other letter), `is_bpm_compatible()` (a percentage window, not a
  fixed delta), `find_compatible_tracks()` (compatible candidates sorted
  by BPM closeness). `build_playlist_draft()` implements the maintainer's
  explicit ordering rule, given verbatim: "Groupé par catégorie, puis par
  range de BPM, puis trié par clef" — category, then a `bpm_bucket()`
  grouping, then Camelot key. The harder full-ordered-path mode (smooth
  BPM/energy progression across a whole draft) is deferred, per the
  issue's own scope, until this simple mode is validated against real use.
- [x] **Genre/style taxonomy and alias normalization** (issue #127) — new
  `src/djmidi/taxonomy/`, a plugin-style registry mirroring `catalog/`'s
  pattern (`_registry.py`'s `Category`/`CategoryMatch` dataclasses + a
  plain-dict registry, one module per genre family registering itself on
  import). Seeded directly from the real, mined `Genre%%Subgenre` crate
  counts in issue #127's investigation comment: `Tek` (Tribe, HardTek,
  RaggaTek, HardCore, FrenchCore, PsyTrance, BarBass) and `Electro`
  (Drum & Bass, Dub, DnB_jungle_pungle, Ragga Jungle, Break beat), plus the
  maintainer's explicit acronym/casing alias federations (DnB/D&B/Drum and
  Bass; Psy/Psytrance/Psy-Trance; Tribe/TribeTek/Tribecore;
  Raggatek/Reggaeton Tek/Ragga Tek). `resolve_category(raw_genre,
  folder_hint, crate_hint)` tries an exact/alias match against the crate
  hint, then the folder hint, then the raw tag, before falling back to a
  `rapidfuzz`-scored suggestion (`confidence="fuzzy"`) that is never
  auto-applied — a hard requirement, since the raw `TCON` tag alone proved
  unreliable (real tracks filed under `Tek/PsyTrance` carry `TCON` values
  like `House`/`Techno`/`Other`). `merge_categories`/`add_alias` manage the
  in-memory registry for a maintainer-confirmed duplicate or a new spelling
  variant.
- [x] **Serato crate (playlist) format read/write** (issue #129) — new
  `src/djmidi/library/serato_library.py` (deliberately not `serato.py`, to
  avoid colliding with the unrelated pre-existing MIDI-mapping
  `software/serato.py`): a defensive tag+big-endian-length chunk
  reader/writer for `_Serato_/Subcrates/*.crate` files, `parse_crate()`
  extracting the ordered track-path list from `otrk`/`ptrk` chunks
  (tolerant of unknown sibling chunks, e.g. the `osrt`/`ovct`
  column-definition chunks real crates also carry), and
  `write_crate()`/`write_crate_file()` building a new crate from scratch
  (a `vrsn` header plus one `otrk`/`ptrk` pair per path; the
  column-definition chunks are display-only and omitted rather than
  fabricated). Validated read-only against all 213 of the maintainer's real
  `Subcrates` files (25,538 tracks parsed, zero failures) without writing
  anything under `/Users/guillain/Music`; the committed round-trip test
  uses only synthetic, made-up paths. `database V2` (the main library
  index) stays unimplemented/out of scope by design, per the issue's own
  risk framing — writes only ever target a caller-specified new path, never
  an existing/live Serato file.
- [x] **Music Library GUI tab** (issue #132, closes epic #133) — a seventh
  `left_tabs` tab, `gui/music_library_view.py`'s `MusicLibraryView`, binding
  every library sub-issue to one screen: a music-folder list with an
  incremental **Scan & read tags** job (driven a slice at a time from a
  `QTimer` through the new `scanner.iter_scan_root` /
  `workspace.iter_refresh_metadata` generators, never a blocking loop); the
  consolidated, sortable/filterable metadata table (custom
  `QAbstractTableModel` sized for the real ~85k-track collection, numeric
  BPM sort, text + category filters, Camelot column, fuzzy category
  suggestions shown in amber italics, missing files greyed); a **Track**
  panel whose tag writes go through `commands.WriteTrackMetadataCommand` on
  a `QUndoStack` (undo re-writes the old values through the same surgical
  `write_metadata`), a *Confirm suggested category* action (records the
  genre as an alias — #127's "federate only with confirmation"), and a
  dry-run-then-confirm *Clean noise frames…*; a **Categories** panel
  (new/alias/rename/merge/delete, persisted in the library DB and replayed
  over the built-in families at startup); and a **Playlists** panel
  (manual from selection, #131's default-order and seed-matched
  generation, import from Serato crates / Traktor `collection.nml` /
  Rekordbox `export.pdb`, export as a *new* Serato crate at a user-chosen
  path, rename/delete). New Qt-free `library/workspace.py` holds all the
  glue (consolidation, taxonomy persistence, volume-relative crate paths,
  Traktor `PRIMARYKEY` → path, Rekordbox device-root mapping); `LibraryDB`
  gained a `track_metadata` *cache* table (re-read whenever a file's mtime
  moves), `playlists`/`playlist_tracks`, and `user_categories` /
  `removed_categories`. The index opens lazily on first show at
  `library.sqlite3` beside `preferences.json` (`DJMIDI_LIBRARY_DB`
  overrides; the test suite pins it to `:memory:`).
- [x] **Traktor `.tsi` controller mappings, for real** (issue #122) — the
  `traktor` plugin now decodes the actual Traktor mapping format (settings
  XML wrapping a Base64 chunk blob) through a new generic chunk codec,
  `src/djmidi/binary_chunks.py`, and `src/djmidi/software/_tsi.py`,
  verified against all four real exports in `data/traktor/` (9,360
  mappings; byte-identical re-encode; `C-1` = note 0 cross-checked against
  the official Pioneer XDJ-XZ notes for Play/Cue/Sync). Every MIDI-bound
  mapping opens as a control with its command, deck, interaction mode,
  controller type and comment; editing a trigger and saving re-labels only
  that binding and carries every other byte over, with the save
  confirmation listing the re-assigned bindings (new
  `SoftwareDefinition.change_summary` hook + generic long-line elision in
  `safe_update`). Adding/removing bindings and rewriting two-message
  (14-bit CC) bindings are refused rather than approximated. The old flat
  `<NML><MAPPING>` shape is kept only as a legacy fallback.
- [x] **Screenshot/layout refresh** — `scripts/capture_docs_screenshots.py`
  now also captures By Channel, the Music Library tab (track, categories,
  playlists — on a synthetic demo collection generated on the fly, with the
  library index pinned to `:memory:` so the script never touches a real
  `library.sqlite3`) and a real Traktor `.tsi`. Fixed two capture bugs: the
  Controller Emulator gallery had silently stopped updating since the
  `v0.47.95` asset reorg (every `reference_image` became
  `<slug>/reference.png`, so all ten captures overwrote one
  `reference.png`), which also left DDJ-REV5/DDJ-800 with no gallery image;
  and the live-send port picker leaked the capturing machine's own MIDI
  ports into the images. The Traktor capture exposed a real layout limit:
  a 10-channel mapping squeezed every By Channel column to "ch1 N…" — the
  By Channel/Deck/Controller column rows now sit in a horizontal
  `QScrollArea` (`splitter_utils.scrollable_columns`) with a
  `MAPPING_COLUMN_MIN_WIDTH` per column, so they scroll instead.

### Core mapping workflow

- [x] Parse Serato MIDI XML into a typed domain model.
- [x] Export edited models back to Serato-compatible XML.
- [x] Validate required fields, supported values, duplicate triggers, and mapping conflicts.
- [x] Edit controls, UserIO entries, translations, aliases, and mapping associations from the GUI.
- [x] Add undo/redo support, tree search/filtering, Save, Save As, and reopen workflows.

### Mapping views and navigation

- [x] Add the Dashboard with loaded-file status, controller overview tabs, catalog statistics, MIDI availability indicators, and drill-down shortcuts.
- [x] Present one spacious Dashboard Controller Overview tab per controller, with an enlarged reference image and vertical drill-down actions.
- [x] Keep Dashboard Controller Overview drill-down buttons compact and readable beside the controller image.
- [x] Add By Channel, By Deck, and By Controller views with resizable trees and physical layout views.
- [x] Add clickable schematic controller layouts, catalog interpretations, Serato deck coloring, and mapped function labels.
- [x] Add DJ-oriented layout glyphs for pads, buttons, knobs, faders, and jog wheels while preserving the generic fallback.
- [x] Add a dark performance-oriented layout theme with deck colors, section labels, and high-contrast selection accents.
- [x] Add display-only mixer controls for XDJ-XZ and DDJ-XP2 so trim, EQ, volume, crossfader, and Slide FX surfaces are visible before continuous MIDI cataloging.
- [x] Arrange XDJ-XZ and DDJ-XP2 layouts into dedicated pads, deck, effects, mixer, browse, and pad-mode zones.
- [x] Center the Dashboard MIDI tools beside Known controllers and center the pad bank in the layout view's initial viewport.
- [x] Synchronize tree/layout selections, preserve the originating tab, and fade recent selection history.
- [x] Increase the Physical control panel height and make dynamic controller selectors horizontally scrollable.
- [x] Keep the Physical control field expanded with a splitter-safe minimum height for long multi-controller matches.
- [x] Add zoomable/pannable Controller Images diagrams with reset zoom.
- [x] Remove the obsolete Dashboard Go to section.

### Controller catalogs

- [x] Add DDJ-XP2, XDJ-XZ, DDJ-1000, DDJ-FLX4, DDJ-FLX10, DDJ-REV1, Numark Mixtrack Pro FX, and Hercules DJControl Inpulse 500 profiles.
- [x] Convert the catalog into a plugin-style dynamic registry.
- [x] Resolve static controls, pad grids, conflicts, and generated catalogs from learned/imported controls.
- [x] Apply generated catalogs immediately and refresh all controller-dependent views.
- [x] Add official reference images and archive available controller documentation locally with source URLs.
- [x] Document the distinction between MIDI message lists, user guides, product sheets, and physical reference images.

### MIDI tools and live workflows

- [x] Add Live Monitor with multiple input sources, port refresh, source-device resolution, Serato function lookup, CSV export, and a virtual monitoring destination.
- [x] Add Controller Setup with MIDI learning, Serato XML import, source/device tracking, and one-shot NOTE/CC sending.
- [x] Support DDJ-XP2 double-click commands and Pioneer PAD MODE 1–8 resolution, including shifted variants.
- [x] Move repeated Controller Setup playback into MIDI Routing and remove the standalone Metronome tab.
- [x] Add the `djmidi-send-midi` CLI command and `--double-click` helper.
- [x] Make Live Monitor and MIDI Routing independent closable dock panels with Dashboard and View-menu access.
- [x] Allow both docked and floating MIDI tool windows without changing the mapping workspace layout.
- [x] Apply the DJ performance theme consistently to the main window, dialogs, menus, tabs, docks, and mapping surfaces.
- [x] Move Helpful Notes into a startup popup accessible from the View menu, with persistent or session-only dismissal.
- [x] Rework Controller Setup into a readable responsive layout with a full-width MIDI Output panel.
- [x] Keep MIDI Output port selection, message fields, playback actions, and PAD MODE 1–8 controls visible without sacrificing functionality.
- [x] Allow the main and MIDI tool windows to shrink below controller-selector content width and preserve the user's window/dock arrangement between launches.
- [x] Persist MIDI Routing/Clock routes and configuration and Metronome's transport fields between launches, not just the window/dock arrangement.

### Testing, documentation, and delivery

- [x] Add unit and GUI coverage for parser, exporter, validator, catalogs, layouts, Controller Setup, MIDI I/O, routing, and session playback.
- [x] Add quick, full, lint, path, and quality test modes through `scripts/test.sh`.
- [x] Add the quality gate for coverage, code smells, duplication, and security findings.
- [x] Complete a runtime robustness review covering MIDI port cleanup, Clock destination isolation, restart-state reset, partial device-start recovery, and safe-update rollback semantics.
- [x] Add bootstrap, build, executable packaging, release artifact, CI, and provider-neutral GitHub/GitLab release scripts.
- [x] Run the multi-platform CI pipeline on every branch push and Pull Request, with a quality gate before Linux/macOS/Windows builds.
- [x] Migrate GitHub Actions setup steps from Node.js 20-era action versions to the Node.js 24-compatible releases.
- [x] Harden the Linux CI dependency install against flaky preinstalled vendor
  apt repos: the five inline `apt-get update && apt-get install` steps in
  `build-executables.yml` / `draft-release.yml` now call one shared
  `scripts/install_linux_gui_deps.sh`, which drops every non-Ubuntu source
  from `/etc/apt/sources.list.d` (Google Chrome's stale `Packages.gz` was
  failing `apt-get update` with `Hash Sum mismatch` and taking the whole
  Quality gate down) and retries `update`/`install` up to five times.
  Milestone tag `v0.47.71-ci-apt-hardening`.
- [x] Upgrade setup-uv, upload-artifact, and download-artifact to their Node.js 24-compatible major versions.
- [x] Use native PowerShell archive creation for Windows release artifacts when the Git Bash `zip` utility is unavailable.
- [x] Collect dynamically discovered catalog and software modules in PyInstaller builds and guard the empty-catalog startup path.
- [x] Collect the dynamic Mido/rtmidi backend required when the packaged Live Monitor enumerates MIDI ports.
- [x] Run a six-second functional startup smoke test for every native executable before artifact upload.
- [x] Isolate packaged startup smoke tests from unavailable host MIDI services with an explicit headless MIDI-disable mode.
- [x] Upload Python packages once per release and make GitHub release asset uploads safely repeatable.
- [x] Generate and publish SHA-256 checksums for every release artifact.
- [x] Fall back to a temporary log file when an existing per-user log cannot be opened by the packaged app.
- [x] Create a Pull Request automatically after successful multi-platform CI when a branch has no open PR.
- [x] Document Linux ALSA/Qt headless dependencies, Windows MSYS path handling, and the tag-only CD release flow.
- [x] Automate release preparation with version/lock bump, release commit, generated PR description, merge-to-tag automation, and tag-triggered multi-OS assets.
- [x] Publish the GitHub release automatically after the tag build completes, with no manual draft-release action.
- [x] Invoke the release build directly after merge-tag creation so GitHub's GITHUB_TOKEN event suppression cannot skip the asset pipeline.
- [x] Add the documentation portal, quickstart, user guide, architecture, testing, quality, build, release, controller PDFs, and visual layout documentation.
- [x] Generate and document canonical docked and floating MIDI-tool window compositions; arbitrary user arrangements remain persisted rather than exhaustively screenshoted.
- [x] Complete the Help menu with bundled project documentation, controller references, and official external links.
- [x] Update the Dashboard and Controller Setup visual documentation and screenshots after the layout redesign.
- [x] Record the post-`v0.46.0` evolution chapters with architecture diagrams,
  screenshot references, and reproducible capture instructions.
- [x] Keep a stable screenshot index for application views and dock/floating
  window compositions.
- [x] Restore the main window surface after native macOS full-screen transitions.
- [x] Translate the Dashboard UI and tests to English.
- [x] Rename the project to DJ MIDI Studio.
- [x] Set the real app version in the macOS bundle's `CFBundleShortVersionString`/
  `CFBundleVersion` — found while manually verifying the `v0.47.92` release build
  actually launches (downloaded the signed macOS zip from the GitHub release,
  checked its SHA-256 against the published sums, launched it offscreen and
  confirmed it starts up): `Info.plist` showed `0.0.0` regardless of the real
  release version, the *only* place this app's version is exposed at all (no
  in-app "About" dialog or version string). Root cause: PyInstaller's
  plain-script CLI mode (no `.spec` file, as `scripts/build.sh` uses) has no
  flag for either key — only its `BUNDLE()` spec-file API takes a `version=`
  kwarg, and `CFBundleVersion` isn't even present in the default `Info.plist`
  at all. Patched in directly with `/usr/libexec/PlistBuddy` (bundled with
  Xcode CLT on every macOS runner) right after the PyInstaller build and
  *before* `codesign` (editing a signed bundle's `Info.plist` afterward would
  invalidate the signature), rather than switching to a generated `.spec`
  file for this alone. Verified locally: rebuilt, confirmed both keys read
  the real `pyproject.toml` version, and the app still launches correctly
  with the patched bundle.

### Phase 3 hardware validation

All items complete as of 2026-09-04 — full setup: Serato with Link enabled,
XDJ-XZ, DDJ-XP2, MIDIface 4x4, Ableton Live 12. See
[#10](https://github.com/guillain/DJ-MIDI-Studio/issues/10).

- [x] Verify the direct Ableton Link → CoreMIDI output path with Serato,
  XDJ-XZ, DDJ-XP2, and a real MIDI destination on macOS.
  **Root cause of every earlier failure on this item:** `AalinkStateProvider`
  enabled plain Link but never opted the app's own session into Start Stop
  Sync (`start_stop_sync_enabled`). Without that opt-in, no peer's real
  Start/Stop — Serato's or Ableton Live's — could ever reach the follower,
  regardless of what that peer did; this was verified independently of the
  app with two standalone `aalink` processes (one publishing, one only
  reading) genuinely exchanging Start/Stop over the real network once both
  had the flag set. Fixed by enabling it in `AalinkStateProvider`. Verified
  end-to-end afterwards: with only the `Ableton Link (DJ MIDI Studio)` Clock
  route configured (no Serato-side involvement at all), a fresh Stop/Start in
  Ableton Live 12 (a genuine Start-Stop-Sync-capable Link peer) produced
  `Link transport started` in the app and `CLOCK ACTIVE` with real ticks
  delivered to the MIDIface.
  Separately (and confirmed independent of the above bug): Serato's own
  Ableton Link integration publishes tempo only, never transport — verified
  with a raw `aalink` protocol probe showing `start_stop_sync_enabled` and
  `playing` staying `False` even while a deck was actually playing in Serato.
  Serato also exposes no Clock/MIDI-output configuration of its own, so
  `SERATO_CLOCK_INPUT_NAME` never receives anything directly from Serato
  either. Serato alone can therefore never drive this path; some other
  genuinely Start-Stop-Sync-capable Link peer is required (Ableton Live here).
  A Serato Clock → Link transport bridge (`AalinkStateProvider.publish_transport`,
  wired through `MidiRoutingSession._bridge_serato_transport`) was built while
  chasing this, on the mistaken premise that Serato's real Start/Stop could be
  captured from its own MIDI Clock output the way the item below did — it
  cannot, since Serato never sends anything to that virtual port either. Kept
  as a real capability for its actual use case (relaying a genuine external
  Clock producer's Start/Stop onto Link), not as a Serato-specific workaround,
  along with a fix to the Clock status banner that was masking this diagnosis
  (it always blamed "no Link beats" whenever a Link follower was configured,
  even when the real problem was an unrelated, separately-configured route).
- [x] Verify the complete Serato → CoreMIDI virtual-port path on a real macOS/Serato setup, including port discovery, Clock output selection, Start/Stop, and sustained 24 PPQN ticks.
  Verified on macOS + Serato Pro with a physical controller (XDJ-XZ / DDJ-XP2)
  in the loop: virtual-port discovery and Clock source selection, Start /
  Stop / Continue relay, drift-free sustained 24 PPQN, and delivery to a real
  CoreMIDI destination. **Correction (2026-09-04):** re-validated attempts
  without Ableton Live running produced zero messages on
  `SERATO_CLOCK_INPUT_NAME`, and `docs/midi-clock-compatibility.md` already
  documented that this virtual port is an input meant to receive ticks from
  an external bridge, not from Serato directly. The original wording
  attributing this to "Serato transport" was imprecise: the actual producer
  in that session was Ableton Live's own native MIDI Clock output (Live +
  Link were running throughout), not Serato. The mechanics verified here
  (virtual-port discovery, relay, jitter-free 24 PPQN, real destination
  delivery) stand; only the attribution of *who produced the signal* is
  corrected.

## Open backlog

### Candidate DJ software integrations

See `software/README.md` for the full index (mirrors `controllers/README.md`'s
"one common directory, one subdirectory per X" layout, but for the DJ
software side of the plugin architecture). Format research done
2026-09-19; no plugin work started for either.

- [x] **Pioneer/AlphaTheta rekordbox** (read-only plugin in `v0.48.144-rekordbox-mapping-plugin`;
  writing still needs a user-customized export) — real format is a 14/15-field CSV
  (`software/rekordbox/README.md`), not XML. Official Pioneer support
  article confirms it but is bot-protected (403 to automated fetches);
  community documentation ([alexrster/rekordbox-dj](https://github.com/alexrster/rekordbox-dj))
  independently confirms the same column shape. Blocked on a real exported
  CSV to validate against — rekordbox itself bundles official per-controller
  mapping files inside its own app resources, a legitimate already-licensed
  source if the app is installed locally.
- [ ] **VirtualDJ** (sample file pair requested in #356) — real format is two XML files (a "definition" file
  naming every MIDI code, a "mapping" file tying those names to VDJScript
  actions), officially documented on VirtualDJ's own wiki
  (`software/virtualdj/README.md`). Best-documented of the four formats
  surveyed. Blocked on a real definition+mapping file pair to validate
  against; also an open design question on how much of VDJScript's
  free-form `action` strings this project's flat `MappingElement.tag` model
  should attempt to represent vs. pass through opaquely.

For every new software: obtain and archive real reference material (a real
exported file, or credible official/community format documentation) in
`software/<slug>/`, add the plugin under `src/djmidi/software/`, add tests,
and document what's conservative/unverified — never fabricate format
details, same discipline as the controller catalog side (issues #11/#12).

### Candidate controller catalogues

The following profiles are intentionally ordered by market reach, availability
of official MIDI documentation, and fit with the current catalog architecture.

#### Delivered profiles requiring field verification

- [x] **DDJ-FLX4** — conservative two-deck/eight-pad profile and official product image delivered.
- [x] **DDJ-FLX10** — conservative four-deck profile and official MIDI message list/artwork archived.
- [x] **DDJ-REV1** — official MIDI Message List E1, conservative Serato profile, and reference artwork delivered.
- [x] **Numark Mixtrack Pro FX** — initial discrete-control profile delivered.
- [x] **Hercules DJControl Inpulse 500** — initial discrete-control profile delivered.
- [x] **DDJ-REV5** (not originally on this list either, and mislabeled as a "two-deck battle controller" before an official MIDI Message List PDF existed — it's actually a four-deck flagship): catalog module transcribed from the maintainer-supplied PDF in `v0.47.96-ddj-rev5-catalog`; BPM TRANSITION SELECT's channel corrected against a 300 DPI render of that PDF in `v0.48.139-ddj-rev5-catalog` (issue #346) — see Recent evolution chapters.
- [x] **DDJ-800** (not originally on this list either; was listed as a "New candidate" until its own maintainer-supplied MIDI Message List PDF arrived): catalog module transcribed from that PDF in `v0.47.97-ddj-800-catalog` — see Recent evolution chapters.
- [ ] Verify the delivered FLX4, FLX10, REV1, Numark, Hercules, DDJ-REV5, and DDJ-800 profiles against target hardware/firmware captures; continuous controls and missing vendor-specific evidence remain explicitly out of scope until verified. **`help wanted`** since 2026-10-29 (#11): the maintainer owns none of them; a comment on #11 explains the Live Monitor / Controller Setup → *Submit to community catalog…* route.
- [x] **DDJ-1000** (not originally on this list, but the same class of problem): its catalog data was checked against the official bundled PDF (not hardware) and corrected in `v0.47.31-ddj-1000-catalog-fix` — see Recent evolution chapters. **DDJ-FLX10 had the same kind of problem, worse**: it had reused DDJ-1000's (wrong) values wholesale, and its real controls diverge substantially from DDJ-1000's (ACTIVE PART DRUMS/VOCAL/INST, MIX POINT SELECT/LINK, CUE/LOOP CALL <>/>>) — fully re-transcribed from FLX10's own PDF (not a value fix) in `v0.47.32-ddj-flx10-catalog-fix`, see Recent evolution chapters.

#### New candidates

The three unchecked ones below are **`help wanted`** since 2026-10-29 (#12): no official MIDI list, no unit here; a Controller Setup capture submitted through *Submit to community catalog…* is the way in.

- [ ] **Native Instruments Traktor Kontrol S2 MK3** — representative non-Pioneer
  Traktor controller. **Checked 2026-09-19**: the maintainer-supplied PDF
  (`controllers/traktor-kontrol-s2-mk3/traktor-kontrol-s2-mk3-manual.pdf`,
  50 pages) is a general product manual (workflow, mixer channels, CUE
  channel, features) — confirmed via `pdftotext -layout` that it contains
  zero occurrences of "MIDI", any hex byte pattern, or "Note On"/"Control
  Change", unlike DDJ-REV5/DDJ-800's real MIDI Message List PDFs. No usable
  MIDI assignment table exists in this document; a catalog module would
  have to fabricate values, which this project doesn't do. Blocked on
  either an official NI MIDI implementation chart (if one exists elsewhere)
  or, more realistically, building the profile via Controller Setup's
  live-learning workflow against real hardware — no PDF needed for that
  path (see `catalog/__init__.py`'s documented no-docs route, originally
  built for exactly this "no official docs exist" scenario, e.g. the
  Behringer CMD-LC1).
  **Checked 2026-12-22**: the Mixxx project maps it only as a **HID** device
  (`Traktor Kontrol S2 MK3.hid.xml`), like the S2 MK1/MK2, S3, S4 MK2/MK3 and
  Z1; only the X1 has a MIDI mapping. A Live Monitor capture would see
  nothing unless the unit is switched to its MIDI mode (NI Controller
  Editor), so the profile needs HID support or a capture in that mode.
- [ ] **RANE FOUR** — four-channel Serato controller. **Checked
  2026-10-02**: no official MIDI message list found (Rane/inMusic support,
  Serato hardware page, manuals). Blocked on that document or a
  Controller Setup capture on real hardware.
- [ ] **Denon DJ Prime 4+** — four-deck Engine DJ system and Serato
  comparison point. **Checked 2026-10-02**: Denon DJ's official downloads
  page lists only the shared PRIME user guide (v5.0.0) and a Windows
  driver for PRIME 4/4+ — no MIDI specification, unlike the LC6000, which
  has an official `LC6000-PRIME-MIDI-Specification-v1.0.pdf`. Blocked the
  same way.
- [x] **Behringer CMD-LC1** (`v0.48.29-catalog-cmd-lc1`) — done from a
  hardware capture, see Recent evolution chapters. Original note: surfaced by a real maintainer-owned Serato
  mapping (`data/serato/cmd-lc1.xml.zip`, 2026-09-19); already
  named in `catalog/__init__.py`'s own docstring as the original motivating
  example for the "no official docs" Controller Setup workflow. No official
  MIDI message list is known to exist — build via Controller Setup (live
  learning or importing the real `.xml` above) rather than waiting on a PDF
  that may never come, per `catalog/__init__.py`'s documented no-docs path.
- [x] **Korg nanoPAD2** (`v0.48.35-catalog-korg-nanopad2`) — done from a
  hardware capture of the maintainer's unit, see Recent evolution chapters. Original note: surfaced by a real maintainer-owned Traktor
  mapping (`data/traktor/nanopad2-remixer.tsi.zip`,
  2026-09-19). **Checked 2026-10-02**: Korg's official MIDI Implementation
  (TXT, rev. 1.01) and MIDI Implementation Chart are archived in
  `controllers/korg-nanopad2/`. They document the message *format* (pads send
  Note/CC/Program Change on a per-scene channel) and the scene-dump layout,
  but every pad's note/CC is user-assignable per scene (4 scenes) and none of
  Korg's documents (implementation, chart, owner's manual, parameter guide)
  gives a factory-default note table. A catalog profile would have to guess
  those values; blocked on a Controller Setup capture of the maintainer's
  own unit (or a Korg Kontrol Editor scene-set dump).
- [x] **Behringer CMD Studio 4a** (`v0.48.37-catalog-cmd-studio-4a`) — done from a
  hardware capture of the maintainer's unit, see Recent evolution chapters. Original note: surfaced by a real maintainer-owned
  Traktor mapping (`data/traktor/cmd-studio-4a.tsi.zip`,
  2026-09-19). **Checked 2026-10-02**: the official Quick Start Guide has no
  MIDI table, and Behringer's product page (now redirected away from
  musictribe.com) no longer serves downloads. A Music Tribe community
  thread refers to a 4a MIDI document with note/CC and LED addresses, but
  no copy of it could be located from an official source. Blocked on that
  document or a Controller Setup capture.

For every new controller: obtain and archive an official MIDI message list or
capture the hardware, add the profile and layout metadata, add tests, document
software/firmware assumptions and limitations, and update the controller
documentation index.

### Future MIDI API extensions

Closed 2026-10-29 with issue #13 (phase 3 of the backlog plan), none of them
built: each needs an external trigger, and a new issue with that trigger is
the way back in. Kept here for the research.

- **MIDI 2.0/UMP support** through a separate adapter — dead end for now.
  Scoped on 2026-09-06: neither `mido` (1.3.3) nor `python-rtmidi` (1.5.8)
  has any UMP/MIDI 2.0 support to build on, and no controller in
  `catalog/*.py` advertises or needs MIDI 2.0/UMP (`ControlInfo` is flatly
  MIDI 1.0: `note_or_cc: Literal["NOTE","CC"]`, no group/per-note-controller/
  resolution field). `midi_api.py`'s `MidiMessage` keeps raw bytes, a seam
  for a future adapter, not an adapter. Even the smallest slice (detect a UMP
  port, log raw packets) would be dead code with no consuming hardware.
  Reopen when a MIDI 2.0/UMP DJ controller appears or `mido`/`rtmidi` gain
  UMP support.
- **External YAML profiles** — no requirement JSON profiles can't express.
- **Plugin API for advanced DJ software features** (multi-deck,
  multi-controller, multi-software) — no concrete requirement to design
  against.

### DJ layout visual fidelity

- [x] Add controller-specific geometry and proportions for XDJ-XZ and DDJ-XP2.
  Done for every controller with a usable source image — six now have
  hand-measured geometry (see below); DDJ-FLX4/Hercules stay blocked on a
  flat diagram source, not unstarted, so checked off here rather than
  left hanging. (Hercules Inpulse 500 and DDJ-REV5: done in
  `v0.48.137-geometry-rev5-inpulse500`, issue #339, once their
  `reference.png` became flat renders.)
  `v0.47.83-ddj-1000-right-deck-geometry` (issue #103): found, via the
  widened window-size audit's screenshots, that every controller except
  DDJ-XP2 (and XDJ-XZ's pad grid) only ever had its *left* deck modeled —
  a deck 2/4 hit had no marker of its own on the real-position overlay at
  all. Added DDJ-1000's right deck (every entry except the pad grid,
  independently measured and crop-verified — a symmetry-axis mirror was
  tried first and rejected, several percent off once checked with a tight
  crop). Also found the *shipped left* `"Pad 1"` entry is itself
  imprecise (a tight crop shows its declared width spanning into
  `"Pad 2"`), so the pad grid (both decks) needs its own re-measurement
  pass, left as a follow-up rather than mirroring or guessing new data.
  DDJ-REV1/Numark/DDJ-FLX10 still need the same right-deck treatment —
  tracked in issue #103, not done here (this PR is DDJ-1000 only, the
  same one-controller-at-a-time discipline as the rest of this chantier).
  `v0.47.84-ddj-rev1-right-deck-geometry`: same treatment for DDJ-REV1 —
  a `" (R)"` copy of every entry except the pad grid (Jog wheel,
  PLAY/PAUSE, CUE, AUTO LOOP, 1/2X, 2X, SYNC), independently
  crop-verified, no axis mirroring. The pad grid's right-deck copy is a
  known-remaining gap here too, for a different reason than DDJ-1000's:
  the shipped left `"Pad 1"` checked out fine under a tight crop, but
  repeated attempts to precisely locate the right grid's own column/row
  bounds kept landing on a pad boundary rather than a pad center — left
  for a follow-up rather than shipped imprecise. Numark/DDJ-FLX10 still
  need the right-deck treatment — tracked in issue #103.
  `v0.47.85-ddj-flx10-right-deck-geometry`: same treatment for DDJ-FLX10 —
  a `" (R)"` copy of every entry except the pad grid, 23 entries in one
  PR (by far the largest right-deck batch so far, since DDJ-FLX10's own
  catalog is the biggest of the three), all independently crop-verified.
  The pad grid's right-deck copy stays a known-remaining gap, same
  category as DDJ-REV1's — not attempted here given the size of the
  non-pad set alone. Also tried and abandoned: Numark Mixtrack Pro FX —
  its source image (624×390, already flagged elsewhere as
  "decorative-accurate, not pixel-perfect") proved too low-resolution for
  this crop-verification technique to work confidently; a tight crop of
  even the *shipped left* "SYNC" entry didn't clearly land on the SYNC
  button. Left for whenever a higher-resolution source becomes available,
  not attempted with a resolution this project already knew was marginal.
  `v0.47.86-ddj-1000-pad-grid-remeasure`: the pad-grid follow-up flagged
  in `v0.47.83` above, done. Re-measured DDJ-1000's pad grid for *both*
  decks (not just the right one) with a cleaner technique than the
  original `v0.47.57` pass: a full, uncluttered 4-column-by-2-row crop of
  each grid alone, with every column corner-checked individually against
  a tight crop, instead of eyeballing a wide shot with other controls
  sharing the frame. Fixed the shipped left grid's imprecision (found
  while first measuring the right one) and added a matching right grid —
  both now land tight on every pad, no spillover into neighbours.
  Bonus: `_RIGHT_GRID_DECKS` gained a `"DDJ-1000"` entry, so the right
  pad grid's live-hit flash resolution now works too (verified:
  `resolve_geometry_label("DDJ-1000", "Deck 2 Pad 3 (...)") == "Pad 3
  (R)"`) — DDJ-1000's pad names, unlike its other DECK entries, already
  carry a "Deck N" prefix, so this was free once the geometry existed to
  resolve to; every other " (R)" entry on this controller stays
  static-overlay-only, same limitation as before. Same technique tried
  on DDJ-REV1's right pad grid first and **abandoned**: its last column
  resisted every measurement attempt (col1-3 landed cleanly with
  consistent ~0.049 spacing each time, but col4 repeatedly landed on the
  jog wheel regardless of spacing tried) -- the real layout doesn't
  appear to be 4 uniformly-spaced columns on that side, a genuine
  anomaly rather than a measurement error, left unresolved rather than
  guessed. DDJ-REV1/DDJ-FLX10/Numark's pad grids remain open — tracked
  in issue #103.
  `v0.47.87-ddj-flx10-pad-grid`: DDJ-FLX10's pad grid, both decks,
  re-measured together with the same clean-crop technique. Unlike
  DDJ-1000 (left grid was itself wrong) or DDJ-REV1 (right grid's last
  column resisted every attempt), DDJ-FLX10's left grid checked out
  close-but-not-identical and its right grid measured cleanly on the
  first pass — no anomaly on this controller. `_RIGHT_GRID_DECKS` gained
  a `"DDJ-FLX10"` entry too (verified:
  `resolve_geometry_label("DDJ-FLX10", "Deck 2 Pad 3 (...)") == "Pad 3
  (R)"`), same free win as DDJ-1000's. DDJ-REV1's right grid (the
  anomaly) and all of Numark (blocked on source resolution) remain open
  — tracked in issue #103.
  `v0.47.88-xdj-xz-right-tray-transport-geometry`: XDJ-XZ's turn, but a
  different kind of gap than the other three — its pad grid already had
  both sides since `v0.47.55`, but a re-read of its `geometry.py` block
  turned up an inline comment claiming the rest of the mixer strip "has
  no discrete catalog entries at all... so there is nothing left to
  duplicate," which direct image inspection showed to be wrong: XDJ-XZ's
  right tray has a real, catalog-backed PLAY/PAUSE, CUE, SHIFT, HOT
  CUE/BEAT LOOP/SLIP LOOP/BEAT JUMP, SYNC cluster (plus display-only Jog
  wheel/Tempo) that simply had no geometry recorded — not a case of
  "nothing to model" but of a stale comment nobody had re-checked. Added
  all 10 entries, each independently measured and crop-verified (SYNC and
  Jog wheel each needed one refinement pass before landing clean), and
  corrected the docstring. Same known limitation as DDJ-1000/DDJ-FLX10's
  non-pad `" (R)"` entries: XDJ-XZ's non-pad `ControlInfo` names carry no
  "Deck N" prefix, so these stay static-overlay-only, not reachable via
  live-hit flash resolution. This was the last easy win under issue #103;
  DDJ-REV1's right pad grid (the anomaly) and Numark (blocked on source
  resolution) remain the two open items.
  `v0.47.89-numark-right-tray-geometry`: unblocked Numark, the last open
  item, after asking the maintainer whether to swap its unreliable
  low-res (624x390) photorealistic reference image for a higher-DPI flat
  diagram with baked-in legend numbers — a visible product change, so put
  to the maintainer rather than decided alone (see the
  `djmidi-audience-and-quality-bar` project memory: don't build visual
  features blind). Approved ("swap to line-art diagram"). The diagram
  turned out to already exist in the repo under the `-midi` name — this
  controller's geometry had used it once before, in `v0.47.33`, until the
  `v0.47.58` clean-render pass swapped in the now-proven-unreliable photo
  and demoted the diagram to the `-midi` slot. Re-cropped a fresh, higher-
  DPI version from the same source PDF, made it the "clean" primary render
  again, and dropped the old photo and the `-midi` slot entirely (a single
  bundled image now, "MIDI info" disabled — same as a Controller Setup
  attachment with no sibling) rather than keep a second, backwards-named
  "MIDI info" view that no longer means anything for this controller.
  Every entry was re-measured from scratch against the new image (the old
  fractions were tied to the old aspect ratio), and a full right-deck
  (deck 2) `" (R)"` copy was added in the same pass, including the pad
  grid — `_RIGHT_GRID_DECKS` gained a `"Numark Mixtrack Pro FX": frozenset({2})`
  entry, so the pad grid's live-hit flash resolution works for free, same
  mechanism as DDJ-1000/DDJ-FLX10; the four non-pad `" (R)"` entries stay
  static-overlay-only, since the catalog collapses both decks' PLAY/PAUSE/
  CUE/SYNC/LOOP into one shared name with no per-deck distinction to key
  off. This closes every currently-tractable item under issue #103.
  DDJ-REV1's right pad grid (the anomaly, tried twice) is the one
  remaining gap, left open pending a fundamentally different approach.
  `v0.47.90-controller-geometry-precision-pass` (the "layout" session):
  the maintainer reported, from fresh eyes on Controller Images rather
  than a tracked issue, that the whole real-layout overlay read as
  "très grossier" (crude) and asymmetric across decks A/B — a broader
  precision audit than any single `v0.47.8x` PR above, covering every
  entry on all six geometry-modeled controllers, not just the previously
  flagged right-deck gaps. Re-measured every fraction directly against
  each controller's reference photo (crop + gridline overlay, verified by
  rendering the fix back onto the photo, and — after two follow-up misses
  slipped past that check alone — by screenshotting the real running app
  too): DDJ-XP2's entire LOOP/QUANTIZE/KEY/EFFECT/LOAD/PAD MODE cluster
  had drifted off the real buttons (up to a third of the image's width)
  and had no right-side `CONTROL_GEOMETRY` coverage at all; XDJ-XZ's pads
  were ~30% oversized with the wrong pitch (the first fix corrected size
  but not pitch, caught by the maintainer's own re-check) and its
  right-tray HOT CUE/BEAT LOOP/SLIP LOOP/BEAT JUMP row drifted further
  right at each column; DDJ-1000 had QUANTIZE/SLIP/SLIP REVERSE a row (or
  two) below the real buttons and MASTER TEMPO/KEY SYNC/KEY RESET beside
  theirs; DDJ-FLX10 had overlapping ACTIVE PART DRUMS/VOCAL/INST (R) and
  an undersized jog wheel; DDJ-REV1 had PLAY/PAUSE and CUE on the wrong
  side of the jog wheel entirely, plus an oversized AUTO LOOP/1-2X/2X/SYNC
  row; Numark had SYNC/CUE/PLAY-PAUSE/LOOP anchored on the diagram's own
  numbered legend circles instead of the buttons beside them (the second
  follow-up miss, caught only once screenshotted from the real app — the
  PIL verification render used a single debug color for every entry
  regardless of its real semantic color, which hid the misalignment at a
  glance).
  **Also closes DDJ-REV1's right pad grid**, the one gap the paragraph
  above left open "pending a fundamentally different approach": the
  per-pad crop that kept landing on a boundary instead of a center still
  doesn't work, but cropping the *whole* right grid against the
  SAMPLER/jog-wheel boundary (the one edge that cropped unambiguously)
  and walking left in the pitch confirmed on the left grid did. Issue
  #103 is now fully closed, not just "every currently-tractable item."
  Also found and fixed two independent architecture bugs surfaced while
  re-measuring: `layout_view._RIGHT_MIRROR_GEOMETRY` had been silently
  duplicating `CONTROL_GEOMETRY`'s job for DDJ-XP2/XDJ-XZ's right-side
  clusters since the `v0.47.5x` re-measurement passes, so the schematic/
  emulator view double-drew every marker in that cluster once this pass
  added the same coverage to `CONTROL_GEOMETRY` directly — resolved by
  moving that data into `CONTROL_GEOMETRY` as ordinary `"X (R)"` entries
  (the convention every other controller already used) and removing the
  now-empty mirror table; and `layout.py` kept its own hand-duplicated
  copy of `geometry.py`'s `_RIGHT_GRID_DECKS` (to dodge a circular
  import) that had quietly fallen out of sync, missing DDJ-1000,
  DDJ-FLX10, DDJ-REV1, and Numark entirely — their right-tray pad hits
  were never resolving to the right-side schematic cell in the By
  Channel/Deck/Controller tabs or the emulator, even though Controller
  Images' live-flash resolution (reading `geometry.py`'s copy) worked
  correctly the whole time.
  Started in `v0.47.23-transport-overlay`: `gui/geometry.py` records real,
  hand-measured per-control geometry (position + shape + a semantic color) as
  fractions of the official reference photo (`assets/controllers/*.png`), and
  the Controller Images tab gained a "Show real layout" checkbox that
  overlays it directly on the real photo — sidestepping the schematic
  Layout tabs' uniform fixed-size cards, which can't represent a giant jog
  wheel and a small button at their true relative scale without overlapping.
  XDJ-XZ's transport cluster (PLAY/PAUSE, CUE, SYNC, jog wheel, tempo fader)
  was modeled first. Extended in `v0.47.24-ddj-xp2-geometry` to DDJ-XP2's pad
  cluster: the 16-pad grid, the 4 PAD MODE buttons (one marker per physical
  button, since each is shared by two logical modes via single/double-click —
  see `catalog/ddj_xp2.py`), and the SLIDE FX bank (EFFECT 1/2/3, FX LEVEL,
  TOUCH STRIP HOLD). DDJ-XP2 has no deck transport section at all (it's a
  pad/FX companion controller: BEAT SYNC/SILENT CUE/QUANTIZE/KEY, not
  PLAY/CUE/SYNC), so it has no transport entries. Each entry was verified by
  cropping the region of the real image it claims to describe and
  screenshotting the rendered overlay against it (not guessed from the PDF
  callout numbers alone) — this caught one real mistake (TOUCH STRIP HOLD's
  first-pass Y coordinate landed below the actual button). Completed for
  DDJ-XP2 in `v0.47.25-ddj-xp2-deck-geometry`, covering its remaining
  DECK/BROWSE/OTHER controls: LOOP (4 BEAT LOOP, 1/2X, 2X), QUANTIZE, BEAT
  SYNC, SILENT CUE, KEY -/+, the central Rotary Selector, the two LOAD
  buttons (one marker per physical button for "LOAD DECK 1/3" and
  "LOAD DECK 2/4", disambiguated by SHIFT the same way the pad channels
  are), and SHIFT — every DDJ-XP2 catalog section now has real geometry
  except MIDI-OUT (four output-only LEDs, not a user control). Live-wired in
  `v0.47.28-live-flash-real-layout`: requested directly by the user
  ("refléter l'état des contrôleurs... si on appuie sur une touche, on doit
  voir son état changé") — `ControllerImageView.flash_key(label)` briefly
  turns a marker white on a live MIDI hit, mirroring
  `ControllerLayoutView.flash_key` on the schematic tabs. New
  `geometry.resolve_geometry_label(controller, hit_name)` maps a live
  catalog hit's raw name to the geometry label it should flash — stripping
  shift suffixes, extracting a pad number from DDJ-XP2's
  `"Deck 1 Pad 3 (PAD MODE 2)"`-style names, and expanding a combined label
  like `"PAD MODE 1/5"` back to the logical names it answers to — and only
  flashes when the hit's controller matches the one currently shown in
  Controller Images. XDJ-XZ's hot cue pad cluster (the 8-pad grid and the
  HOT CUE/BEAT LOOP/SLIP LOOP/BEAT JUMP mode buttons) modeled in
  `v0.47.29-xdj-xz-hotcue-geometry` — XDJ-XZ's mixer strip has no catalog
  entries at all (continuous controls are out of catalog scope entirely),
  so there is nothing discrete left to model there; a mixer overlay would
  have to be display-only, like Jog wheel/Tempo. Extending this to
  continuous values (knob/fader rotation on the real photo, not just a
  flash) and to the schematic Layout tabs' own remaining gaps (jog wheels,
  VU meters) is future work. Also being extended, one branch per controller,
  to the app's other registered controllers with real reference photos and
  catalog data (DDJ-1000, DDJ-REV1, DDJ-FLX4, DDJ-FLX10, Numark Mixtrack Pro
  FX, Hercules DJControl Inpulse 500) — see the version history below for
  progress; each batch is gated on `scripts/quality_gate.sh` (coverage,
  code smell, duplication, bandit, pip-audit) passing, not just `pytest`/
  `ruff`. DDJ-REV1 completed in `v0.47.30-ddj-rev1-geometry`: PLAY/PAUSE,
  CUE, AUTO LOOP, 1/2X, 2X, SYNC, and its 8-pad grid — every entry in
  `catalog/ddj_rev1.py`. Required replacing `assets/controllers/ddj-rev1-midi.png`
  first: it was an angled marketing photo, and this overlay's flat
  `x/y/w/h` fraction boxes aren't reliable against perspective (a control
  further from the camera renders smaller and shifted in ways a flat box
  can't correct for) — the official MIDI Message List PDF already bundled
  in `docs/controllers/` turned out to have the same style of flat top-down
  diagram used for DDJ-XP2/XDJ-XZ, rendered at 300 DPI with `pdftoppm` and
  cropped the same way. Numark Mixtrack Pro FX completed in
  `v0.47.33-numark-mixtrack-pro-fx-geometry`: PLAY/PAUSE, CUE, SYNC, LOOP,
  and its 8-pad grid — every entry in `catalog/numark_mixtrack_pro_fx.py`.
  Same asset-fix pattern as DDJ-REV1: `assets/controllers/numark-mixtrack-pro-fx.png`
  was an angled marketing photo, replaced with a flat top-down diagram
  cropped from page 3 (the "Top Panel" figure) of the bundled
  `docs/controllers/numark-mixtrack-pro-fx-user-guide-v1.2.pdf`, rendered at
  300 DPI. That PDF is a general user guide, not a MIDI message list like
  the Pioneer PDFs, so unlike DDJ-1000 there was no data table to
  cross-check the catalog's trigger values against — only the geometry came
  from it; the catalog's own values are unchanged from the pre-existing,
  self-disclosed "conservative community profile" in its module docstring.
  DDJ-1000 completed in `v0.47.34-ddj-1000-geometry`: PLAY/PAUSE, CUE,
  MASTER TEMPO, BEAT SYNC, KEY SYNC, KEY RESET, LOOP IN, LOOP OUT, 4 BEAT
  LOOP/EXIT, QUANTIZE, SLIP, SLIP REVERSE, and its 8-pad grid — every entry
  in `catalog/ddj_1000.py` (already fixed to real MIDI values in
  `v0.47.31-ddj-1000-catalog-fix` above). `assets/controllers/ddj-1000-midi.png`
  needed a different fix than DDJ-REV1's: not an angled photo, but a
  low-DPI dump of the *entire* PDF page (title, full device diagram, and the
  MIDI table below it) — unusably imprecise for fraction-based measurement,
  with the actual device occupying a small fraction of the image. Replaced
  with a tight 300 DPI crop of just the top-view device diagram from
  `docs/controllers/ddj-1000-midi-message-list-e1.pdf` page 1 (the same PDF
  the catalog fix used), which conveniently carries the manufacturer's own
  Fig./UI-name callouts (D1-L, D7-L, ...) — each geometry entry's position
  was tied to its catalog name by cross-referencing this PDF's own MIDI
  assignment table (e.g. "D7-L ... BEAT SYNC ... NOTE 88"), not guessed from
  the drawing's layout alone. DDJ-FLX10 completed in
  `v0.47.35-ddj-flx10-geometry`: PLAY/PAUSE, CUE, BEAT SYNC, TEMPO RESET,
  KEY SYNC, ACTIVE PART DRUMS/VOCAL/INST, CUE/LOOP CALL `<`/`>`, LOOP IN,
  LOOP OUT, 4 BEAT/EXIT, MIX POINT SELECT `<`/`>`, MIX POINT LINK, SLIP
  REVERSE, QUANTIZE, SLIP, 4 BEAT JUMP `<`/`>`, SHIFT, and its 8-pad grid —
  every entry in `catalog/ddj_flx10.py` (fully re-transcribed to real MIDI
  values in `v0.47.32-ddj-flx10-catalog-fix` above). Unlike
  DDJ-1000/DDJ-REV1/Numark, `assets/controllers/ddj-flx10-midi.png` needed no
  asset fix at all — it already was a tight, flat, high-DPI top-view crop,
  so this batch went straight to measuring. Every entry's position was tied
  to its catalog name by cross-referencing DDJ-FLX10's own MIDI Message
  List PDF's Fig./UI-name callouts against its assignment table (e.g. PDF
  row "D6 ... BEAT SYNC ... press ... NOTE 88" confirms the button drawn at
  D6 is the catalog's `BEAT SYNC` entry, Data1 88) — the same rigor used for
  DDJ-1000's fix, not assumed from the diagram alone. Some other bundled
  controllers (DDJ-FLX4, Hercules DJControl Inpulse 500) have no such PDF
  available and only an angled photo, so their geometry is deferred until a
  flat diagram source exists — forcing the fraction-box technique onto a
  perspective photo would produce overlay markers that don't actually sit
  on the real button.
- [x] **DDJ-XP2 pad row-order fix + right pad grid geometry** — two bugs the
  maintainer caught on their real DDJ-XP2/XDJ-XZ hardware (via a Live
  Monitor CSV export, not a screenshot), neither visible from the PDFs
  alone: (1) `catalog/ddj_xp2.py`'s `_pad_lookup` numbered pad rows
  top-to-bottom as 13-16/9-12/5-8/1-4 instead of 1-4/5-8/9-12/13-16 — the
  formula's own docstring claimed this was "verified against the PDF", a
  misreading (likely `pdftotext`'s column-scrambled table output) caught
  only once real presses over Live Monitor showed the top-left pad sending
  NOTE 0 (named "Pad 13" by the old formula) and the bottom-left sending
  NOTE 12 (named "Pad 1"); fixed by dropping the row inversion, a pure
  display-label change (raw MIDI in exported XML is untouched) that
  required updating five tests' hardcoded note→pad-name pairs alongside it.
  (2) Both DDJ-XP2 and XDJ-XZ have a second, physically distinct pad grid
  (DDJ-XP2: decks 2/4 on the right; XDJ-XZ: deck 2, and by symmetry deck 4,
  on the right tray) that `gui/geometry.py` had zero geometry for —
  `resolve_geometry_label` extracted only the bare pad number with no
  regard for which deck sent the hit, so a right-grid press incorrectly
  flashed the left grid's same-numbered marker. Fixed by measuring the
  right grid's real photo coordinates (pixel-scanning for DDJ-XP2's smooth
  gradient pads; a scaled gridline-overlay crop read by eye for XDJ-XZ's
  glossier ones), recording them under a `"Pad N (R)"` suffix, and adding
  deck-aware side selection (`_RIGHT_GRID_DECKS`) to
  `resolve_geometry_label`. DDJ-XP2's 1/3-left, 2/4-right split is
  confirmed both by the official MIDI Message List's LOAD-button table and
  a real deck-1-vs-deck-2 press; XDJ-XZ's deck-3/4 side is inferred by
  symmetry with DDJ-XP2's confirmed deck-1/2 split, not independently
  hardware-tested. See the `control-layout-geometry` project memory for the
  full diagnosis. Milestone tag `v0.47.39-ddj-xp2-pad-geometry-fix`.
- [x] **Real-position layout for By Channel/Deck/Controller (Phase R1)** — the
  maintainer asked for these tabs' `ControllerLayoutView` schematic to
  reflect controls' true physical position (like Controller Images already
  does) while maximizing space to fit the window, and separately for
  clicking these layouts (and Controller Images) to eventually send real
  MIDI (see the Controller Emulator roadmap's phase 4, now widened to cover
  this too — `~/.claude/plans/purrfect-fluttering-quail.md`'s addendum).
  Real-position rendering shipped first: for the 6 controllers with
  `gui/geometry.CONTROL_GEOMETRY` (`XDJ-XZ`, `DDJ-REV1`, `DDJ-XP2`, `Numark
  Mixtrack Pro FX`, `DDJ-1000`, `DDJ-FLX10`), `ControllerLayoutView` now
  draws a compact glyph per geometry entry at its true photographed
  coordinate (scaled to the reference photo's pixel size) instead of the
  uniform card grid; name/deck/function/other-controller info that no
  longer fits inline moved to a one-line detail strip below the schematic,
  updated on click. Controllers with no geometry (`DDJ-FLX4`, `Hercules
  DJControl Inpulse 500`, any future Controller-Setup-drafted controller)
  keep the classic card grid unchanged. Both modes now also auto-fit to the
  available window space on resize (`QGraphicsView.fitInView` for
  real-position mode; a shrink-only, never-enlarge scale for the classic
  grid, so a many-section controller like DDJ-1000 no longer needs
  scrolling to see in full, without shrinking a small controller's already-
  legible cards). A `_RIGHT_MIRROR_GEOMETRY` table in `layout_view.py`
  (kept separate from `geometry.CONTROL_GEOMETRY` on purpose, see below)
  supplies the right-side DECK/LOOP/QUANTIZE/PAD-MODE cluster and, for
  XDJ-XZ, the right tray's transport (PLAY/PAUSE, CUE, SYNC, jog wheel,
  tempo), added after the maintainer caught the first pass as "missing
  buttons... not symmetric" (it had only carried the pad grids' right side
  over). Kept out of `geometry.CONTROL_GEOMETRY` on purpose: unlike pads,
  these controls' raw catalog names don't carry a deck number, so
  `resolve_geometry_label` (Controller Images' live-flash overlay) has no
  way to route a hit to the correct side the way `_RIGHT_GRID_DECKS` does
  for pads — a same-named right-side entry there would have silently stolen
  that key's slot in `geometry._reverse_index` and broken the left marker's
  live flash.
- [x] **Real-photo backdrop behind the real-position markers** — the
  maintainer asked whether the By tabs' and the Controller Emulator's
  real-position schematics should reuse the actual controller photo the way
  Controller Images does, rather than positioning markers against that
  photo's coordinate space but drawing them on a blank canvas. Shipped as an
  opt-in: a per-view **"Controller photo"** checkbox (off by default,
  mirroring Controller Images' own "Show real layout" opt-in) on
  `ControllerLayoutView` and on `ControllerEmulatorView` (driving
  `EmulatorLayoutView`). When on, `layout_view.draw_reference_photo()` adds
  the `catalog` reference image (bundled or Controller-Setup-attached) as a
  `z=-100` `QGraphicsPixmapItem` at `(0, 0)` — the marker rects
  `real_position_markers()` already produces are in that photo's own pixel
  space, so it drops in with no scaling and the existing
  `setSceneRect(0, 0, canvas_w, canvas_h)` still frames it exactly. The
  resting (unmapped) marker wash drops from alpha 90 to 30 while a photo is
  behind it so the real control stays legible; deck-usage colouring, the
  selection border, click/flash, and knob/fader value animation are all
  unchanged. No effect in the classic card-grid fallback (a controller with
  no `gui/geometry.CONTROL_GEOMETRY`). `_reference_canvas_size()` was
  refactored onto the new cached `layout_view.reference_pixmap()` so the one
  pixmap backs both the canvas-size math and the backdrop. Visually verified
  offscreen (`ControllerLayoutView` / `EmulatorLayoutView` `.grab()` for
  DDJ-XP2 and XDJ-XZ, photo on/off) before delivery. XDJ-XZ's source PNG
  carries a lot of the MIDI Message List PDF's own Fig./UI-name callout
  boxes, so its backdrop reads busier than DDJ-XP2's — a property of the
  committed asset, not the render. Milestone tag
  `v0.47.52-reference-photo-backdrop`.
- [x] **Clean reference-image variants + "MIDI info" toggle (prep pass)** — the
  maintainer replaced every `assets/controllers/<slug>.png` with a clean
  device render (no MIDI callouts printed over it) and moved the old
  callout-annotated crop to `<slug>-midi.png`, so every controller now
  bundles **both** variants. This PR lands that asset set and wires the
  Controller Images tab to it: a new `controller_image_view.image_variants()`
  resolves the `<slug>.png` / `<slug>-midi.png` pair from either name, and a
  **"MIDI info" checkbox** swaps between them (disabled when only one variant
  is bundled — e.g. a Controller Setup attachment). The box defaults to
  whichever variant a controller's `catalog` `reference_image` names, and a
  user toggle then pins the choice across controller switches
  (`_midi_override`). "Show real layout" is now also disabled — with a
  tooltip — whenever the on-screen variant isn't the geometry-canonical one
  (`CONTROL_GEOMETRY`'s fractions only align with the image they were
  measured against; `_draw_geometry_overlay` double-gates on `isEnabled()`).
  Geometry-free controllers (DDJ-FLX4, Hercules Inpulse 500) point at the
  clean `<slug>.png` already; the six with geometry (XDJ-XZ, DDJ-REV1,
  DDJ-XP2, Numark, DDJ-1000, DDJ-FLX10) still name `<slug>-midi.png` and get
  re-measured against their clean render **one controller per PR, DDJ-XP2
  first** — the By…/emulator real-position schematics and the optional photo
  backdrop follow `reference_image`, so each controller's markers flip to the
  clean image in lockstep with its re-measurement, never before. Milestone
  tag `v0.47.53-clean-reference-images`.
- [x] **Re-measure DDJ-XP2 geometry against the clean render** (`v0.47.54`) —
  the first of the per-controller re-measures. `catalog/ddj_xp2.py`
  `reference_image` → `ddj-xp2.png` (3950×2900, flat top-down, no callout
  clutter). Every `CONTROL_GEOMETRY["DDJ-XP2"]` entry (16-pad grid ×2, the
  4 PAD MODE buttons, SLIDE FX EFFECT 1/2/3 + FX LEVEL + TOUCH STRIP HOLD,
  LOOP/QUANTIZE/BEAT SYNC/SILENT CUE/KEY/Rotary/LOAD/SHIFT) and every
  `layout_view._RIGHT_MIRROR_GEOMETRY["DDJ-XP2"]` entry (the right-tray copy
  of DECK/PAD MODE/EFFECT) re-measured against the new image, each verified
  by cropping the region it claims and rendering the marker overlay back
  onto the full-res image (the "no visual features built blind" rule). The
  structural pad-grid tests (left-to-right / top-to-bottom order, no
  overlap, right grid entirely right of the left, matching row Y's) still
  pass unchanged; the `test_controller_image_view` tests that assumed
  DDJ-XP2's `-midi` canonical were flipped (XDJ-XZ now stands in for the
  "annotated is canonical" cases). The By…/emulator real-position schematics
  and the optional photo backdrop now show DDJ-XP2's clean render.
- [x] **Re-measure XDJ-XZ geometry against the clean render** (`v0.47.55`) —
  the second per-controller re-measure. `catalog/xdj_xz.py` `reference_image`
  → `xdj-xz.png` (3024×1623). `CONTROL_GEOMETRY["XDJ-XZ"]` (left tray:
  PLAY/PAUSE, CUE, SYNC, jog wheel, tempo fader, the 4 PAD MODE-select
  buttons, and the 8-pad grid ×2) and `layout_view._RIGHT_MIRROR_GEOMETRY["XDJ-XZ"]`
  (right tray: PLAY/PAUSE, CUE, SYNC, jog wheel, tempo, HOT CUE/BEAT LOOP/
  SLIP LOOP/BEAT JUMP) re-measured against it. Each side measured
  independently, not mirrored — the wide central mixer means the two jog
  wheels aren't a constant offset apart. Verified with the crop-and-overlay
  loop; the structural pad-grid test (right grid a non-overlapping 2×4 to
  the right of the left) passes unchanged. `test_controller_image_view`'s
  "annotated is canonical" stand-in moved from XDJ-XZ to DDJ-REV1.
- [x] **Re-measure DDJ-1000 geometry against the clean render** (`v0.47.57`) —
  the third per-controller re-measure. `catalog/ddj_1000.py` `reference_image`
  → `ddj-1000.png` (3129×1652). Every `CONTROL_GEOMETRY["DDJ-1000"]` entry
  re-measured against it: PLAY/PAUSE, CUE, MASTER TEMPO, BEAT SYNC, KEY
  SYNC, KEY RESET, LOOP IN, LOOP OUT, 4 BEAT LOOP/EXIT, QUANTIZE, SLIP, SLIP
  REVERSE, and the 8-pad grid (all on the left deck). No
  `_RIGHT_MIRROR_GEOMETRY` for DDJ-1000. Verified with the crop-and-overlay
  loop; structural pad-grid test passes unchanged. `test_controller_image_view`'s
  second "annotated is canonical" stand-in moved DDJ-1000 → DDJ-FLX10.
- [x] **Re-measure DDJ-FLX10 / DDJ-REV1 / Numark geometry against the clean
  renders** (`v0.47.58`) — the last three per-controller re-measures, done
  together. Each `catalog` `reference_image` → `<slug>.png`; every
  `CONTROL_GEOMETRY` entry re-measured against the clean image (crop +
  marker-overlay verify loop, pixel-scanning pad-glow borders where the
  eye-read was ambiguous). DDJ-FLX10 is the densest block (28 entries: the
  top LOOP/MIX-POINT/ACTIVE-PART cluster, the deck transport, and the 8-pad
  grid); DDJ-REV1 and Numark are small (8 + a pad grid). Numark's clean
  render is only 624×390, so its overlay is the roughest of the set —
  decorative-accurate, not pixel-perfect, and noted as such in
  `gui/geometry.py`. **This closes the "re-measure Pioneer geometry" line:
  every geometry controller now renders on its clean image in the By…
  tabs, the emulator, and the "Controller photo" backdrop.**
  `test_controller_image_view`'s "annotated is canonical" cases — no real
  controller has that shape any more — moved to a hand-registered throwaway
  definition (`reference_image="ddj-xp2-midi.png"`).
- [x] **"Controller photo" backdrop on by default** (`v0.47.56`) — the
  maintainer asked for the backdrop to be the default in the By
  Channel/Deck/Controller tabs and the Controller Emulator now that two
  controllers (DDJ-XP2, XDJ-XZ) render on their clean image and the rest on
  their geometry-canonical `-midi` crop. `ControllerLayoutView._show_reference_photo`
  and `EmulatorLayoutView._show_reference_photo` now start `True`, and the
  two "Controller photo" checkboxes start checked (set before wiring
  `toggled`, so no redundant early `_rebuild()`). Still a per-view session
  toggle, not persisted — the on default reapplies each session. No effect
  for a geometry-free controller (classic card grid). Tests flipped from
  "off by default" to "on by default" + "can be turned off".
- [x] **Real MIDI sending from layouts (Phase R2 / phase 4)** — the second
  half of the same request: clicking a control in the By tabs' schematic or
  Controller Images' real-photo overlay, not just the dedicated Controller
  Emulator dock, can now send a real MIDI message. New `gui/live_send.py`:
  `LiveSendControl`, a small reusable widget (output-port combo + a very
  visibly styled "LIVE SEND: ON"/"Live send: off" toggle, default **off**)
  embedded identically in `ControllerEmulatorView`, `ControllerLayoutView`
  (one instance per tab), and `ControllerImageView`. Resolution reuses
  `layout.reverse_lookup()` + the newly-shared `layout.pick_default_variant()`
  (moved out of `controller_emulator.py`, which now imports it, so the
  emulator's dry-run and the new live-send path resolve an ambiguous
  cell — SHIFT vs. plain, or a pad-mode bank — through one rule, not two);
  the actual send reuses `session_player.send_control_info_entry()`
  verbatim, the same primitive Controller Setup's own "Send once" button
  already uses. `ControllerImageView` needed genuinely new click handling
  (it had none before): `_ZoomableView` now distinguishes a real click from
  a pan gesture by press/release distance before hit-testing a marker.
  Default-off and the toggle's high-contrast styling are deliberate:
  `ControllerLayoutView` is browsed constantly while just auditing a
  mapping, and `ControllerImageView` is often opened just to look at a real
  photo — neither must ever send live MIDI from an ordinary click by
  accident. Verified end-to-end over a real IAC Driver port: a resolved
  DDJ-XP2 SHIFT click produced the exact expected `note_on`/`note_off`
  pair (channel 7, data1 64) on the wire, not just a mocked assertion.
- [x] **Live send port warning** — a real regression report right after R2
  shipped: the maintainer turned Live Send on, picked what seemed like the
  obvious output port (their controller's own name, e.g. "DDJ-XP2"), and
  nothing happened in Serato. Root cause confirmed via the maintainer's own
  testing, not guessed: a controller's own MIDI port only writes *to* the
  hardware (e.g. its LEDs) — it's a one-way channel with nothing on the
  other end to "listen"; Serato has to be listening on a *virtual* port
  (e.g. an IAC Driver bus) added as an extra control surface input in its
  own MIDI preferences, exactly mirroring Live Monitor's already-documented
  output-direction constraint (CLAUDE.md) for the reverse direction. Fixed
  in `gui/live_send.py`: `LiveSendControl` now shows an inline warning,
  driven by `catalog.detect_controller()` on the selected port's name,
  whenever that port matches a real known controller — the exact
  intuitive-but-wrong choice a first-time user reaches for. No plumbing
  change was needed (the send mechanism itself is correct, as already
  verified end-to-end over a real IAC port for R2) — purely a "point the
  user at a working port" UX fix.
- [x] **Controller Emulator matches the By tabs' real-position layout** — a
  follow-up request right after R1/R2 shipped: the maintainer wanted the
  Controller Emulator's own schematic to render *identically* to
  `ControllerLayoutView`'s real-position mode for the same controller,
  instead of the emulator staying on its original uniform card grid while
  the By tabs moved on to real positions. Extracted the marker computation
  `ControllerLayoutView._rebuild_real_position()` did inline into a shared
  free function, `layout_view.real_position_markers()` (returns a list of
  `RealPositionMarker`: resolved `CellKey`, true photo rect, shape, resting
  color, glyph kind — combining `CONTROL_GEOMETRY` and `_RIGHT_MIRROR_GEOMETRY`
  and resolving each label via `cell_key_for_geometry_label()`, exactly as
  before) plus `layout_view.glyph_size_for()`. `ControllerLayoutView` now
  calls this function instead of duplicating the logic; `EmulatorLayoutView`
  (`gui/controller_emulator.py`) gained the identical branch — real-position
  markers (no deck-usage coloring, since the emulator has no "loaded
  mapping usage" concept the way the By tabs do; a marker just rests at its
  own semantic color and flashes white on press, like Controller Images)
  for a controller with geometry, the unchanged classic grid otherwise —
  plus the same `fitInView` auto-fit-to-window behavior. Verified end-to-end
  in the real `MainWindow`: a floating Controller Emulator dock for
  DDJ-XP2 now screenshots pixel-for-pixel identical in layout to the By
  Channel tab's own DDJ-XP2 schematic.
- [x] **Controller Emulator phase 3 — continuous controls** (issue #9's
  roadmap) — dragging a knob/fader/jog glyph in the Controller Emulator
  vertically sets its value (up = more), reusing `draw_control_glyph()`'s
  existing knob-rotation/fader-thumb rendering math via a new
  `EmulatorLayoutView.set_value()` (mirrors `ControllerLayoutView.set_value()`'s
  own "a level, not a pulse" persistence). `_ClickableEmulatorView` gained
  drag tracking gated on a new `_KIND_ROLE` scene-item data role (set by
  `draw_control_glyph()` alongside `_KEY_ROLE`), so a knob/fader/jog press
  starts a drag instead of the discrete click path — a pad/button press is
  completely unaffected. The jog glyph gained a position notch (reusing the
  knob's own angle math) purely for the drag-to-spin gesture's visible
  feedback; jog wheels still have no real absolute position, this is
  cosmetic. Strictly display-only/non-resolving as planned: continuous
  controls have no `ControlInfo` at all (still out of catalog scope), so a
  drag only ever moves the glyph, never dry-run-resolves or live-sends.
  Verified with a real simulated Qt mouse press/move/release sequence
  confirming the drag starts correctly, updates the value proportionally to
  drag distance, and persists after release.
- [x] **Fix: pad-side identity in the Controller Emulator and Controller
  Images' live send** — the maintainer reported, on real DDJ-XP2 and
  XDJ-XZ hardware, "lors de l'appui d'un bouton sur un Deck, le deuxième
  Deck s'active également" (pressing a button on one deck also activates
  the second deck), reproduced specifically in the Controller Emulator.
  Root cause: R1's real-position rendering draws a left "Pad N" marker and
  a right "Pad N (R)" marker (DDJ-XP2/XDJ-XZ decks 1/3 vs. 2/4), but both
  resolved through the *same* merged `CellKey` (`cell_key_for_geometry_label()`
  strips the " (R)" suffix by design, a simplification disclosed in Phase
  R1's own entry above for `ControllerLayoutView`'s usage/selection state) —
  in the Controller Emulator and Controller Images this same merge also
  drove flash state and dry-run/live-send *resolution*, so clicking the
  right grid always flashed the left grid's same-numbered pad too and sent
  the left grid's deck (1/3) trigger regardless of which grid was actually
  clicked. Fixed with a new `layout.resolve_side_aware_variant(controller,
  key)`: strips the " (R)" suffix, then for a PAD cell filters
  `reverse_lookup()`'s variants down to the matching physical side's
  deck(s) via a `_RIGHT_GRID_DECKS` table (mirrors `geometry.py`'s own,
  duplicated rather than imported to avoid a circular import). Both
  `LiveSendControl.resolve_and_send()` and
  `ControllerEmulatorView._resolve()` now call it instead of a plain
  `reverse_lookup()` + `pick_default_variant()`; `EmulatorLayoutView` also
  gives each physical side its own *presentation* key (the full
  "(R)"-suffixed label, not the merged schematic `CellKey`) purely for
  flash/click state, since — unlike `ControllerLayoutView` — it has no
  cross-tab navigation depending on the merged key. `ControllerImageView`'s
  `_on_marker_clicked` got the same presentation-key treatment for its own
  live send. **Deliberately left unfixed in this pass**: `ControllerLayoutView`'s
  real-position mode (By Channel/Deck/Controller) still uses the merged key
  for usage-highlighting/selection — the maintainer only confirmed
  observing the bug in the Controller Emulator, and splitting
  `ControllerLayoutView`'s usage/selection by physical side is a more
  involved change (its cross-tab navigation and `self._usage` dict both key
  off the merged `CellKey` today) — tracked as a known follow-up, not a
  silently-dropped fix.
- [x] **Fix: the same mirroring bug, one section over (DECK/PAD MODE buttons)**
  — after the pad-grid fix above shipped, the maintainer confirmed it
  worked for pads but reported the identical symptom persisted for "tous
  les modes pad" (the 4 PAD MODE select buttons), i.e. "mirroring deck 1 et
  2" again. Root cause was structurally different from the pad case: PAD
  has a *separate* `ControlInfo` per deck (`pad_lookup` embeds "Deck N" in
  each hit's name), so `resolve_side_aware_variant` could filter *between*
  variants — but DDJ-XP2's DECK-section buttons (BEAT SYNC, QUANTIZE, 4
  BEAT LOOP, 1/2X, 2X, SILENT CUE, KEY -/+) and its 4 PAD MODE buttons (and
  XDJ-XZ's right-tray transport/pad-mode-select equivalents) are each a
  *single* catalog entry whose `channels` tuple spans all 4 decks at once
  (`_DECK_CH = ("1", "2", "3", "4")`, channel string == deck number by that
  module's own convention) — there was no second variant to filter towards
  at all, and no signal telling the Emulator's right-mirror-cluster markers
  they were even "the right side" in the first place (unlike a pad grid's
  "Pad N (R)" label, `_RIGHT_MIRROR_GEOMETRY`'s own labels are bare, e.g.
  "BEAT SYNC" — deliberately never suffixed, so as not to disturb Controller
  Images' unrelated live-flash reverse index, which doesn't consume this
  table at all). Fixed in two parts: `layout_view.real_position_markers()`
  now suffixes a `_RIGHT_MIRROR_GEOMETRY` entry's *displayed* label " (R)"
  whenever its resolved cell falls in a new `layout._DECK_MULTIPLEXED_SECTIONS`
  (`DECK`, `PAD MODE` — EFFECT/MIXER-section mirror entries like Slide FX or
  the EFFECT depth knobs are excluded, since their channels are FX-chain
  channels, not deck numbers, and narrowing those would be meaningless);
  the resolved schematic `CellKey` itself is untouched, so this reuses
  exactly the same presentation-key-splitting code the pad fix already
  added to `EmulatorLayoutView`/`ControllerEmulatorView`, with no further
  changes needed there. `layout.resolve_side_aware_variant()` then narrows
  such an entry's multi-deck `channels` tuple down to a single channel for
  the requested side via `_RIGHT_GRID_DECKS` (the same table the pad fix
  introduced), instead of filtering between several already-separate
  variants — applied to *both* sides, not just the right, since even the
  left marker's entry previously spanned all 4 channels (meaning a left
  click's live send would have also fired channels 2-4 at once, a real bug
  in its own right, not just a display quirk). `ControllerImageView` needed
  no change: it draws only from `geometry.CONTROL_GEOMETRY` directly, never
  from `_RIGHT_MIRROR_GEOMETRY`, so it was never showing this cluster in
  the first place. Same scope decision as the pad fix: `ControllerLayoutView`'s
  own real-position mode is left unfixed for this cluster too.
- [x] **Fix: the mirroring bug generalized (EFFECT-section buttons and
  continuous mirror faders), plus an XDJ-XZ right-deck geometry
  correction** — the maintainer confirmed the DECK/PAD MODE fix worked,
  then reported the same symptom for two more spots: "le hold effect de la
  ddj-xp2" (DDJ-XP2's TOUCH STRIP HOLD button) and "le temps de la xdj-xz"
  (XDJ-XZ's Tempo fader) — plus, separately, "la platine de droite de la
  xdj-xz n'est pas correctement aligné" (the XDJ-XZ's right deck isn't
  correctly aligned), a geometry problem rather than a resolution one.
  Root cause of the first two: the DECK/PAD MODE fix's channel-narrowing
  was hardcoded to deck numbers (`_RIGHT_GRID_DECKS`), but DDJ-XP2's
  EFFECT section (EFFECT 1/2/3, TOUCH STRIP HOLD) bundles its *two Slide
  FX chains'* copies into one entry via `_FX_CH = ("5", "6")` — the same
  single-entry-multi-channel shape as DECK/PAD MODE, just multiplexed by
  FX-chain channel instead of deck number, so it needed the same fix but
  wasn't yet covered by it. Generalized `layout._DECK_MULTIPLEXED_SECTIONS`
  into a `_RIGHT_SIDE_CHANNELS: dict[str, dict[str, frozenset[str]]]`
  (controller -> section -> right-side channel set), now covering
  DDJ-XP2's `EFFECT` section (`{"6"}`) alongside `DECK`/`PAD MODE`
  (`{"2", "4"}`) for both controllers — `resolve_side_aware_variant()`'s
  narrowing logic is unchanged, just reads from the richer table.
  XDJ-XZ's Tempo (and Jog wheel) needed a *different* fix: they're
  continuous, display-only markers with no catalog entry at all, so
  `real_position_markers()` previously gave both sides the exact same
  `("DISPLAY", "Tempo")` fallback key (there being no schematic cell to
  preserve identity with) — meaning dragging the right Tempo fader in the
  Controller Emulator also moved the left one's glyph. Fixed by giving a
  mirror entry with no resolved cell a *fully* distinct key too (not just
  a distinct label, unlike DECK/PAD MODE/EFFECT, which still route back to
  one real shared trigger): `("DISPLAY", "Tempo (R)")` for the right side.
  Separately, `_RIGHT_MIRROR_GEOMETRY["XDJ-XZ"]`'s transport cluster
  (PLAY/PAUSE, CUE, SYNC, jog wheel, Tempo, the 4 PAD MODE-select buttons)
  was re-measured from scratch against `assets/controllers/xdj-xz-midi.png`
  (crop + crosshair verification, then a full-image marker overlay to
  visually confirm every entry against the real photo at once) — its
  original values had been derived by mirroring the left tray's offsets
  rather than independently measured, which drifted by ~15-30px for
  PLAY/PAUSE/CUE/SYNC/PAD MODE (small enough to look plausible) but ~45-85px
  for the jog wheel specifically, since the real distance between the two
  jogs isn't a simple constant offset (there's a mixer section between
  them, unlike the transport buttons). Box sizes (w/h) were left matching
  the left tray throughout; only x/y (top-left position) needed
  re-measuring. New tests cover the EFFECT-section narrowing (both
  DDJ-XP2's split and a regression guard for XDJ-XZ's unsplit single-channel
  EFFECT section), the Tempo fader's independent DISPLAY key, and
  `real_position_markers()` emitting the new labels/keys correctly.
- [x] **Controller Emulator phase 5, slice 1 — toggle-state tracking**
  (issue #9's roadmap) — asked which way to take Phase 5 (the roadmap's
  largest, riskiest, precedent-free phase, given a real ambiguity in
  output aliases where `selected` and `off` can share the same raw value);
  the maintainer picked the smallest safe slice over a full research pass:
  hotcue-style set/unset state, without committing to what any specific
  Serato function tag *means* semantically (this project has never
  determined what e.g. `codfather_st`/`codfather_fx` actually do in
  Serato — only their structural shape from the real fixture: 4 slots per
  deck, `behaviour="toggle"` on click, distinct on/off output values).
  Built the mechanism generically instead of hardcoding "hot cue": a new
  Qt-free `gui/output_state.py` (`is_toggle_group`, `find_output_group`,
  `resolve_toggle_alias`) resolves any click mapping whose translation is
  explicitly `behaviour="toggle"` against its paired
  `<userio event="output">` mapping's `on`/`off` aliases — the first time
  this project's already-parsed/edited/exported `Alias`/`Translation` data
  is actually *consumed* by resolution logic rather than just
  round-tripped. `ControllerEmulatorView._apply_toggle_state()` flips a
  per-key on/off state on every click that resolves to a toggle mapping in
  the loaded config, reports the resolved alias in the status text (e.g.
  `[TOGGLED ON: output alias 'on' = 20]`), and persists it as a new amber
  highlight (`EmulatorLayoutView.set_active()`,
  `layout_view._ACTIVE_BORDER_PEN`) distinct from the existing transient
  white flash — verified with a real offscreen screenshot showing the
  amber-bordered glyph after the flash settles. Deliberately narrow, per
  the chosen slice: the `selected`/`off` value-collision case (real state
  about *which* of several slots is active, not just a flip) is explicitly
  out of scope, left for a later slice; state resets on controller switch
  but not on every config reload, the same tradeoff phase 3's continuous
  drag values already accepted.
- [x] **Controller Emulator phase 5, slice 1 follow-up — read-only alias
  listing** — the immediate next step after slice 1: a non-toggle click
  mapping with real output aliases (i.e. exactly the `selected`/`off`
  value-collision case slice 1 explicitly declined to resolve, confirmed
  in the real fixture's `auto_loop_specific_length`: `selected=0, on=127,
  off=0`) now gets its whole alias set listed read-only in the status text
  (`[output aliases: selected=0, on=127, off=0]`) instead of nothing at
  all. New `gui/output_state.describe_output_aliases()` makes no attempt
  to guess which alias currently applies — that needs real per-slot state
  this project doesn't track yet (phase 5's other, larger piece) — it only
  ever lists what's *possible*, renamed
  `ControllerEmulatorView._apply_toggle_state()` →
  `_apply_output_state()` now that it handles both the stateful
  (toggle) and read-only (everything else) cases behind one click-group
  lookup.
- [x] **Pad-side identity extended to the By Channel/Deck/Controller tabs**
  — the deliberately-deferred follow-up flagged above ("its cross-tab
  navigation and `self._usage` dict both key off the merged `CellKey`
  today... a more involved change"): `ControllerLayoutView`'s own
  real-position mode still used the merged key for usage coloring,
  selection, and cross-tab navigation, even after the Controller Emulator
  got the full side-aware fix. Closed with three new Qt-free `gui/layout.py`
  functions built on the same `_RIGHT_GRID_DECKS`/`_RIGHT_SIDE_CHANNELS`
  tables the emulator fix introduced: `hit_matches_side()` (a permissive
  filter predicate), `presentation_key_for_hit()` (the *inverse* of
  `resolve_side_aware_variant()` — given a real catalog hit, which
  presentation key it belongs to), and `find_controls_for_cell()` (the
  cross-tab-navigation equivalent — every real `Control` mapped to a
  schematic cell, narrowed to one physical side). `ControllerLayoutView._rebuild_real_position()`
  now computes the same left/right presentation key split the emulator
  already does; `_cell_decks_and_tags()` narrows the *merged* usage dict
  down to one side's deck_ids for any side-split section, converting
  `_RIGHT_GRID_DECKS`'s 1-indexed catalog deck numbers to the 0-indexed
  `deck_id` strings a loaded config's `MappingElement` actually uses
  (confirmed via the real fixture: catalog "Deck 1" pairs with
  `deck_id="0"`). Usage itself deliberately stays keyed by the *merged*
  cell in `MainWindow._refresh_layout_usage()` — only `linked_cells`
  (the split-half "what does the other controller think this means" diff)
  switched to the side-aware key — since the "By Controller" text tree and
  the classic card grid both read that same dict with no per-side concept
  at all; splitting it at the source would have silently under-reported
  their aggregate deck/tag counts. `_on_layout_cell_activated`,
  `_select_deck_group`, `_update_layout_selection`, and `_on_live_midi_event`
  all switched to the new side-aware helpers. Caught a real regression
  during manual verification, not just in review: `_select_controller_cell()`'s
  first-drafted "fall back to the merged tree row" convenience for a
  right-side key with no exact match actively **corrupted** the selection
  instead of merely failing to highlight anything — selecting that row
  re-triggers `_on_controller_selection_changed`'s own `selectionChanged`
  handler, which re-runs `_on_layout_cell_activated` with the *merged* key
  and silently overwrites the correct side-aware selection with the merged
  cell's first (often left-side) match. Fixed by removing the fallback
  entirely: the "By Controller" tree has no row for a right-side marker at
  all (never modeled the two physical clusters as separate rows, unlike
  the schematic layout) and now simply doesn't highlight anything for that
  click — a disclosed, narrower gap than before, not a silent one. Verified
  end-to-end with real offscreen `MainWindow` interaction (not just unit
  tests): clicking DDJ-XP2's right pad grid in By Controller/By Deck/By
  Channel each correctly lands on a deck-2/4 control and highlights only
  the right marker, confirmed via `MainWindow.grab()` screenshots.
- [x] **DDJ-1000 catalog data correction** (`catalog/ddj_1000.py`, related to
  issue [#11](https://github.com/guillain/DJ-MIDI-Studio/issues/11)) —
  discovered while cross-checking DECK section names against the official
  MIDI Message List PDF for the geometry chantier above: PLAY/PAUSE, CUE,
  and every other DECK entry used placeholder sequential Data1 values
  (0-13) instead of the PDF's real numbers, several UI names didn't match
  the real control they described (e.g. `SYNC` → the real button is
  `BEAT SYNC`; `RELOOP/EXIT` → `4 BEAT LOOP/EXIT`; `REVERSE` →
  `SLIP REVERSE`), `KEYLOCK`/`TEMPO RANGE` corresponded to no real discrete
  control and were removed, and the pad grid's channel-to-deck map and note
  formula were both wrong (real channels are 8/9/10/11/12/13/14/15 for
  deck 1-4 plain/+SHIFT, not 6/7/8/9; the grid has 16 real pad-mode banks
  in 8-note blocks, not 8 modes in 16-note blocks). Every corrected value
  was re-verified against the PDF at 300 DPI (`pdftoppm`), not guessed.
  Milestone tag `v0.47.31-ddj-1000-catalog-fix`.
- [x] **DDJ-FLX10 catalog full re-transcription** (`catalog/ddj_flx10.py`,
  issue [#11](https://github.com/guillain/DJ-MIDI-Studio/issues/11)) — its
  catalog had reused DDJ-1000's (equally wrong) values wholesale and only
  covered 12 controls, but DDJ-FLX10 is a materially different, richer
  controller with 22 real DECK controls: it has no separate MASTER TEMPO or
  KEYLOCK button at all, and adds ACTIVE PART DRUMS/VOCAL/INST (rekordbox
  stem control), CUE/LOOP CALL `<`/`>`, MIX POINT SELECT `<`/`>` + MIX
  POINT LINK, and 4 BEAT JUMP `<`/`>`, none of which exist on DDJ-1000.
  Every DECK value was independently re-verified against DDJ-FLX10's own
  PDF at 300 DPI, not carried over from DDJ-1000's (corrected) catalog. The
  8-pad grid's channel map and 16-real-pad-mode-bank formula turned out
  identical to DDJ-1000's once independently checked against DDJ-FLX10's
  own PAD table. `pad_count` corrected from 16 to 8, matching the real
  8-pad grid. Milestone tag `v0.47.32-ddj-flx10-catalog-fix`.
- [x] Add MIDI-value animation for knobs, faders, pads, jog wheels, and VU meters.
  Done except VU meters (see the last sentence below) — a confirmed dead
  end, not merely unstarted, so checked off here rather than left hanging.
  Partially addressed in `v0.47.20-pad-flash-animation`: a discrete pad/button
  glyph now briefly flashes white on a live MIDI hit (`ControllerLayoutView.flash_key`),
  independent of the persistent red selection border. Further addressed in
  `v0.47.21-knob-fader-animation`: a knob's marker now rotates (-135 to +135
  degrees) and a fader's thumb now moves within its track from the live 7-bit
  MIDI value (`ControllerLayoutView.set_value`), persisting like a real
  control staying wherever it was left. Held-down (`v0.47.60`) and latched
  output-direction LED (`v0.47.61`) amber highlights followed. **Jog-wheel
  rotation** addressed in `v0.47.62-jog-wheel-rotation-animation`: a jog
  turn is a stream of relative Control Change ticks with no catalog entry
  (continuous controls are out of catalog scope), so
  `MainWindow._on_live_midi_event` resolves it against a new `gui/jog.py`
  per-controller table instead — currently only **XDJ-XZ** (platter CC
  `0x22`/`0x29`, wheel-side CC `0x21`/`0x26` on the deck channel; the
  `0x40`-centred relative encoding read from the MIDI Message List E3
  rendered table, not `pdftotext`) — decodes the signed delta and
  integrates it into each jog glyph's notch via
  `ControllerLayoutView.spin_jog` / `EmulatorLayoutView.spin_jog` (a
  running 0–360° `_jog_angles` accumulator, `jog.DEGREES_PER_TICK = 6.0`,
  a cosmetic gain not the platter's real resolution). Runs before
  `_update_layout_selection` and early-returns, so a jog turn never
  flashes/selects/`set_value`s; deck 1/3 → left "Jog wheel", deck 2/4 →
  right-tray "Jog wheel (R)". Extended to the **Controller Images overlay**
  in `v0.47.63-controller-images-jog-notch`: `ControllerImageView.spin_jog`
  turns a white notch line drawn over each jog/rotary geometry marker,
  kept as its own `_overlay_jog_notches` item so it's turned in place (a
  full overlay redraw would clobber an in-flight `flash_key`). The overlay
  has only one `"Jog wheel"` entry, so the `" (R)"` mirror suffix is
  stripped. `jog.DEGREES_PER_TICK` moved into the Qt-free `gui/jog.py` so
  `layout_view` and `controller_image_view` share it without a circular
  import (`layout_view._JOG_DEGREES_PER_TICK` re-exports it).
  **DDJ-1000** (`v0.47.64-ddj-1000-jog-rotation`), **DDJ-FLX10**
  (`v0.47.65-ddj-flx10-jog-rotation`) and **DDJ-REV1**
  (`v0.47.66-ddj-rev1-jog-rotation`) followed, same recipe each time: a
  `"Jog wheel"` geometry entry (left deck, measured against the clean
  render) + that controller's platter/wheel-side jog CCs in `gui/jog.py`,
  from its own MIDI Message List rendered table, all the same
  `0x40`-centred encoding. All 2-deck but their schematics draw only the
  left deck, so every deck channel resolves to their one marker. Many jog
  CCs collide across Pioneer gear (`0x21` is shared by all four), so
  `jog_cell_keys_for_event` returns *every* matching marker and each view
  spins only the controller it shows; single-jog controllers are a
  `(data1 set, key)` table, XDJ-XZ stays the one side-aware special case.
  Still blocked, not merely undone: **Numark** jog rotation (needs a
  `"Jog wheel"` geometry entry + its jog CCs — its "PDF" is a general user
  guide with no MIDI table, so its jog CCs would be an unverifiable guess
  unless its community profile documents them) and **VU meters**,
  investigated and confirmed a genuine dead end — no glyph exists and
  there's no metering data source to drive one from (an output-direction
  feature Serato's MIDI mapping format has no equivalent for). Will not be
  built unless either constraint changes.
- [x] **Live flash on the Controller Emulator too** (`v0.47.59`) — the By…
  tabs and Controller Images already flashed on a live MIDI hit; the
  Controller Emulator docks didn't. `ControllerEmulatorView.flash_live_hit(hit)`
  now does the same 220ms pulse (`layout.presentation_key_for_hit(hit)` →
  `EmulatorLayoutView.flash_key`), self-filtered to the controller each
  instance shows; `MainWindow._on_live_midi_event` calls it over every open
  `_emulator_docks` value. Dry-run resolution + phase-5 toggle tracking stay
  click-only.
- [x] **Live "held down" state in the controller views (input-direction slice)**
  (`v0.47.60`) — the maintainer asked for the pads/buttons to reflect state,
  not just a 220ms pulse. Design questions were put to them and answered:
  *input-direction MIDI* (Note On `data2>0` = held, Note Off / `data2==0` =
  released), the amber `_ACTIVE_BORDER_PEN` look, and *all three views*.
  Delivered: `ControllerLayoutView.set_active(key, bool)` (amber border +
  translucent amber fill; a live red cross-tab selection border still wins,
  the amber fill keeps "held" visible underneath), `ControllerImageView.set_active(label, bool)`
  (mutates the overlay marker in place; `_clear_flash` now falls back to the
  held tint, not the resting colour), and `EmulatorLayoutView.set_live_active`
  / `ControllerEmulatorView.set_live_active_from_hit` (a `_live_active_keys`
  set kept apart from the phase-5 click-toggle `_active_keys` so the two
  don't stomp each other). `MainWindow._on_live_midi_event` resolves a
  release against `"Note On"` too (so selection/highlight tracks the
  just-released control instead of vanishing), sets held state before the
  flash so the 220ms white pulse always paints on top, and leaves held
  state alone for a plain CC.
- [x] **Accurate LED state from output-direction MIDI** (`v0.47.61`) — the
  input-direction slice above is honest but limited: a control that latches
  (a *set* hot cue, an *active* loop) sends only a momentary press, so it
  lights while held and goes dark on release. The real lit state is in the
  **output-direction** MIDI (Serato → controller LED feedback), which needs
  the manual virtual-port step Live Monitor already documents. Decided with
  the maintainer: **assume output note == input trigger note** (true for
  most Pioneer gear) rather than add an unverifiable `led_note` field to
  `catalog/*.py`. Delivered: `MainWindow._on_live_midi_event` routes every
  `MidiEvent.direction == "out"` event to a new `_on_output_led_event`
  *before* the input-direction logic — it resolves the note against
  `catalog.lookup(..., "Note On", ...)` and calls `set_led(key/label, on)`
  on the three `ControllerLayoutView`s, the Controller Images overlay
  (`ControllerImageView.set_led`), and every open emulator dock
  (`ControllerEmulatorView.set_led_from_hit` → `EmulatorLayoutView.set_led`).
  The LED highlight is **latched** (Note On `data2>0` lights it, Note Off /
  `data2==0` clears it), reuses the amber `_ACTIVE_BORDER_PEN` look, and
  lives in a `_led_keys` / `_led_labels` set **kept separate** from the
  input-direction `_active_keys` — rendered as `key in _active_keys or key
  in _led_keys` — so an input-direction release can't clear an LED Serato is
  still driving, and vice versa. Output-direction events never flash, change
  the selection, or move a knob/fader (`set_value`); a CC on the output port
  is ignored. Limitation: a controller that lights a *different* note than
  it sends (rare) won't resolve, since there's no per-control `led_note`.
- [x] Add an optional performance mode with larger controls and reduced mapping detail.
  Smallest of three scoped options delivered in `v0.47.36-performance-mode`
  (chosen by the user after two research passes turned this vague line into
  concrete choices — session View-menu toggle vs. a persisted
  `PluginPreferences` field vs. a dedicated fullscreen window):
  `View → Performance Mode`, a session-only checkable `QAction` (not
  persisted, mirrors `Show all controllers`), shrinks each By
  Channel/Deck/Controller tab's tree+layout `QSplitter` toward the layout
  view (`_PERFORMANCE_TREE_RATIO`, the pane can't fully vanish —
  non-collapsible by design, but ~3% reads as hidden) and applies a uniform
  `QGraphicsView` zoom (`ControllerLayoutView.set_zoom`, new method) to all
  three `ControllerLayoutView` instances. Toggling off restores the exact
  prior splitter ratios and resets zoom to 1.0 — verified by screenshotting
  the real `MainWindow` offscreen before/on/off and confirming "off" is
  pixel-identical to "before". A persisted preference and a dedicated
  fullscreen performance window remain open if this session-only slice
  proves insufficient in practice.

### MIDI controller emulation

Superseded by [issue #9](https://github.com/guillain/DJ-MIDI-Studio/issues/9)'s
"Controller MIDI emulator" RFI, which absorbs these four bullets into one
concrete spec: a software emulator reproducing a real controller's physical
layout, interactive buttons/pads/knobs, and LED/colour feedback, so a
mapping can be operated and previewed end to end with no hardware
connected. Sequenced into 5 phases/PRs after two research passes found it
bundles five subsystems with no existing precedent (reverse trigger-to-MIDI
resolution, drag/spin interaction, a real virtual MIDI output port, a
stateful simulation engine, multi-instance dock infrastructure) — too large
for one PR, same "one verified, tagged milestone at a time" discipline as
the DJ layout visual fidelity chantier.

- [x] **Phase 1 — single-instance discrete dry-run emulator** delivered in
  `v0.47.37-controller-emulator-phase1`: a `Controller Emulator` tool dock
  (same pattern as Live Monitor/MIDI Routing/MIDI Clock/Metronome) shows one
  controller's interactive schematic; clicking a pad/button flashes it and
  resolves what the currently loaded mapping binds that trigger to. Entirely
  dry-run — no MIDI sent anywhere yet. New reusable plumbing:
  `layout_view.draw_control_glyph()` (extracted verbatim from
  `ControllerLayoutView._draw_control_shape`, no behavior change) and
  `layout.reverse_lookup()` (the inverse of `catalog.lookup()`, needed to
  turn a clicked cell back into a raw MIDI trigger — static entries via
  direct scan, pad-bank entries via brute-force enumeration of
  `pad_lookup`'s bounded domain, which works for any bespoke formula without
  hand-inverting it). Deliberately does not extend `ControllerLayoutView`
  (a two-controller diff/audit widget with a tab bar and deck filter, not a
  fit for a single-controller interactive emulator) — a new sibling widget,
  `EmulatorLayoutView`, reuses the same free functions instead.
- [x] **Phase 2 — multi-instance dock infrastructure** delivered in
  `v0.47.38-controller-emulator-phase2`: `View → New Controller Emulator…`
  opens another independent emulator window at any time, each bound to its
  own controller (e.g. DDJ-XP2 + XDJ-XZ open side by side, verified by
  screenshot), replacing phase 1's single fixed dock entirely. Tracked in a
  new `MainWindow._emulator_docks: dict[str, QDockWidget]` (an instance id,
  not the fixed string key `_tool_docks` uses for the always-one
  Live Monitor/MIDI Routing/MIDI Clock/Metronome docks); closing an instance
  actually tears it down (`removeDockWidget` + `deleteLater()`), unlike the
  fixed docks' Close, which just hides a permanent singleton. Moved up from
  last in the original sequencing so phases 3–5 are written instance-scoped
  from day one instead of needing a retrofit. Which controllers had an
  emulator open persists across restarts (`emulator/open_controllers` in
  `QSettings`, replayed as new instances in `_restore_user_layout` before
  `restoreState()`) — but each instance's exact prior geometry/floating
  state is not restored, only the set of open controllers, since a
  dynamically created dock's `objectName` is a fresh random id every
  session (Qt's dock-state serialization only needs a stable name to
  reposition a dock *within* the current session).
- [x] **Phase 3 — continuous control interaction**: delivered as **"Controller
  Emulator phase 3 — continuous controls"** above (in "DJ layout visual
  fidelity" — the two chantiers converged once R1's real-position rendering
  reached the emulator). Drag-to-set knobs/faders/jog wheels, still
  display-only/non-resolving as planned (continuous controls remain
  deliberately out of catalog scope).
- [x] **Phase 4 — real virtual MIDI output port**: delivered, but simplified
  from the original plan — see **"Real MIDI sending from layouts (Phase R2
  / phase 4, scope widened)"** above. Rather than a new persistent
  `midi_io.VirtualMidiOutput` per emulator instance, `LiveSendControl`
  (`gui/live_send.py`) lets the user pick any existing system output port
  (real hardware, IAC, etc.) and sends via the same
  `session_player.send_control_info_entry()` primitive Controller Setup's
  own "Send once" button already used — proven, tested code, not a new
  virtual-port lifecycle to manage. Shipped across all three layout
  surfaces (Controller Emulator, By Channel/Deck/Controller, Controller
  Images), not just the emulator, per the widened request. A dedicated
  persistent virtual port may still matter for phase 5's stateful
  simulation (receiving real Serato output-direction MIDI to drive LED
  state), if that turns out to need it.
- [x] **Phase 5 — full stateful simulation**: slice 1 (toggle-state
  tracking for unambiguous `behaviour="toggle"` output-alias resolution)
  delivered — see **"Controller Emulator phase 5, slice 1 — toggle-state
  tracking"** above. **Slice 2 — pad-mode-page tracking**
  (`v0.47.67-emulator-pad-mode-tracking`): clicking a pad-mode-select
  button in an emulator instance (DDJ-XP2's PAD MODE 1–4, XDJ-XZ's HOT
  CUE/BEAT LOOP/SLIP LOOP/BEAT JUMP — the only controllers with such
  buttons in the catalog) lights it and records its mode per grid side
  (`ControllerEmulatorView._pad_mode`); subsequent pad clicks on that side
  resolve against that mode's bank via a `prefer_token` (a pad-variant
  name substring) threaded into `layout.pick_default_variant` instead of
  always the lowest-numbered mode. New Qt-free `gui/pad_mode.py` holds the
  per-controller `{button label: token}` table. Discrete-click only —
  DDJ-XP2's PAD MODE buttons double as modes 5–8 via double click,
  unreachable here. Cleared on controller switch, not persisted.
  **SHIFT-held state** followed in `v0.47.68-emulator-shift-state`:
  clicking a SHIFT cell latches an instance-wide `_shift_held` (lit while
  on) that makes an ambiguous cell resolve to its `+SHIFT` variant via a
  `prefer_shift` flag threaded into `pick_default_variant` alongside
  `prefer_token` (the two compose — SHIFT'd variant of the selected pad
  mode). A SHIFT `CONTROL_GEOMETRY` marker was added to XDJ-XZ (measured
  against its clean render) so it's clickable there too, not just
  DDJ-XP2. **The `selected`/`off` value-collision case** followed in
  `v0.47.69-emulator-radio-slot-state` — the roadmap's last-and-largest
  piece: an output mapping carrying a `selected` alias
  (`gui/output_state.is_radio_group`) is one member of a mutually-exclusive
  set sharing a `(deck_id, tag)` — every `auto_loop_specific_length` slot
  on a deck, where `selected` and `off` collide at raw value 0. Clicking
  one member records it in `ControllerEmulatorView._selected_slot` per
  group, lights it, un-lights the previously-selected sibling, and reports
  `[SELECTED: <tag> deck N slot M — siblings now 'off']`. Genuine per-slot
  state, not an on/off flip; still makes no claim about what the tag
  *means*. Handles the confirmed one-mutually-exclusive-set-per-deck-tag
  shape; a member in a pad-mode bank the emulator can't reach (e.g.
  DDJ-XP2's mode 5-8) still isn't click-reachable, same limitation as the
  pad-mode slice. **Phase 5 is now complete** for every case with a
  precedent in real exports.

### External tester feedback (2026-08)

Raised by an external tester (@padi_04) against a pre-`v0.47` build; reviewed
against the current tree and confirmed still open. Tracked as GitHub issues.

- [x] **Controller Setup — bulk-assign Section/Name to selected rows**
  ([#15](https://github.com/guillain/DJ-MIDI-Studio/issues/15)). Delivered in
  `v0.47.8-bulk-section-name`: `Set section for selected rows…` and `Set name
  for selected rows…` (with optional auto-numbering) act on the table
  selection and re-run the conflict check.
- [x] **Controller Setup — attach/upload a reference image from the UI**
  ([#16](https://github.com/guillain/DJ-MIDI-Studio/issues/16)). Delivered in
  `v0.47.11-reference-image`: `Attach reference image…` stores an absolute
  path (not copied into the repo), persisted in the session JSON, carried
  through `build_definition`/`generate_module_source`, and rendered by the
  Controller Images tab after `Apply now` (the viewer now resolves absolute
  paths as well as bundled filenames).
- [x] **Submit manually-created controller profiles to a community catalog**
  ([#17](https://github.com/guillain/DJ-MIDI-Studio/issues/17)). Delivered
  (minimal option) in `v0.47.12-controller-submission`: `Submit to community
  catalog…` in Controller Setup validates the draft, packages it as a
  versioned JSON profile (`catalog/community.py`, Qt-free), copies it to the
  clipboard, and opens a pre-filled `controller-submission`-labelled GitHub
  issue (payload inlined in the URL when short enough, else pasted from the
  clipboard). Contributor metadata via a small dialog; reference images are
  not submitted. A hosted endpoint, moderation pipeline, dedup, and a
  dedicated community-profile repo remain future work.
- [x] **Show only user-enabled controllers in the mapping tabs**
  ([#18](https://github.com/guillain/DJ-MIDI-Studio/issues/18)). Delivered in
  `v0.47.10-enabled-controllers`. The per-controller enable/disable already
  existed (Preferences → *Enabled plugins*, `catalog.set_enabled_plugin_ids`,
  `CONTROLLER_NAMES` served filtered); this adds the missing pieces —
  `View -> Show all controllers` escape hatch (persisted), `Enable/Disable all
  controllers` buttons in Preferences, a usage hint, and test isolation so the
  global filter no longer leaks between tests.
- [x] **Elements cut off at the default window size on macOS**
  ([#19](https://github.com/guillain/DJ-MIDI-Studio/issues/19)). Partially
  addressed in `v0.47.9-adaptive-window-size`: the first-run size is now
  derived from `screen().availableGeometry()` (preferred `1280x820`, scaled
  down for smaller screens, centered) instead of a fixed `1100x700`. Further
  addressed in `v0.47.22-controller-setup-scroll`: screenshotting the app at
  1100x700 (macOS, `QT_QPA_PLATFORM=cocoa`) found a concrete repro on
  **Controller Setup** — the "MIDI Output" panel's three columns (Send
  message / Playback / Pad modes) compressed below their contents' minimum
  size and overlapped, and the pad-mode grid clipped at the bottom. Fixed by
  wrapping the "MIDI input" + "MIDI Output" row in a `QScrollArea`, which
  enforces the row's real minimum size and shows a scrollbar instead of
  letting it overlap. Still open in case another view/macOS version clips
  differently — the reporter's affected view + macOS version + screenshot
  would confirm whether this was the same one or a second panel remains.
  Follow-up in `v0.47.40-controller-setup-input-height`: the maintainer
  asked for "MIDI input" to match "MIDI Output"'s height in that row — it
  was pinned to its own content height via `AlignTop` while the taller
  "MIDI Output" panel grew past it. Removed `AlignTop` and let the port
  list grow into the freed space (stretch factor, dropped the old 90px
  height cap), so both panels now share the row's height.
  `v0.47.70-dashboard-scroll-clipping`: a proactive audit (offscreen
  `MainWindow.grab()` at 1280x820 / 1000x650 / 900x600, every tab + tool
  dock — being the tester rather than waiting on the reporter) found a
  second concrete repro: the **Dashboard**'s "Controller overview" card
  (a controller photo + catalog/file stats + Channel/Controller/Images
  drill-down buttons) is tall, and below ~750px window height its bottom
  — the drill-down buttons especially — fell off the visible area with no
  scroll, and the stats text overlapped the shrunk photo. Same fix as
  Controller Setup: wrapped the whole `IntroductionView` in a
  `QScrollArea` (`widgetResizable`, no frame), dropped the trailing
  `addStretch` (the scroll area stretches the content itself), and
  lowered the card photo's minimum height 220→170 so the default size
  still fits without a scrollbar. The same audit also caught the **MIDI
  Routing** dock's route-controls row (5 buttons — Add route / Remove
  selected / Edit transform… / Refresh MIDI ports / Start routing) in a
  `QGridLayout` clipping "Start routing" when the dock is *docked* at a
  narrow width; fixed the same way in `v0.47.72-routing-dock-scroll`
  (wrapped `MidiRoutingView`'s content in a `QScrollArea` — `_clock_panel`
  is reparented out via `take_clock_panel()` so it's unaffected; the
  scroll viewport is styled transparent so the scoped DJ theme still
  paints). A follow-up sweep at the same three sizes (`v0.47.73-controller-
  selector-scrollbar-squash`) found one more, not a clipped-and-unreachable
  case this time but a paint-corruption one: `ControllerLayoutView`'s own
  DDJ-XP2/XDJ-XZ tab strip sits in a `QScrollArea` whose height is fixed
  once, at construction, to the tab bar's `sizeHint()` height with no
  allowance for the horizontal scrollbar `ScrollBarAsNeeded` can later show.
  By Deck's extra deck-filter combo narrows that row just enough at 900x600
  (docked) that the scrollbar *does* appear — and since no height was
  reserved for it, it steals its space from the viewport instead, squashing
  the tab bar into an unreadable sliver with the scrollbar painted across
  its bottom half. Fixed by adding the horizontal scrollbar's own
  `sizeHint()` height to the reserved total unconditionally, so the tab bar
  always gets its full natural height whether or not the scrollbar ends up
  visible. Confirmed harmless at 1280x820 (no scrollbar shown, identical
  look) and on By Channel/By Controller (narrower row, so already fine
  before this fix). Every mapping tab and tool dock now scrolls, rather
  than clips or paints over itself, at any window size checked so far —
  written as a standing claim, not a closed one: the audit technique itself
  (offscreen `MainWindow.grab()`) is proactive but not exhaustive.
  Two more findings while widening the audit to floating docks and more
  window sizes, both fixed in `v0.47.81-controller-setup-draft-overlap`:
  first, a proactive sweep of the mapping tabs and every tool dock (docked
  *and* floating: Live Monitor, MIDI Routing, MIDI Clock, Metronome, a
  Controller Emulator instance) at 1280x820/1000x650/900x600/700x500/
  500x400/320x240 confirmed the standing claim above still holds at every
  one of those — including floating-dock variants, not previously checked
  — with one exception: at 500x400 and smaller, Controller Setup's "Draft"
  panel (the hint text above the Session/Import/Apply toolbar) visibly
  overlapped the toolbar underneath it, unreadable garbled text rather than
  a clean clip. Root cause, confirmed by geometry: the name row, "Draft"
  panel, and "MIDI input"/"MIDI Output" row sat directly in the tab's
  top-level layout with no scroll protection of their own (only the MIDI
  input/Output row's *inner* content had one, from the original fix
  above) — at these sizes the tab's aggregate content height exceeds the
  window, and with nothing to fall back on Qt compresses every sibling,
  including "Draft", below its `minimumSizeHint` to fit. A squeezed QLabel
  doesn't clip cleanly; it keeps painting its full wrapped text inside a
  near-zero-height rect, which is what produced the overlap (the Draft
  `QFrame` fell from its 120px `minimumSizeHint` to 61px at 500x400 and
  16px at 320x240). Fixed by giving the name row + "Draft" + "MIDI
  input"/"MIDI Output" their own `QScrollArea` (`header_scroll`) ahead of
  the results table — deliberately *not* the whole tab: a first attempt
  wrapping everything, matching the Dashboard/MidiRouting precedent,
  regressed the common case instead, because `self._table`'s stretch=1
  Expanding policy (so it can shrink below its own sizeHint to fit
  whatever room is left) has no equivalent once nested in a scroll area —
  `QVBoxLayout.sizeHint()` just sums every child's sizeHint with no idea
  the table would gladly take less, and a `widgetResizable` `QScrollArea`
  holds its content at that inflated sizeHint rather than shrinking it,
  even well above the true `minimumSizeHint`; verified this pushed
  row-action buttons off-screen at 1280x820, a size confirmed fine before.
  Scoping the scroll area to just the header region (no elastic child of
  its own) sidesteps that gap entirely. A second attempt, en route to this
  fix, also found and fixed a subtler version of the same class of Qt
  quirk: nesting the *existing* MIDI input/Output `QScrollArea` inside the
  *new* header one made the outer one under-request height (a
  `QScrollArea`'s own `sizeHint()` does not track a `widgetResizable`
  content widget's `sizeHint()` the way a plain widget's does), so it was
  flattened to a single scroll level — the MIDI input/Output row's plain
  container joins the name row and "Draft" directly under one
  `header_scroll` — plus a small `_AutoSizeScrollArea` subclass (later
  extracted into the reusable `gui/scroll_utils.AutoSizeScrollArea`, see
  `v0.47.82` below) overriding `sizeHint()` to actually return the content's,
  so the header region gets
  the room it deserves instead of Qt's default under-estimate (verified:
  without it, 1280x820 regressed again, cutting off "PAD 7"/"PAD 8" and the
  row-action buttons that were visible before any of this). Confirmed via
  geometry (Draft's frame height stays at/above its `minimumSizeHint` at
  every size from 1280x820 down to 320x240) and screenshots (no more
  overlap at 500x400/320x240; 1280x820 renders complete, matching the
  pre-fix baseline almost exactly — one row of the MIDI Output panel now
  needs a small internal scroll instead of fitting outright, an accepted
  trade-off given the alternative). Second, the docked MIDI Routing panel
  and its floating-dock variant both still clip the route-controls button
  row's last button ("Start routing") at narrow widths — but confirmed,
  this time by actually scrolling it, to be the *same* already-accepted
  design from the original MIDI Routing fix (a working, if not obviously
  discoverable, horizontal scrollbar at the bottom of the panel), not a
  new regression — left as-is.
  `v0.47.82-tool-dock-titlebar-clipping`: a new failure mode, worse than a
  squeeze. Re-screenshotting every tool dock *docked* at narrow widths
  (700x500, By Controller tab) found Live Monitor, MIDI Clock, and
  Metronome's Undock/Close title-bar buttons had vanished entirely — not
  clipped text, the whole dock's *geometry* extended past the window's
  right edge, taking its own title bar (`MainWindow._build_dock_title_bar`,
  built independently of the dock's body content) out of view with it.
  MIDI Routing's title bar survived the identical repro. Root cause: when a
  dock's real minimum width (driven entirely by its body — MidiClockView/
  MetronomeView/LiveMonitorView had no scroll protection at all, unlike
  MidiRoutingView by this point) plus the central widget's own minimum
  exceeds the window, `QMainWindow` doesn't shrink either below its floor —
  it lets the dock's geometry extend past the window's edge instead, a
  distinct Qt quirk from the compression/overlap bugs fixed above. Fixed by
  wrapping each of the three docks' content in a `QScrollArea` (`live_monitor.py`'s
  `top_row` needed the new `AutoSizeScrollArea` since its `_log` table is an
  elastic sibling in the same layout — a plain `QScrollArea`'s `sizeHint()`
  doesn't track a `widgetResizable` content widget's, the same lesson
  Controller Setup's `_AutoSizeScrollArea` had already learned, so that
  class was extracted into a shared `gui/scroll_utils.AutoSizeScrollArea`
  and both call sites now import it; `midi_clock_view.py` and
  `metronome_view.py` had no elastic sibling, so a plain `QScrollArea`
  sufficed for those two). New regression test,
  `test_tool_dock_geometry_never_extends_past_the_window_edge`
  (`tests/test_main_window.py`), verified failing on pre-fix source
  (`755 <= 700` assertion failure) before confirming the fix.
  `v0.47.91-controller-images-toolbar-clipping`: continuing the audit
  after the controller-geometry precision pass (`v0.47.90` above) found
  this tab's own toolbar row -- controller picker, zoom/docs buttons,
  both checkboxes, the live-send port picker -- had never been covered
  by any earlier issue-#19 pass, unlike Controller Setup/Dashboard/MIDI
  Routing/the three tool docks. Below ~1000px window width every label
  silently truncated character-by-character ("Reset zoom" -> "eset
  zoo", "Live send: off" vanishing entirely at 320x240) instead of
  showing a scrollbar. Fixed with a `QScrollArea` wrapping the row,
  height fixed to the row's own `sizeHint()` read once before any
  narrowing (not `scroll_utils.AutoSizeScrollArea` this time -- an
  initial attempt with it introduced a real regression, over-reporting
  the row's height enough to open a visible gap above it at *every*
  window size, not just the narrow ones being fixed; caught by
  re-screenshotting before shipping, the same discipline the
  controller-geometry work above had just re-learned the hard way).
  `AutoSizeScrollArea`'s dynamic tracking exists for a sibling whose
  height actually varies (Live Monitor's `top_row`); this row's content
  never does, so a plain fixed height is simpler and correct here. New
  regression test in `tests/test_controller_image_view.py` asserts the
  row's height stays constant across a width change and that a
  horizontal scrollbar engages once the content doesn't fit.
  `v0.47.92-controller-setup-row-buttons-clipping`: the same audit
  extended to `ControllerLayoutView`'s own `controls_layout` (the
  controller tab strip + deck filter + live-send port picker +
  "Controller photo" checkbox shared by By Channel/By Deck/By
  Controller) and to Controller Setup's `row_buttons` (Delete selected
  row(s) / Add row / Set section for selected rows… / Set name for
  selected rows…) -- both had the identical gap, and both squeezed
  their labels illegible (Controller Setup's four buttons fully
  *overlapped* each other at 320x240) rather than scrolling. Same fix
  both times: a `QScrollArea` with a fixed height read from the row's
  own `sizeHint()`. `controls_layout` had one added wrinkle worth a
  design note for future rows like it: it already contained its own
  inner `self._controller_scroll` (the tab strip's `v0.47.73` fix), and
  TODO.md's own issue-#19 history flags "a scroll area whose sole
  content is another scroll area" as a real under-sizing pitfall in
  this codebase (Controller Setup's `header_scroll`/`io_scroll` regression
  above) -- confirmed *not* the same shape here, since the outer scroll
  area's content is a `QWidget` with four siblings, only one of which is
  itself a scroll area, not a direct scroll-in-scroll nesting. New
  regression tests in `tests/test_layout_view.py` and
  `tests/test_controller_setup.py`, same shape as `v0.47.91`'s.
  `v0.47.94-controller-emulator-dock-clipping`: widened the same audit to
  the Controller Emulator dock (`controller_emulator.ControllerEmulatorView`)
  -- created dynamically via `MainWindow._create_emulator_instance`, not one
  of the three fixed tool docks `v0.47.82` covered, so it had never been
  checked against this bug class. Confirmed via geometry (the same technique
  `test_tool_dock_geometry_never_extends_past_the_window_edge` uses, not a
  screenshot this time): at a 550px-wide window this dock's
  `minimumSizeHint` (305 wide, driven by its combo/checkbox/live-send row
  plus the schematic `QGraphicsView`) pushed its right edge to 581, clipping
  its own title bar (Undock/Close, built by
  `MainWindow._build_emulator_dock_title_bar`) along with it -- the same
  "aggregate minimum exceeds the window, `QMainWindow` lets the dock overflow
  instead of shrinking" failure as `v0.47.82`'s three docks, since
  `ControllerEmulatorView` had no scroll protection in its own content at
  all. Fixed the same way as `MidiClockView`/`MetronomeView`: wrapped the
  whole content (controller combo, "Controller photo" checkbox,
  `LiveSendControl`, the schematic view, the status label) in a plain
  `QScrollArea` (`widgetResizable`, no frame), dropping the reported minimum
  to 238 wide and letting the dock shrink to fit at 550px and above.
  A smaller residual overflow remains below ~500px, same as the three fixed
  tool docks' own unchanged behavior at their 320x240 floor -- not a
  regression introduced by this fix, the established floor every tool dock
  in this app already has. New regression test,
  `test_controller_emulator_dock_geometry_never_extends_past_the_window_edge`
  (`tests/test_main_window.py`), bisected to the tightest width (550) that
  isolates the regression -- 600px was already clean before the fix --
  verified failing pre-fix (`581 <= 550` assertion failure) before confirming
  the fix, same discipline as `v0.47.82`'s own test.
- [x] **Controller docs/assets reorg + three new controller materials**
  (`v0.47.95-controller-assets-reorg`) — the maintainer supplied a flat
  top-down MIDI Message List PDF for DDJ-FLX4 (previously blocked on having
  none at all), a real 14-page MIDI-capable Hercules doc replacing the old
  2-page marketing product sheet, and complete artwork + MIDI Message List
  PDFs for three brand-new candidates from issue #12 — DDJ-REV5, DDJ-800,
  and Native Instruments Traktor Kontrol S2 MK3 — plus asked for `assets/`
  and `docs/controllers/` (previously split, the split itself a long-standing
  source of friction for anyone bundling a new controller's files) to be
  merged into one `controllers/<slug>/` directory per controller holding
  everything for it (`reference.png`/`reference-midi.png`/its source PDF),
  with a reserved `controllers/custom/` for Controller Setup exports.
  Mechanical but wide-reaching: every catalog module's `reference_image`
  (now `"<slug>/reference.png"`), `controller_image_view.py`'s
  `ASSETS_DIR`/`DOCUMENTS_DIR` (merged into one `CONTROLLERS_DIR`, fixing a
  latent bug along the way — `image_variants()` derived the `-midi` sibling
  by string-manipulating just the filename stem, silently discarding the new
  per-controller subdirectory until fixed to preserve `p.parent`),
  `layout_view.py`/`introduction_view.py`'s re-exported `ASSETS_DIR` import,
  `codegen.py`/`controller_setup.py`'s custom-export path (now
  `reference_image='custom/<filename>'`, so a manually-copied bundled image
  actually resolves under the new `custom/` directory instead of a stale
  flat-`assets/controllers/` instruction), `scripts/build.sh`'s two
  `--add-data` lines (merged into one for `controllers`), `main_window.py`'s
  Help-menu document list (gained a DDJ-FLX4 entry now that it has a PDF),
  and every test asserting an old bundled path. `controllers/README.md`
  (moved and rewritten from `docs/controllers/README.md`) documents the new
  layout and lists the three new candidates as "no catalog module yet" —
  this PR is the file reorg and material intake only, not the catalog
  transcription work itself, which stays its own one-controller-at-a-time
  chantier per this project's established discipline (issue #12). DDJ-FLX4's
  new PDF and the replaced Hercules doc are similarly just archived here,
  not yet cross-checked against the existing catalog data (tracked under
  issue #11, same as the other conservative profiles). CLAUDE.md's and this
  file's own historical narrative (the extensive `assets/controllers/...`/
  `docs/controllers/...` path mentions describing exactly what existed in
  past versions) is deliberately left as-is — accurate for what was true
  then, per this file's own "Delivered work retained as historical record"
  rule — while `gui/geometry.py`'s per-controller measurement notes and the
  other in-code docstrings *were* updated to the new paths, since those are
  live pointers meant to help a future contributor actually re-open the
  referenced file, not a historical chronicle.
- [x] **DDJ-REV5 catalog module** (`v0.47.96-ddj-rev5-catalog`, issue #12) —
  the first of the three new candidates from the controller-assets reorg PR
  (`v0.47.95`) to get an actual catalog module, one controller at a time per
  this project's established discipline. DDJ-REV5 is a four-deck flagship
  controller — the "New candidates" backlog line above had guessed "two-deck
  battle controller" before an official MIDI Message List PDF existed; that
  was wrong, corrected once the real PDF (`controllers/ddj-rev5/ddj-rev5-midi-message-list-e1.pdf`,
  maintainer-supplied) was available to transcribe from.
  Structurally close to DDJ-1000/DDJ-FLX10: one MIDI channel per deck (1-4)
  for DECK-section controls, a shared channel 7 for BROWSE/global MIXER
  controls, channels 5/6 for its two FX units, and eight pad channels (four
  decks x on/+SHIFT) for the performance-pad bank. Transcribed: 14 DECK
  transport/loop buttons (PLAY/PAUSE, CUE, TEMPO RANGE, KEY LOCK, SYNC, BPM
  TRANSITION SELECT/START, LOOP 1/2X, LOOP 2X, SLIP, CENSOR, KEY -/+, STEMS)
  plus its 4 pad-mode-select buttons (HOT CUE/ROLL/SAVED LOOP/SAMPLER MODE);
  BROWSE and BACK; 6 FX buttons (FX1-1/2/3, FX2-1/2/3) plus BEAT </> (same
  Data1 on both FX1 and FX2 channels); and 3 MIXER controls (HEADPHONES CUE,
  spanning all 4 deck channels like DECK-section entries; CROSSFADER
  REVERSE; SHIFT). The 8-pad grid uses a bespoke `_pad_lookup` (like
  DDJ-1000/DDJ-FLX10's), but a different note-to-bank formula verified
  directly from this PDF's own PERFORMANCE PADS group: 8 named modes (HOT
  CUE, ROLL, SAVED LOOP, SAMPLER, PITCH PLAY, PIANO PLAY, STEMS, SCRATCH
  BANK) each occupying a 16-note block, of which only the first 8 notes are
  real pad positions — `mode, pad = divmod(note, 16)` with `pad >= 8`
  rejected, not DDJ-1000/FLX10's `divmod(note, 8)` shape.
  Deliberately excluded rather than guessed, each for its own documented
  reason (see `catalog/ddj_rev5.py`'s own module docstring for the full
  writeup): every "+SHIFT <control>" DECK-section variant (real per the PDF,
  but matching DDJ-1000/DDJ-FLX10's own established precedent of never
  modeling those as separate entries, rather than introduce a third
  catalog with a different shape); AUTO LOOP (the PDF's own Data1/Data2
  columns for its input and MIDI-OUT rows disagree — 0x05 in vs 0x04 out —
  in a way the extracted table text doesn't resolve cleanly); STEMS SOLO and
  BPM TRANSITION BAR ("Indicate"-only rows, LED output with no press input,
  same category as DDJ-XP2's excluded MIDI-OUT section); the STEMS
  +VOCAL/+MELODY/+BASS/+DRUMS sub-triggers and the PDF's "VOCAL/PAD1"
  through "DRUMS/PAD4" block (these land on the pad channels at Data1 values
  — 72-75, 88-91, 104-107, 120-123 — that don't fit the 8-mode grid formula
  above: 72, for instance, falls mid-way through the PITCH PLAY MODE block
  rather than at a valid pad position, and the PDF's own figure numbering
  doesn't disambiguate what these represent without the physical device or
  its diagram); DECK1/3 and DECK2/4 deck-pair select and LOAD (each sends a
  multi-message sequence — switch one deck off, another on — rather than one
  simple trigger, the same reason DDJ-1000/DDJ-FLX10 already exclude the
  equivalent DECK SELECT function; LOAD's per-deck Data1 assignment was also
  not unambiguously orderable from the extracted PDF table); and three
  2/3-position slide switches (MIC OFF/ON/TALKOVER, AUX LINE/PORTABLE,
  INPUT SELECT), each sending a *pair* of NOTE messages per position rather
  than the catalog's one-trigger-per-name model.
  31 static entries + the 8-mode/8-pad grid, verified with dedicated tests
  (`tests/test_catalog.py`, `tests/test_catalog_registry.py`) including a
  spot-check that every one of the ambiguous "USER MODE" pad notes above
  resolves to no match, and a static-entries duplicate-trigger check.
  Field-verification against real hardware remains open, same status as
  every other PDF-transcribed profile (issue #11).
- [x] **DDJ-800 catalog module** (`v0.47.97-ddj-800-catalog`, issue #12) —
  the second of the three new candidates from the controller-assets reorg
  PR to get a catalog module. Also structurally close to DDJ-1000/DDJ-
  REV5: one MIDI channel per deck (1-4) for DECK-section controls, a
  shared channel 7 for BROWSE/global MIXER controls, channel 5 for its
  single FX unit, and eight pad channels (four decks x on/+SHIFT).
  Transcribed: 19 DECK transport/loop/search/memory buttons (PLAY/PAUSE,
  CUE, MASTER TEMPO, BEAT SYNC, KEY SYNC, TEMPO RANGE, LOOP IN/OUT,
  RELOOP/EXIT, QUANTIZE, SLIP, SLIP REVERSE, SEARCH </>, MEMORY, DELETE,
  CUE/LOOP CALL </>, SHIFT) plus 4 pad-mode-select buttons (HOT CUE/PAD
  FX/BEAT JUMP/SAMPLER MODE); BROWSE, BACK, VIEW; 4 COLOR FX buttons (on
  the shared channel 7, not the dedicated FX channel) plus BEAT </> and
  BEAT FX ON/OFF (on channel 5); and 3 MIXER controls (HEADPHONES CUE
  spanning all 4 deck channels; MASTER CUE; LINE/PHONO SW, unlike every
  other entry here limited to channels 1/2 only per the PDF's own "1/2"
  condition column — DDJ-800 is a 2-channel mixer even though its DECK
  section addresses 4 channels for a 4-deck workflow). The 8-pad grid
  reuses a different bespoke formula again, verified directly against the
  PDF: 8 named modes (HOT CUE, PAD FX 1, BEAT JUMP, SAMPLER, KEYBOARD, PAD
  FX 2, BEAT LOOP, KEY SHIFT) each occupying a full 16-note block with
  *no* gap this time — `mode, rest = divmod(note, 16)` then
  `page, pad = divmod(rest, 8)`, covering the entire 0-127 Data1 range
  with both PAGE 1 and PAGE 2 states modeled per mode, unlike DDJ-REV5's
  grid (half-empty blocks) or DDJ-1000/FLX10's (`divmod(note, 8)`, no
  paging at all).
  Deliberately excluded, each for its own documented reason (see
  `catalog/ddj_800.py`'s module docstring): every "+SHIFT <control>" DECK
  variant (same established precedent as DDJ-1000/DDJ-FLX10/DDJ-REV5);
  LOAD (each of the two physical buttons sends a different trigger
  depending on which deck is currently selected on that side, not one
  deterministic value per button, same reasoning as DDJ-REV5's own
  LOAD/DECK-select exclusion); MIC OFF/ON and INPUT SELECT (each sends a
  *pair* of NOTE messages per switch position, not one clean trigger,
  same pattern DDJ-REV5 excluded its slide switches for); CROSSFADER and
  CH FADER "Fader Start" messages (edge-triggered NOTEs fired when the
  *continuous* fader crosses zero — an emergent trigger from analog fader
  movement, not a discrete press); FX SELECT and CH SELECT (encoder
  rotations stepping through named values, continuous, out of scope); and
  the pad grid's PAGE 1/PAGE 2 switch buttons themselves (the PDF's table
  layout for that row couldn't be reliably machine-extracted — a footnote
  describes two simple buttons, but the extracted text showed values that
  don't resolve to that description without the source image or hardware
  to check against; the pad grid below still models both pages for every
  named mode from their own unambiguous rows, so this only means the
  switch buttons aren't independently catalogued).
  A handful of values (VIEW, LINE/PHONO SW, COLOR FX, HEADPHONES CUE, and
  several pad-grid notes) were independently spot-checked against the raw
  extracted PDF text before shipping, on top of the module's own
  Fig.-callout-cross-referencing methodology.
  Field-verification against real hardware remains open, same status as
  every other PDF-transcribed profile (issue #11).
- [x] **Visually differentiate a loaded Serato vs Traktor mapping**
  (`v0.47.98-software-visual-differentiation`, issue #121) — until now, the
  only place the app ever named which software a loaded file belonged to
  was a one-time `QInputDialog` shown at `File -> Open`; after that, the
  window title stayed a static `"DJ MIDI Studio"` and the Dashboard's
  `Loaded file: <name> (<N> control(s))` label never mentioned it either,
  while the Dashboard's own description text was hardcoded to "Serato MIDI
  mappings" — actively wrong once a Traktor file was open. Now: the window
  title becomes `DJ MIDI Studio — <file> [<software>]` once a mapping
  loads; the Dashboard's loaded-file line gains a bold, colored software
  badge next to it (`IntroductionView._software_badge_label`) — a fixed
  per-software light/dark color pair (`_SOFTWARE_BADGE_COLORS`, Serato
  orange / Traktor teal, restyled live on a theme switch the same way the
  MIDI-availability labels already do); and the description text is
  software-neutral when nothing is loaded and names the loaded software
  once one is (`IntroductionView._update_description`). An unknown/future
  software plugin falls back to the theme's own neutral `hint_text` shade
  rather than guessing a color. Verified by screenshotting the real running
  `MainWindow` (not just trusting the code) after loading both a real
  Serato fixture and a synthetic Traktor NML sample, in both light and dark
  theme, per this project's "don't build visual features blind" discipline
  — caught nothing wrong, but confirmed the badge legible against both
  backgrounds and the title/description text exactly as intended before
  shipping. Out of scope, tracked separately: anything about the
  *correctness* of what each software's plugin actually parses/exports
  (issue #122).

### One-click controller "Sync" / initialization

Proposed by the maintainer (2026-09-19); scoped and delivered 2026-10-01
(`v0.48.26-controller-sync`, see below).

- [x] A single button/action ("Sync") that, on press, automatically sends a
  pre-recorded set of MIDI messages to every MIDI controller, to bring them
  into a known/initialized state.

Source, verbatim: *"elle permettra avec un seul bouton d'initialiser tous
les contrôleurs midi. Initialiser: envoyer les jeux de notes qu'on avait
pré-enregistré automatiquement aux contrôleurs MIDI dès qu'on appuie sur
'sync'."*

Closest existing building block: Controller Setup's `MIDI Output` panel
already has a **"Replay recorded session"** button
(`ControllerSetupView._on_replay_recorded_session_clicked`,
`midi_io.replay_midi_events`) that sends a captured/learned set of MIDI
events to one selected output port. This proposal reads as generalizing
that from "one Controller Setup session, one port, manually triggered" to
"one global action, every connected controller, one click" — but that
reframing raises open questions that need answering together before this
can become a real phase:

- Where do the "pre-recorded note sets" live per controller — a new field
  on `ControllerDefinition`, a separate init-sequence file per `controllers/<slug>/`,
  or a session recorded through Controller Setup the same way a mapping
  profile is today?
- Is "Sync" one MIDI output port, or does it fan out to every open/known
  output port at once (and if the latter, how does it know which recorded
  set belongs to which physical controller when several are connected)?
- Where does the button live — the toolbar, the Dashboard, a new
  Preferences toggle to auto-run it at startup, or Live Monitor?
- Is this meant to restore controller LED/display state after Serato
  overwrote it, force a controller into a specific mode bank, or something
  else — the answer changes what "initialize" should actually send.

Resolved with the maintainer before building: **one recorded set per
controller, stored in Preferences** (`PluginPreferences.controller_sync_sets`),
and the button lives **both in the menu bar** (`⟳ Sync`, beside the
Preferences gear) **and in Live Monitor**. It fans out to every controller
that has a set and looks connected — the set's recorded port first, then a
case/punctuation-insensitive name match against the available output ports —
so the "which set for which device" question is answered by the set's own
controller name/port. What a set sends is whatever the user recorded, so the
"what does initialize mean" question stays the user's call per controller.

- [x] **Preferences dialog redesigned into General/Plugins tabs**
  (`v0.48.5-preferences-tabbed-layout`) — the
  "Enabled plugins" checklist grows with every new controller or software
  plugin (11 controllers and counting) and was pushing the whole dialog
  taller with each addition, on top of an already-tried-and-reverted
  two-column layout. Split `PreferencesDialog` (`gui/preferences_dialog.py`)
  into a `QTabWidget`: **General** (theme, detection, log level/path,
  routing/trust/auto-start-live-monitor checkboxes) and **Plugins** (the
  checklist plus enable/disable-all buttons, wrapped in its own
  `QScrollArea` so the list can keep growing without resizing the dialog).
  Verified by screenshotting the real running dialog on both tabs,
  including scrolled to the bottom of the Plugins list, before shipping —
  per this project's "don't build visual features blind" discipline.
  `tests/test_preferences_dialog.py` needed no changes (it exercises
  preference save/load behavior, not widget layout).

### Next phases to define

Agreed plan to finish the backlog (2026-10-25). Almost everything left waits on
external input, not code, so the order is: gather the input, implement, then
close what can't be unblocked here.

1. **Phase 0 — housekeeping**: this roadmap status, and the issue #19 re-audit
   on macOS (`v0.48.143-library-side-panel-width`). Done.
2. **Phase 1 — maintainer captures** (own hardware/software, one sitting;
   tracked in #356):
   - Serato: MIDI-learn Play/Cue/Sync (decks 1-2, optionally hot cues 1-8) on
     the CMD LC-1 or the IAC bus, then export the XML — unblocks #194.
   - Traktor Controller Manager: an empty Generic MIDI device export, then
     before/after exports around one added command (a button, a fader) and one
     changed setting — unblocks #233 and creating `.tsi` bindings.
   - Traktor: import a `.nml` exported by this app (*Import Playlist*). A
     5-track test file is ready: `Exports/djmidi-import-test.nml` in the
     workspace (playlist `DJMIDI import test`).
   - rekordbox: a real mapping CSV (exported, or bundled in the app) — unblocks
     the rekordbox plugin. **Done 2026-10-25** from the 67 CSVs bundled in
     rekordbox 7: format decoded and cross-checked against the PDF-based
     catalogs, see `software/rekordbox/README.md`. A user-customized export
     is still useful for writing, not for reading.
   - DDJ-XP2: press 1/2X and 2X (plain and SHIFT) with the Live Monitor open —
     rekordbox's bundled CSV says notes 18/19, the official PDF and the
     catalog 16/17.
   - VirtualDJ: a real definition + mapping file pair — unblocks its plugin.
     2026-12-22: VirtualDJ 8.5 is now installed on the maintainer's Mac, but its only mapper is an empty
     custom one (`<mapper device="SIMPLE_MIDI_0_0" … />`) and Devices/ is empty: still no real pair.
     Its `database.xml` (10,907 tracks) is real: `Bpm` = seconds per beat, now read for BPM/key
     suggestions (`library/virtualdj_library.py`).
   - ~~CMD LC-1: a flat top-down photo — geometry.~~ Already shipped in
     `v0.48.47-cmd-lc-1-images` (photo + 52 markers); this entry was stale.
   - CMD Micro jog CC and CMD Studio 4a jog / pitch-fader messages, via Live Monitor (see the 2026-11-10
     finding: the Studio 4a's pitch bend is bound as a fader in Traktor, #442). 2026-12-22: Mixxx's maintained
     mappings agree with the maintainer's Traktor export (Studio 4a: jogs CC 26 ch 1/3, CC 58 ch 2/4, pitch bend =
     "Pitch Slider"; Micro: jogs CC 17/33 ch 1, value - 64), so both jogs now turn on screen (gui/jog.py); the
     hardware check only confirms them. 2026-12-23: every documented knob and fader (continuous_controls) now
     follows the real one on the emulators, the Studio 4a's Pitch Bend pitch faders included (gui/live_values.py). The Designer
     holds Pitch Bend faders too (atelier/surface.PITCH_BEND), so the Studio 4a's surface has its pitch faders.
3. **Phase 2 — implementation**, one PR and tag each: #194 converter (Play/Cue/
   Sync/hot cues only, everything else refused), #233 decision, rekordbox
   (read-only, **done** in `v0.48.144-rekordbox-mapping-plugin`) and
   VirtualDJ plugins, CMD Micro / Studio 4a jogs.
4. **Phase 3 — close what depends on others**. **Done 2026-10-29**: #11 and
   #12 labelled `help wanted` with the community-submission route explained;
   #13 closed (MIDI 2.0, YAML and the advanced plugin API have no trigger or
   requirement — see [Future MIDI API extensions](#future-midi-api-extensions));
   its hardware leftover (CMD Micro / Studio 4a jogs) and every remaining
   phase 1 capture are tracked in #356.
5. **Phase 4 — new features, agreed 2026-10-30** (no hardware needed to build
   them; one PR and milestone tag each, in this order):
   1. Place controls on a photo for any profile without geometry (#363).
      **Done** in `v0.48.149-profile-geometry-editor`.
   2. Guided profile verification through the Live Monitor (#364) — also the
      community route for #11. **Done** in `v0.48.150-profile-check`.
   3. Mixxx mapping plugin, read-only, from its documented format and real
      public mappings (#365) — possibly seeds non-Pioneer library profiles (#12).
      **Done** (read-only) in `v0.48.151-mixxx-plugin`; it surfaced #372.
   4. Live set mode: set preparation on the Stage Mode screen (#366).
      **Done** in `v0.48.152-stage-set`.
   5. MIDI macros step 2: toggles, scene conditions, wait for a press (#367).
      **Done** in `v0.48.153-macros-step2`.
   6. Per-controller MIDI remapper layer over the existing routing (#368).
      **Done** in `v0.48.154-midi-remapper`.
6. **Phase 5 — new features, agreed 2026-10-30** (no hardware needed; one PR
   and milestone tag each, in this order):
   1. Community submissions become PRs: a maintainer labels the issue, a
      workflow validates the JSON and opens the PR (unblocks #11/#12 without
      the maintainer owning the devices). **Done** in
      `v0.48.161-community-submission-pr`.
   2. Copy a deck's mappings onto another deck (channel shift, preview, one
      undo step, the 10x copies kept consistent). **Done** in
      `v0.48.162-deck-copy`.
   3. Next-track suggestions in Stage Mode's set panel (compatible BPM/key
      from the library). **Done** in `v0.48.163-stage-suggestions`.
   4. Live Monitor session export (`.mid` / CSV). **Done** in
      `v0.48.164-monitor-midi-export` (CSV already existed).
   5. Mapping snapshots: named versions compared with the mapping diff.
      **Done** in `v0.48.165-mapping-snapshots`.
   6. Accessibility audit (keyboard, accessible names, contrast) with a test.
      **Done** in `v0.48.166-accessibility`: ~20 icon-only buttons had no
      name; focus and contrast already passed.
   7. Music Library at 85k tracks: measure, then cut the open/filter time.
      **Done** in `v0.48.167-library-speed` (open 5.8 s → 1.2 s).
   8. Generate a Mixxx mapping from a controller profile (documented Mixxx
      control names, picked per button). **Done** in
      `v0.48.168-mixxx-export`.
   - Not scheduled: macOS signing/notarization (waits on the maintainer's
     Apple Developer account), Windows signing. Rejected: writing undocumented
     proprietary binary formats (Serato cue points, rekordbox `export.pdb`).

7. **Phase 6 — new features, agreed 2026-10-30** (no hardware needed; one PR
   and milestone tag each, in this order):
   1. BPM/key analysis on a worker thread (the window no longer freezes
      for each track). **Done** in `v0.48.169-background-analysis`.
   2. Propose an order for a prepared set (mix-path engine, before/after,
      never applied without confirmation). **Done** in `v0.48.170-set-order`.
   3. Per-track notes shown on stage. **Done** in `v0.48.171-stage-notes`.
   4. Performance budget for the library benchmark in CI. **Done** in
      `v0.48.172-perf-budget` (operation counts, not seconds).
   5. Export every smart playlist at once (Serato crates / Traktor).
      **Done** in `v0.48.173-export-smart-playlists`.
   6. Interactive cheat sheet as a standalone web page. **Done** in
      `v0.48.174-cheat-sheet-web` (also re-measured the DDJ-XP2 pads).
   7. Software plugin kit: guide, contract tests, example plugin. **Done**
      in `v0.48.175-plugin-kit`.
   8. A third interface language. **Done** in `v0.48.176-german`
      (German; a native speaker's review is welcome).

8. **Phase 7 — overnight brainstorm batch, 2026-11-04** (#403–#410, one PR, a
   tag each, `v0.48.179`–`v0.48.186`): stage time remaining, a set generated
   from the library, gig journal, organize into category folders, waveform
   preview, macro export/import, "What's new" dialog, BPM x key heatmap.
   **Done**, then checked in the running app in `v0.48.187-night-batch-fixes`
   (three fixes, see Recent evolution chapters). Release tags must be pushed
   one at a time: GitHub starts no workflow for a push of more than 3 tags.
9. **Phase 8 — Atelier (#413)**, agreed 2026-11-06: build macros, scenes and
   sync sets by manipulating controller features on the photo instead of
   raw MIDI; one PR and tag per step. Maintainer decisions are recorded in
   #413 (start simple, new tab later, features stored with a MIDI
   fallback, continuous controls in, own controllers first, unverified LED
   data marked, step list before a timeline).
   1. Feature model and actions — **done** `v0.48.190` (#416).
   2. Feature card in the Controller Emulator — **done** `v0.48.191` (#418).
   3. Macro editor by features — **done**: steps read as features `v0.48.192`
      (#419), built from and stored with features `v0.48.193` (#420), picked on
      the photo and simulation macros (`MidiMacro.simulates`) `v0.48.194`.
   4. Scene / sync-set designer — **done** `v0.48.195`: the **Atelier** tab.
   5. LED data per controller — the capture tool is **done** `v0.48.196` (the
      Atelier's **Probe this LED…**, results saved as verified LED data that the
      feature model uses). Left for a hardware session: actually probing the
      maintainer's controllers, and checking the Pioneer colour hypothesis
      (0-63 bright / 64-127 dim, 0 and 127 white, steps of 5; no official
      source) on the DDJ-XP2 / XDJ-XZ.
   6. Remap by clicking two controls — **done** `v0.48.197` (the Atelier's
      remap panel over MIDI Routing routes). Assigning a DJ-software function
      to a control waits for Serato's Play/Cue/Sync tag names (#194).
10. **Waiting on hardware or the maintainer** (#356): the DDJ-XP2 1/2X / 2X
   notes; the CMD Micro and CMD Studio 4a jogs; a live session to confirm the
   `v0.48.177` freeze fix and log where MIDI bursts come from; the Serato
   MIDI-learn capture on the IAC bus (`scripts/serato_learn_iac.py`; the DJ
   TechTools article only gave play / cue_point / reverse / modifiers, still
   no Sync or main Cue) for #194; the Traktor Controller Manager exports for
   #233 and an *Import Playlist* test of the `.nml` export. Since `v0.48.198`
   all of these are one checklist in **Help → Hardware Session…** (#426).
11. **To watch** (2026-11-06): a native Qt crash on a list click
   (`v0.48.186`) wasn't reproduced; since `v0.48.189` the next one leaves its
   Python stack in the log at the next start and, at DEBUG, a `click:` trail
   naming the widget. The Live Monitor once listed its input ports twice
   (`IAC 1, IAC 2, IAC 1, IAC 2`) in the same session — not reproduced either.
12. **Phase 9**, agreed 2026-11-09 (one PR and tag each, in this order):
   1. Guided hardware session (#426) — **done** in `v0.48.198`.
   2. Atelier scenes spanning several controllers (#427) — **done** in `v0.48.199`.
   3. Atelier macros built on the photo (#428) — **done** in `v0.48.200`.
   4. Quality pass: split `main_window.py`, trim CLAUDE.md, faster tests (#429) — **done** in `v0.48.201`.
13. **Phase 10**, agreed 2026-11-10 (one PR and tag each):
   1. Live pitch bend (#436) — **done** in `v0.48.202`.
   2. Editable Serato SHIFT / modifier layers (#434) — **done** in `v0.48.203`.
   3. Atelier macros: toggle second list and wait steps (#435) — **done** in `v0.48.204`.
14. **Phase 11**, agreed 2026-11-10 (one PR and tag each):
   1. Modifier-layer edits on every identical copy (#440) — **done** in `v0.48.205`.
   2. Export a playlist as rekordbox XML (#441) — **done** in `v0.48.206` (not yet imported in a real rekordbox).
   3. Pitch-bend jogs turn on screen (#442) — **re-scoped** in `v0.48.207`: the Traktor export shows a fader, not a jog; waits for the hardware capture.
15. **Phase 12**, agreed 2026-11-10 (one PR and tag each):
   1. Import / compare playlists from a rekordbox XML file (#446) — **done** in `v0.48.208`.
   2. Live Monitor log filters (#447) — **done** in `v0.48.209`.
   3. Modifier layers in the By Deck tab (#448) — a By Deck function shows its layer in the edit panel
      (conditions / Remove layer, or Move into a modifier layer), same edits as By Channel on every identical
      copy in one undo step; the function stays selected in By Deck.
   4. Controller library from real captures (#451, asked 2026-11-11 after a DDJ-XP2 hardware session):
      the guided check gains categories, photo frame, DJ software context, resume, odd flag, light check
      and a per-control audit; captures and verified LEDs are kept per controller beside the profiles.
      Findings that shaped it: the DDJ-XP2 sends 1/2X / 2X = 18 / 19 and has pad modes 5-8 only while
      Serato drives it (16 / 17 without, PR #452); its LEDs mostly don't answer the button's own note.
      Left in #451: Serato's startup messages recorded as the controller's init sync set; LOAD DECK 3/4
      on the DDJ-XP2 and the whole XDJ-XZ still to capture.
16. **Studio epic #807**, agreed 2026-12-27 (one PR each):
   1. Phase 0, reliable base (#802) — **done** (#798-#800, #808-#810).
   2. Phase 1, every light (#803) — card coverage **done** (#811); left: XZ/XP2 lights and Pioneer colours on
      hardware, Output Lighting off. Mirroring Serato's lights: blocked on macOS.
   3. Phase 2, every function (#804) — **done** (#812, #814); left: a layer editor in the Studio.
   4. Phase 3, live rendering (#805) — **done** (#813, #815); a latency figure needs arrival times first.
   5. Phase 4, the Studio as an instrument (#806) — waits on the maintainer: set replay UI, tablet access,
      habit suggestions checked against the function map.
   Also to redo without Output Lighting: Serato MIDI Learn (Play/Cue/Sync, hot cues), Check a Serato Export,
   the Designer export test, the XZ SYNC presses (#788) and the Serato hardware scenarios.

## Tracking rules

- Every phase produces a focused commit and annotated tag.
- A phase is complete only when its contract tests, documentation, diagnostics, and any required external validation are complete.
- Features that are implemented but hardware-unverified stay unchecked in the relevant validation backlog.
- Automatic detection and physical Clock/routing execution remain opt-in and safety-gated.
