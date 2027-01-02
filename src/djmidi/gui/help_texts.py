"""The text behind every contextual "?" help button (see help_button.py),
kept in one place so it can be proofread and kept in step with the user
documentation it summarizes. Each entry is (title, rich text, feature page in
docs/enduser/features or None).

Titles and texts are written in English and marked with ``QT_TRANSLATE_NOOP``
under the ``HelpTexts`` context (issue #320): help_button.py translates them
when it builds a button and when it shows the popup, so the interface
catalogue covers them while the linked guides stay in English."""

from __future__ import annotations

from djmidi.i18n import QT_TRANSLATE_NOOP

#: Translation context of every title and text below.
CONTEXT = "HelpTexts"

HelpEntry = tuple[str, str, str | None]

DASHBOARD_OVERVIEW: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Dashboard"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Summarizes the loaded mapping and gives every registered controller a card: "
        "its picture, whether a connected MIDI port matches it (<i>MIDI: available</i>), "
        "and shortcuts into the <b>By Channel</b>, <b>By Controller</b> and "
        "<b>Controller → Images</b> views.<br><br>"
        "Open a Serato <tt>.xml</tt> or Traktor <tt>.tsi</tt> mapping with "
        "<b>File → Open Mapping…</b>.",
    ),
    "mapping-editor.md",
)

DASHBOARD_FILES: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Your files"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Everything you work with, in one place:<ul>"
        "<li><b>Mapping</b>: the Serato <tt>.xml</tt> or Traktor <tt>.tsi</tt> file open in the "
        "editor. It stays where your DJ software keeps it; <b>File → Save Mapping</b> writes it "
        "back there.</li>"
        "<li><b>Previous version</b>: every save keeps the version it replaces next to the file "
        "(<tt>.bak</tt>); <b>Restore previous…</b> puts it back.</li>"
        "<li><b>Recent</b>: the last mappings you opened (also in <b>File → Open Recent "
        "Mapping</b>).</li>"
        "<li><b>Sync sets</b>: the initialization messages recorded with <b>● Rec</b> or in "
        "Controller Setup, one per controller and scene (the combo beside <b>⟳ Sync</b> picks the "
        "active scene; a controller without a set for it gets its Default set), sent by <b>⟳ Sync</b>, "
        "at launch, when a controller is plugged in and, if enabled in Preferences, when you switch "
        "scene; "
        "edit their messages in <b>⚙ Preferences → Controller sync → Edit messages…</b>.</li></ul>"
        "Controller profiles you build live in <b>File → Controller Profile</b>. "
        "<b>File → Back Up Workspace…</b> saves your profiles, sync sets, drafts and preferences "
        "(and, if you want, the library index) in one zip; <b>Restore Workspace…</b> brings them "
        "back, on another Mac too, after showing what it overwrites.",
    ),
    "workspace.md",
)

MIDI_MACROS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI Macros"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "A macro is a named list of MIDI messages played in one go from the <b>Macros</b> menu "
        "or its keyboard shortcut, from any tab.<ul>"
        "<li><b>Output port</b>: where the messages go -- a port, or a controller name matched "
        "against the connected ports like <b>⟳ Sync</b> does.</li>"
        "<li><b>Steps</b>: type, channel (1–16), data 1/2 (0–127) and an optional delay "
        "(ms) waited before the step is sent; <b>Add sync set…</b> appends a recorded sync "
        "set's messages; <b>Learn steps</b> records the messages you play on your controller, "
        "with their delays.</li>"
        "<li><b>Shortcut</b>: optional; one the app's menus already use is refused.</li>"
        "<li><b>Trigger</b>: <b>Learn</b>, then press a button on your controller, or several "
        "in a row: those presses, in that order and each within the <b>Max gap</b> of the "
        "previous one, play the macro from then on (the Live Monitor must be listening).</li>"
        "<li><b>Only in scenes</b>: limit the controller trigger to some sync scenes, so one button can "
        "play a different macro per scene.</li>"
        "<li><b>Toggle</b>: a second step list (B), played every other time.</li>"
        "<li>A <b>Wait for Note On</b> / <b>Wait for Control Change</b> step pauses the macro until that "
        "press comes (its delay is the longest wait).</li></ul>"
        "<b>Test</b> plays the macro as edited. Each macro is a file in "
        "<tt>Documents/DJ MIDI Studio/Macros</tt>.",
    ),
    "midi-macros.md",
)

GEOMETRY_EDITOR: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Place controls"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Gives a profile without a built-in layout (one from the profile library or made in Controller "
        "Setup) its controller picture and the position of each control on it.<ul>"
        "<li><b>Choose picture…</b>: a flat, top-down photo or drawing of the controller works best.</li>"
        "<li>Pick a control in the list, then drag a box over it on the picture, or click it for a "
        "standard-size box; the next control to place is selected for you. <b>Shape</b> switches "
        "between a rectangle and a circle, <b>Remove box</b> clears the selected one.</li></ul>"
        "<b>Save</b> stores the picture and the boxes in the profile: the controller's real layout then "
        "shows in Controller Images, By Channel/Deck/Controller, the Controller Emulator, live MIDI "
        "highlights and the printable cheat sheet. Controls you don't place keep working, just without "
        "a marker.",
    ),
    "controller-images.md",
)

PROFILE_CHECK: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Verify a controller profile"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Checks a profile against your real controller and builds its library: what each control really "
        "sends and which lights answer.<ul>"
        "<li><b>Check</b>: press what is framed on the photo (then SHIFT + it). Pick the <b>Categories</b>, "
        "say which <b>DJ software running</b> (some controllers answer differently while it drives them) "
        "and, in <b>Ask</b>, resume only what isn't checked yet or only the mismatches and odd ones. "
        "<b>Skip (not on my unit)</b>, <b>Back</b> to redo one, <b>That was odd</b> to flag an answer.</li>"
        "<li><b>Lights</b>: the app lights one LED at a time and you say what lit; "
        "<b>▶ Play the light show</b> replays them all.</li>"
        "<li><b>Audit</b>: every control, verified, mismatch or never tested, per DJ software, with its LED; "
        "<b>Copy audit</b> or <b>Save audit…</b>.</li></ul>"
        "<b>Submit to the project…</b> opens a pre-filled GitHub issue with the check's report. Nothing is "
        "sent until you submit it yourself, and nothing here changes the profile.",
    ),
    "profile-check.md",
)

HARDWARE_SESSION: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Hardware session"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "The checks the project still needs on real controllers and DJ software, in one list. Pick a "
        "check and follow its steps.<ul>"
        "<li><b>Start capture</b> records what the controller sends while you press or turn what the check "
        "asks; the line under the capture says which source it agrees with.</li>"
        "<li><b>Pass</b>, <b>Fail</b> or <b>Skip</b> marks the check; the note keeps what you saw.</li></ul>"
        "Everything is saved as you go in the workspace's Exports folder. <b>Copy report</b> or "
        "<b>Save report…</b> gives the results as Markdown for the issue each check names; nothing is "
        "sent anywhere by the app.",
    ),
    "hardware-session.md",
)

SERATO_CHECK: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Check a Serato Export"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Tries in Serato what <b>Export for Serato</b> writes, one function at a time, on the virtual bus.<ul>"
        "<li>Save your own MIDI preset in Serato first.</li>"
        "<li><b>Put the test preset in Serato</b> writes djmidi-check.xml into Serato's MIDI folder (only that "
        "file). In Serato: Setup → MIDI, enable the bus and load djmidi-check.</li>"
        "<li>For each check, prepare what is asked, click <b>Start</b> and look at Serato: the message leaves "
        "after a countdown. Then answer <b>It worked</b> or <b>It didn't</b>.</li></ul>"
        "Answers are saved in the Logs folder of your workspace. A SHIFT layer and MIDI Learn of a knob "
        "can't be checked from the bus: try them with your controller.",
    ),
    "hardware-session.md",
)

SERATO_LEARN: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Serato MIDI Learn"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Teaches Serato the notes this app sends on a virtual bus (the IAC bus on macOS), so macros and "
        "scenes sent to that bus play Serato's functions.<ul>"
        "<li>In Serato, enable the bus in Setup → MIDI and switch MIDI mode on.</li>"
        "<li>Here, <b>Send</b> starts a countdown: click the function in Serato before it ends and stay "
        "there. The note leaves on its own and the step turns ✓ when it comes back on the bus.</li>"
        "<li><b>Back</b> and <b>Next</b> move between steps; a step can be sent again.</li></ul>"
        "Save the MIDI preset in Serato at the end. Nothing in Serato's files is written by the app.",
    ),
    "hardware-session.md",
)

PROFILE_LIBRARY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Controller Profile Library"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Ready-made profiles for controllers the app doesn't know yet, built from existing MIDI "
        "mappings: Pioneer DJ / AlphaTheta devices from the ones rekordbox ships (buttons and pads, "
        "named and grouped as rekordbox names them), many other brands from the Mixxx project's "
        "(buttons only, named after the Mixxx function they drive -- the coarsest). Knobs, faders and "
        "jogs aren't included.<br><br>"
        "Select one or more and click <b>Install</b> (or double-click one): the profile is saved in "
        "your Controllers folder, shows up in every controller list right away, and loads at every "
        "launch; <b>Uninstall</b> removes it again. When a controller with a library profile is "
        "plugged in at launch, the app offers to install it (once). These profiles come from "
        "those programs' default mappings, not from the vendor's MIDI documentation, and have no picture; "
        "check the controls you rely on with the Live Monitor.",
    ),
    "controller-setup.md",
)

MIDI_LATENCY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI Latency Test"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Sends a Note On to the <b>output</b> and times the matching Note On coming back on "
        "the <b>input</b>, then shows min / median / max and jitter over all pings.<br><br>"
        "<b>Only meaningful with something that echoes</b>: the IAC Driver bus or a virtual "
        "MIDI cable chosen as both output and input, a MIDI thru, or a controller known to echo "
        "its LED messages. A controller that doesn't echo makes every ping time out -- that "
        "says nothing about its real latency.<ul>"
        "<li><b>Interval</b>: time between two ping starts; <b>Timeout</b>: how long a ping "
        "waits before it counts as lost.</li>"
        "<li>Each ping uses its own velocity so a late echo is never counted for the next "
        "one; untick the velocity box for a device that echoes a different value.</li>"
        "<li>A Note Off follows every ping, so an echoing LED isn't left lit.</li></ul>",
    ),
    "midi-latency.md",
)

MIXXX_EXPORT: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Export a Mixxx mapping"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Writes a Mixxx mapping (<tt>.midi.xml</tt>) for a controller profile. Each row is one "
        "button or pad on one MIDI channel; double-click its <b>Mixxx function</b> to pick what it "
        "does and its <b>Deck</b> to change the deck. The functions guessed from the control "
        "names are only suggestions: check them. Only Mixxx functions its own mappings use for a "
        "button are offered. Tick <b>Also bind Note Off</b> when the controller releases its "
        "buttons with a Note Off. Copy the saved file into Mixxx's controllers folder.",
    ),
    "mixxx-mappings.md",
)


SNAPSHOTS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Snapshots"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Named versions of the open mapping, kept in the <b>Snapshots</b> folder of your DJ MIDI "
        "Studio folder. <b>File → Save Snapshot…</b> keeps the mapping as it is in the app, unsaved "
        "edits included.<ul>"
        "<li><b>Compare</b> lists what changed since that version, control by control.</li>"
        "<li><b>Restore</b> brings its mappings back as one step of <b>Edit → Undo</b> (Serato "
        "mappings only). Save the mapping afterwards to keep it.</li>"
        "<li><b>Delete</b> removes the snapshot.</li></ul>",
    ),
    "snapshots.md",
)


DECK_COPY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Copy deck mappings"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Copies every mapping of the <b>From</b> deck onto the <b>To</b> deck. Each source "
        "MIDI channel goes to the channel set in the table (by default the channel the target "
        "deck already uses). A control the target deck already uses is skipped, unless "
        "<b>Replace the target deck's mappings on the same controls</b> is ticked: its "
        "target-deck mappings are then replaced. The preview "
        "says what will change; <b>Edit → Undo</b> takes the whole copy back in one step.",
    ),
    "deck-copy.md",
)


LAYER_MAP: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Layer Map"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "One row per physical control, one column per <b>layer</b>: <i>Normal</i>, "
        "<i>SHIFT</i>, and each pad mode (with and without SHIFT) the controller's profile "
        "knows. Each cell shows what the loaded mapping does there, for every deck that "
        "shares the control (<i>D1, D3</i>).<ul>"
        "<li><b>free</b> (green): no deck uses this combination, so a new function fits.</li>"
        "<li>amber: mapped on some decks only; hover to see the MIDI channels still free.</li>"
        "<li><b>—</b>: this control has no such layer.</li></ul>"
        "Read-only. <b>Refresh</b> re-reads the mapping after edits.",
    ),
    "layer-map.md",
)

DASHBOARD_CONTROLLERS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Known controllers"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every controller the app knows: the built-in profiles and the ones you installed from "
        "<b>Controller → Setup</b>. The <b>Active controller for drill-down</b> is the one the "
        "<b>Channel</b>, <b>Controller</b> and <b>Images</b> shortcuts open. Hide controllers you "
        "don't own in ⚙ Preferences → Plugins.",
    ),
    "controller-images.md",
)

DASHBOARD_TOOLS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI tools"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Opens the tool windows: <b>Live Monitor</b> (watch what your controllers send), "
        "<b>MIDI Routing</b> and <b>MIDI Clock</b> (route MIDI between devices, follow "
        "Ableton Link), the <b>Metronome</b> and the <b>Controller Emulator</b>. "
        "Each one is a window you can dock, float, maximize or snap to a side "
        "(<b>☰</b> in its title bar).",
    ),
    "workspace.md",
)

MAPPING_VIEWS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Mapping views"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Three views of the same mapping:"
        "<ul>"
        "<li><b>By Channel</b>: MIDI channel → control → event → function. "
        "Inspect or fix one raw entry precisely.</li>"
        "<li><b>By Deck</b>: Serato deck → slot → function. One edit updates every "
        "duplicate copy at once, so they can never drift apart, modifier / SHIFT layers included.</li>"
        "<li><b>By Controller</b>: controller → section → physical control. "
        "Find what a button does.</li>"
        "</ul>"
        "The drawing below each tree shows which controls are mapped, colored by deck. "
        "Tick the layers to show: <b>Controller</b> (the real photo), <b>MIDI</b> (the "
        "photo with its MIDI information, shown alone) and <b>Layout</b> (the app's "
        "markers), on controllers with a measured layout. Selecting anything highlights it in every view; clicking a control "
        "jumps to its raw entry. In Expert mode, with <b>Live send</b> on, clicking a control also sends "
        "its MIDI message to the chosen output (<b>⟳</b> refreshes the ports).",
    ),
    "mapping-editor.md",
)

EDIT_PANEL: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Edit and validate"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Edits the item selected in a tree. Every change can be undone "
        "(<b>Edit → Undo</b>).<br><br>"
        "Serato repeats each trigger several times in a mapping and those copies must stay "
        "identical: edit in <b>By Deck</b>, which updates every copy at once.<br><br>"
        "<b>Learn</b> moves the selected trigger to the next control you press on your "
        "controller (10 s, click again to cancel); it warns before reusing a control "
        "another function already uses.<br><br>"
        "A <b>Modifier layer (case)</b> (SHIFT and other modifier layers) shows its conditions: change them and click <b>Apply conditions</b>, or <b>Remove layer</b>. An ordinary binding goes on a layer with <b>Move into a modifier layer</b>.<br><br>"
        "<b>Edit → Validate</b> lists errors, warnings and info in the table below "
        "(duplicate copies are info only: they are expected); <b>Edit → Ready for Live…</b> checks "
        "for missing Play/Cue/Sync/Load, conflicts and unlit buttons before a gig. "
        "<b>File → Save Mapping</b> shows the "
        "exact changes before writing, keeps a backup, and <b>File → Restore Previous Version…</b> "
        "restores it.",
    ),
    "mapping-editor.md",
)

LIVE_READY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Ready for live"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "A read-only check of the loaded mapping before a gig. It lists:"
        "<ul><li><b>Errors</b>: a control that fires several functions on the same deck, or "
        "copies of one control that disagree.</li>"
        "<li><b>Warnings</b>: a deck with no <b>Play</b>, <b>Cue</b>, <b>Sync</b> or <b>Load</b> "
        "mapping. A Serato file only lists what you remapped, so ignore these if Serato's "
        "built-in support for your controller already covers them.</li>"
        "<li><b>Info</b>: a mapped button whose function can light up, but which has no LED "
        "feedback mapping.</li></ul>"
        "Each row says what to do; nothing is fixed for you. <b>Show control</b> (or double-click) "
        "selects the control in <b>By Channel</b>; <b>Copy report</b> copies the list as text.",
    ),
    "live-ready-check.md",
)

FUNCTION_SEARCH: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Find function"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "The reverse of the trees: type what a control should <i>do</i> and see which control "
        "does it. Words match the short function names and the original Serato tags "
        "(<tt>loop roll</tt> finds <tt>auto_loop_roll_specific_length</tt>, shown as "
        "<i>Loop roll</i>; hover a result for its tag), case and underscores don't matter.<br><br>"
        "<tt>deck 2</tt> / <tt>slot 3</tt> keep only that deck or slot (numbers as the file "
        "stores them, like the By Deck tab); a bare number matches either. Add <tt>output</tt> "
        "for LED feedback only.<br><br>"
        "Selecting a result outlines <b>all</b> its controls in red on the layout and selects "
        "the first one in the current tab, like clicking it on the layout.",
    ),
    "mapping-editor.md",
)

COMMAND_PALETTE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Command palette"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Cmd+K</b> (Ctrl+K on Windows/Linux) opens one search over every menu action, every tab, "
        "the loaded mapping's functions and the Music Library's tracks. Type a few letters "
        "(<tt>cheat</tt>, <tt>opmap</tt> for <i>Open Mapping</i>, <tt>loop roll deck 2</tt>, an artist), "
        "move with <b>↑/↓</b>, run with <b>Enter</b>, close with <b>Esc</b>.<br><br>"
        "Actions and tabs come first on a tie; functions use the Find function search (so "
        "<tt>deck 2</tt> and <tt>output</tt> work); tracks show from two letters on, once the "
        "Music Library tab has been opened this session. Disabled menu entries are left out.",
    ),
    "command-palette.md",
)

CONTROLLER_IMAGES: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Controller Images"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "The reference picture of the selected controller: zoom with the mouse wheel, drag "
        "to pan, <b>Reset zoom</b> to fit. <b>Open documentation</b> opens its bundled "
        "manual or MIDI message list.<ul>"
        "<li><b>Controller</b>: the real photo. <b>MIDI</b>: the same controller with its "
        "MIDI information printed on it, when it ships one. One photo at a time.</li>"
        "<li><b>Layout</b>: a marker on every modeled control, at its true position "
        "(measured on the Controller photo, so greyed out over the MIDI one). With the "
        "Live Monitor running, a marker flashes when you hit that control.</li>"
        "<li>In Expert mode, <b>Live send</b> sends a clicked control's MIDI message to the chosen output.</li>"
        "</ul>",
    ),
    "controller-images.md",
)

ATELIER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Atelier"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Design what a controller's LEDs show for a sync scene, on its photo, instead of "
        "recording MIDI messages.<ul>"
        "<li>Pick the controller and the scene, then click a control: pad mode buttons "
        "choose the pads' bank and <b>SHIFT</b> stays held, as in the emulator.</li>"
        "<li>Choose what its LED does: <b>Off</b>, <b>On</b>, a colour by its name, or leave it as "
        "it is. Tick <b>Paint the pads I click with this colour</b> and every pad you click (or press "
        "on your controller) takes it. A light whose colours aren't named yet offers "
        "<b>Find its colours…</b>: each colour is shown on the unit once and you name it. The colour you "
        "pick lights the pad on your plugged-in controller and on every open emulator of it.</li>"
        "<li><b>Save the scene</b> stores the scene: the next Sync puts the controller in "
        "that state. <b>Send to controller</b> tries it now without saving.</li>"
        "<li>Edits of each controller are kept while you switch: the line under the controller names the controllers the scene covers. <b>Save all</b> saves every controller's changes for the scene, <b>Send all</b> sends the scene to all of them at once.</li>"
        "<li>Messages the Atelier doesn't recognise are kept as they were.</li>"
        "<li>To make a control act as another one through a MIDI Routing route, pick the route, "
        "click <b>Remap from this control</b> then the target control, or <b>Block this "
        "control</b>.</li>"
        "<li>In the <b>Macros</b> tab, pick a macro: each click on the photo adds a step (an LED change, or a press the macro imitates). Set a step's delay, reorder or remove steps, then <b>Save macros</b>. Pick <b>Second steps (toggle)</b> to build a toggle, played every other time; <b>wait for a press</b> adds a step that waits for that control.</li></ul>"
        "LED addresses not given by a document are assumed (same note as the button) "
        "until checked on the hardware with <b>Probe this LED…</b>.",
    ),
    "atelier.md",
)

CONTROLLER_EMULATOR: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Controller Emulator"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Play one controller with the mouse. Click a pad or button: it flashes and the "
        "status line shows what the loaded mapping binds it to. Nothing is sent unless "
        "<b>Live send</b> is on.<ul>"
        "<li>Mode buttons (pad modes) and <b>SHIFT</b> are remembered like on the "
        "hardware.</li>"
        "<li>Drag knobs, faders and jog wheels vertically to move them (visual only).</li>"
        "<li>Layers: <b>Controller</b> photo, <b>MIDI</b> picture (alone) and <b>Layout</b> "
        "(the clickable controls).</li>"
        "<li>The emulator also follows the real controller when the Live Monitor is "
        "running.</li>"
        "<li><b>Pad colours</b> (only for controllers whose documentation lists them, "
        "e.g. Hercules DJControl Inpulse 500): pick a colour, switch <b>Paint</b> on, "
        "click pads, then <b>Save to sync set</b>.</li></ul>"
        "Open more emulators with <b>Tools → New Controller Emulator…</b>.",
    ),
    "controller-emulator.md",
)

STAGE_MODE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Stage Mode"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "A full-screen, high-contrast view for playing live: one Controller Emulator and "
        "a compact Live Monitor, nothing else.<ul>"
        "<li>The emulator follows the real controller like any other emulator; pick the "
        "controller in its list.</li>"
        "<li>The monitor shows the latest event in large type and the last few below it. "
        "The full log stays in the Live Monitor window.</li>"
        "<li>Live monitoring starts on its own when Stage Mode opens.</li>"
        "<li>Above the monitor, the set prepared in Music Library → Set: the current and next "
        "track with BPM, key and energy, and whether the mix into the next one is compatible. "
        "<b>Next ▶</b> / <b>◀ Previous</b>, or PageDown / PageUp (a presenter remote), move "
        "through it. Below, up to five library tracks that would also mix well after the "
        "current one, in case the night leaves the plan.</li></ul>"
        "Press <b>Esc</b> (or <b>Exit</b>) to leave. Open it again with "
        "<b>Stage Mode</b> in the top bar (or Ctrl+Shift+F); it is not remembered across restarts.",
    ),
    "stage-mode.md",
)

LIVE_MONITOR: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Live Monitor"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Logs every MIDI event from the ticked inputs, with the physical control and the "
        "function the loaded mapping gives it, and makes every layout, the Controller "
        "Images overlay and the emulators react to the real hardware.<br><br>"
        "It starts on its own when a mapping is loaded (⚙ Preferences). To choose ports "
        "yourself: <b>Refresh ports</b>, tick inputs, <b>Start monitoring</b>.<br><br>"
        "Simple mode shows the time, the device and the control's name; Expert mode adds "
        "the raw MIDI columns, the log filters and <b>Save log…</b>.<br><br>"
        "To see the LED messages Serato sends back, in Expert mode tick <b>Create virtual monitor</b> and "
        "add <i>DJMidiStudio Monitor</i> as an extra MIDI output in Serato.<br><br>"
        "A press that fires two or more different functions on the same deck is shown in "
        "amber as <b>CONFLICT</b> and counted; Serato's identical repeated triggers are not "
        "conflicts.<br><br>"
        "While <b>● Rec</b> records, Start/Stop and the inputs are locked until <b>■ Stop</b>.",
    ),
    "live-monitor.md",
)

REMOTE_MIX: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Mix Together"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Measures the line between two DJs before you mix together from two places. Both of you "
        "open this window: one ticks <b>I host</b> and gives one of <b>Your addresses</b> (the "
        "ZeroTier one when you use ZeroTier), the other ticks <b>I join</b> and types it. Then "
        "<b>Start the test</b> on both sides.<ul>"
        "<li><b>Network</b>: round trip and lost packets. Green under 150 ms and 1 %.</li>"
        "<li><b>Stability</b>: jitter, how much the round trip moves. Green under 20 ms: "
        "this is what matters most, a steady delay can be hidden, a moving one can't.</li>"
        "<li><b>Tempo and phase</b>: with Link on in both DJ programs, whether both sides share "
        "one tempo and one beat. Two tempos means Link doesn't reach across.</li></ul>"
        "Once connected, with Link on both sides, one DJ leads: <b>Keep our tempos together</b> makes "
        "the other side's Link copy the leader's tempo and beat, and Serato or Traktor follow it like "
        "any Link app. <b>Take the lead</b> hands the tempo over, as in a back-to-back; both windows count "
        "the bars to the next phrase.<br><br>"
        "<b>Hear each other on the grid</b>: pick where your sound comes from (your master: a sound-card "
        "input or a virtual device) and where theirs plays, then <b>Start the sound</b>. Their sound plays "
        "one bar after its beat, so it lands on your grid; <b>Fine-tune</b> moves it a few ms if your sound "
        "cards add delay. <b>Program mix to</b> sends both DJs through the crossfader to an output of your "
        "choice, for a recorder or a stream. <b>Learn</b> next to a volume or the crossfader, then move a "
        "fader or knob on your controller: it drives that mixer control from then on. Each DJ also has "
        "<b>Low</b>, <b>Mid</b>, <b>High</b> and <b>Filter</b> knobs, flat at noon; <b>Flat</b> resets them. "
        "Once connected the mixer is shared: what one of you moves, the other sees and hears; the last "
        "gesture wins. One computer is the control room (the host, until the other presses "
        "<b>Make this computer the control room</b>): only it sends the program mix and can "
        "<b>Record the mix</b> to a WAV file in Exports (tick <b>One track per DJ too</b> for separate tracks). A computer without decks ticks <b>I listen</b> "
        "and types the control room's address to hear the official mix and see the tracklist. Up to four DJs can join the host: "
        "one strip each, with its crossfader side (A, B or Thru); <b>Cue</b> hears a DJ in your headphones before "
        "bringing them in, and the host can <b>Mute</b> a DJ for everyone. The console also has a <b>Gain</b> per "
        "strip, a <b>Master</b> level, a beat-synced <b>Delay</b> and a <b>Reverb</b> on the official mix; <b>Use my controller</b>: "
        "click any knob or button (Cue, Mute, crossfader side), then move or press your controller; "
        "<b>Export my mapping…</b> shares it with the other DJ. <b>Signals</b> show big on the other DJs' "
        "screens (the next track, a drop on the next phrase, your turn); <b>Learn a pad</b> to send one "
        "from your controller. <b>Hold to talk</b> sends your microphone to the other DJs' headphones, never into the mix. The <b>Tracklist</b> lists every DJ's tracks, read from their Serato or "
        "Traktor history (never changed) or typed by hand: <b>Copy the tracklist</b> or <b>Save the tracklist</b> "
        "at the end (<b>Find this track</b> looks a row up online). The banner at the top always shows the next step, with the button that does it. No partner "
        "yet? <b>Try alone</b>: a pretend DJ plays your own sound back a bar late and repeats your talkback.<br><br>"
        "<b>Save the report</b> (in your Logs folder) and send it to the other DJ. Nothing is sent to "
        "anyone else; only this window's own small packets travel.",
    ),
    "remote-mix.md",
)

MY_CONTROLLERS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "My controllers"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "One card per controller, with a line for each: its buttons (checked on your unit?), its lights (found, "
        "and lit by a scene?), its pads and sounds, its sampler (a controller with a grid of pads) and its DJ "
        "software mapping. Each line has the one button that "
        "opens the right tool, already set on that controller. Nothing changes until you click.<ul>"
        "<li>Green ✓: done. Amber ●: worth doing. Grey ○: optional.</li>"
        "<li><b>Work on it</b> makes every tab of Controller work on that controller.</li>"
        "<li><b>Add it here</b> shows a controller that is not plugged in.</li></ul>",
    ),
    "my-controllers.md",
)

STARTUP_CHECK: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Startup check"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "What's plugged in, compared with what the app knows: one card per device, each thing to "
        "finish with the button that finishes it. Nothing is changed until you click.<ul>"
        "<li>Red: something you set up can't work right now (a macro whose port is gone).</li>"
        "<li>Amber: it works, but a step is missing (a check never run, lights never probed, no scene).</li>"
        "<li>Green: ready.</li></ul>"
        "✕ hides an item for good. <b>Check again</b> after plugging a device in. "
        "It opens on its own at startup when something new needs you, unless you untick "
        "<b>Show at startup when something needs you</b>; it's always in Help.",
    ),
    "startup-check.md",
)

SET_ANALYSIS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Set analysis"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "What a live set recorded with <b>Record live set</b> says about how you play. Read-only.<ul>"
        "<li><b>Tracks</b>: the tracks played, with the presses made during each (taken afterwards from the "
        "DJ software's history when the set has no tracklist).</li>"
        "<li><b>Buttons</b>: every press per physical control, most used first.</li>"
        "<li><b>Jogs, knobs and faders</b>: the continuous controls that moved, by message count.</li>"
        "<li><b>Sequences</b>: two different buttons pressed within 1.5 s, and how often: "
        "candidates for a macro.</li>"
        "<li><b>Activity</b>: presses per 10 minutes.</li>"
        "<li><b>Machines</b>: every MIDI input in the order it appeared: when it was plugged in, when it had "
        "started, its first message, its SysEx, and when it was unplugged. <b>USB</b>: when macOS saw its USB "
        "device (macOS: the recording keeps the system's USB log; that tab lists every device arriving or "
        "leaving). A ⚠ line above the tabs says when a machine went away during the set, with the reason macOS "
        "gave (cable, hub…).</li>"
        "<li><b>Clocks</b>: each MIDI Clock heard and its tempo; a ⚠ line names a machine that is not at the "
        "tempo of the others (nor at its double or half).</li>"
        "<li><b>Replay on screen</b>: the set played again on your controllers' pictures, every press, knob and "
        "jog at its moment, with the track that was playing. Pick a speed, drag the timeline to jump anywhere. "
        "Nothing is sent to your controllers or to your DJ software.</li>"
        "<li><b>Save as a dataset</b>: copies the recording, your sync scenes and this analysis, written out, "
        "into one folder of Datasets in your workspace. The recording itself is left as it is.</li></ul>"
        "A control no profile knows keeps its raw note or CC number and channel.",
    ),
    "live-monitor.md",
)

STEMS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Stems"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Split a track into four parts, on this computer: <b>Vocals</b>, <b>Drums</b>, <b>Bass</b> and "
        "<b>Melody</b> (synths, keys, guitars and the rest). Your tracks are only read; the parts go to the "
        "Stems folder of your workspace, one folder per track.<ul>"
        "<li><b>Split into stems…</b>: select tracks in the list, then click it. Each track takes a while; the "
        "progress is shown, and a track already split is not split again. The first time, the separation model is downloaded once (about 80 MB).</li>"
        "<li><b>Copy to a drive…</b>: the parts go to a USB stick with a playlist, as <b>Copy to a drive</b> does "
        "for a playlist.</li>"
        "<li>On a standalone player: load each part on its own deck, start them together, and bring a part in or "
        "out with its channel fader.</li>"
        "<li><b>Show in Finder</b>: opens the folder of the parts.</li>"
        "<li><b>Stems Player</b> (<b>Tools</b> menu, or <b>Play in the Stems player</b>): the four parts play here, "
        "on the pad sounds' output (Preferences → Sound). Click a part, press 1 to 4, or a controller button "
        "learned with <b>Learn</b>, to mute it or bring it back; Space plays or pauses.</li></ul>"
        "Splitting is done by Demucs, an open-source model; the parts are never perfect (a bit of hi-hat in the "
        "vocals, a bass line in the melody).",
    ),
    "stems.md",
)


SAMPLE_LIBRARY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Samples"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Short sounds for your pads (kicks, loops, vocal shots, effects), kept apart from your tracks.<ul>"
        "<li><b>Add folder…</b>: pick a folder of samples, then it is scanned. No file is touched; each sub-folder is a "
        "pack.</li>"
        "<li>The app guesses each sample's type (kick, snare, vocal, effect…) and shape (one-shot or loop) "
        "from its name and folders, and reads a tempo or key written in the name (\"140 bpm\", \"Cm\"). Correct it in "
        "<b>Selected sample</b>: your correction is kept when you scan again.</li>"
        "<li>Find a sample with the search box and the filters: type, shape, pack, tag, favourites, and "
        "<b>Goes with key…</b> for what mixes with the key you play in.</li>"
        "<li><b>Plays as</b> chooses how a pad plays it: once (punch), in a loop, or only while the pad is held; "
        "<b>Volume</b> sets its level. <b>Play</b> lets you listen on the output you chose for the pads.</li>"
        "<li>Drag the two ends of the waveform, or type <b>Starts at</b> and <b>Ends at</b>, to play only part of "
        "the sample (the file is never cut). <b>Loop length</b> cuts a loop to a whole number of beats at its tempo.</li>"
        "<li>Drag a sample onto a pad in the Designer: it brings the way you set it to play, trim included.</li></ul>",
    ),
    "sample-library.md",
)

SET_CATALOGUE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "My sets"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every live set you recorded, in one list.<ul>"
        "<li>Search a title, a tag, a note or a controller, or pick a tag: the list narrows as you type.</li>"
        "<li>A recording under 10 minutes is taken for a test and hidden; tick <b>Show the short test recordings "
        "too</b> to see it, or tick <b>This is a real set, not a test</b> on it.</li>"
        "<li>Give a set a title, tags and a note, then <b>Save notes</b>. They are kept in Datasets, beside "
        "your datasets; the recordings themselves are never changed.</li>"
        "<li><b>Analyse this set</b> opens its analysis, where <b>Save as a dataset</b> copies it with its "
        "scenes into Datasets. A ✓ in the last column says that was done.</li></ul>",
    ),
    "set-catalogue.md",
)

SET_INSIGHTS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Set insights"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "What the tracks of one recorded set say. Read-only; nothing is written but the report you export.<ul>"
        "<li><b>Overview</b>: the styles that fill the set (from each file's genre tag, else its folder), what to "
        "check after the live (output not recorded, a device missing since the last set or lost during it, "
        "long gaps) and the matching audio recording of your DJ software.</li>"
        "<li><b>Timeline</b>: one lane per deck, one colour per style, the gaps shaded and the tempo as a line "
        "when your library knows it. Point at a track to see it.</li>"
        "<li><b>Tracks</b>: every track with its minute, deck, tempo, key and style.</li>"
        "<li><b>Compare</b>: this set next to another one: length, tracks, time per track, tempo, gaps, styles "
        "and the tracks they share. <b>Compare the controls used</b> reads both recordings in full and lists "
        "each control of your DJ controllers with how often it was used in each set.</li>"
        "<li><b>Export the report…</b> writes the set on one page as a Markdown file.</li></ul>",
    ),
    "set-insights.md",
)

TRACK_INDEX: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "My tracks"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every track played in your recorded sets, with how often, in how many sets, and when it was first and "
        "last played. Tick <b>Only the tracks played once</b> to see what you never played a second time. "
        "Select a track to see what you played after it in your past sets, and below, the other tracks of "
        "your sets that would fit after it by BPM (same, double or half time) and key, from your Music "
        "library. A starting point for the next one. Read-only.",
    ),
    "set-insights.md",
)

SURFACE_DESIGNER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Designer"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Draw a controller and choose what each control does, without typing MIDI.<ul>"
        "<li><b>Add a matrix</b>: another grid of cells, of the size you pick; drag its title bar to place it, "
        "click it to rename or resize it. Build the whole controller from several matrices.</li>"
        "<li>Drag a pad, button, knob, encoder, fader, jog wheel, crossfader or touch strip onto a free cell (or "
        "click it: it goes on the first free place). A jog wheel takes 2×2 cells, a fader 1×2: change its "
        "<b>Size</b> in the control's settings. Drag a control to move it, to another matrix too; onto another "
        "one, they swap.</li>"
        "<li>Click a control: give it a <b>Function</b> for the deck and layer shown at the top "
        "(<b>Normal</b> or <b>SHIFT</b>, decks 1 to 4). A pad or button has a <b>Colour at rest</b> and a <b>Colour when pressed</b>; "
        "<b>On press</b> says how long the pressed colour shows: once, until pressed again, or while held.</li>"
        "<li>Each new control gets the next free MIDI message; change its <b>Number</b> or <b>Channel</b> to match "
        "your controller. A red outline: two controls send the same message.</li>"
        "<li>With your controller plugged in: touching a control selects it here; <b>Learn from the controller</b> "
        "takes the message of the next control you touch; <b>Add each control I touch</b> builds the surface as you play.</li>"
        "<li><b>From my live set</b>: pick a recorded live set and a machine; the controls you really used are placed "
        "most used first, each with how often you used it.</li>"
        "<li><b>From a Serato mapping…</b>: a new surface from a Serato MIDI mapping file, each control with its "
        "message and functions per deck (the file is only read).</li>"
        "<li><b>Export for Serato…</b>: saves the surface as a Serato DJ Pro MIDI mapping, each binding copied from a real "
        "Serato file, and lists what was left out (knobs and faders other than the effect knob, functions not seen in a real "
        "file yet). For a SHIFT layer, give one button the function Modifier 1: it becomes SHIFT.</li>"
        "<li><b>Cheat sheet</b>: a printable page of the surface, each control with its function per deck.</li>"
        "<li>Drop a sound file (WAV, MP3, FLAC…) on a pad: the app plays it when you press that pad on your controller, "
        "on the sound card (and its outputs: a mixer channel) chosen in ⚙ Preferences → Sound. <b>Sound</b> shows the file; <b>On press</b> "
        "plays it once, until pressed again (in a loop) or while held.</li>"
        "<li><b>Play it as a sampler</b> (click a matrix's title bar): its pads become steps and a light runs along them in "
        "time. Each row or column is one sound (drop a sample on its first pad); press pads on your controller to switch "
        "steps on, then <b>Play</b>. It follows the MIDI Clock's master (Link, your taps…), else the <b>Tempo</b> you set.</li>"
        "<li><b>Record a loop</b> (under a sampler's settings) records what your pads and samplers play for a few bars, "
        "from the next bar, then plays it again and again; <b>Add a layer</b> puts what you play over it on top, "
        "<b>Undo the last layer</b> takes it away. <b>Loop with</b> gives the looper a button of your controller; <b>Save as a sample</b> keeps it as a file in "
        "Music › Samples.</li>"
        "<li><b>Shape the sound…</b> (under a pad's sound): equaliser, filter, pitch, backwards, echo and reverb for that "
        "pad; hold <b>Listen</b> to hear it, <b>Flat</b> puts it back. Your file is never changed.</li>"
        "<li>The functions are the Serato functions found in real mapping files. A colour lights the real pad (and every open emulator of it) when the surface is a controller whose colours "
        "you named in the Studio: pick it by name, or click <b>Find its colours…</b> first.</li>"
        "<li><b>Look</b> (next to the zoom) dresses the controller like a machine; <b>Library…</b> shows every "
        "look as a picture.</li>"
        "<li>The <b>Sampler</b> plays a pattern of steps per sound; <b>Song</b> chains the patterns (<b>Play the "
        "song</b>), <b>Swing of a sound</b> gives one sound its own swing. <b>Loop what plays</b> records and "
        "loops what comes out.</li></ul>"
        "Every change is saved in the Controllers folder of your workspace.",
    ),
    "surface-designer.md",
)

POWER_ON: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Machines power-on"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "What each machine sends when it is switched on, kept apart from the mix that follows.<ul>"
        "<li>Turn the machines on one at a time: a new MIDI input is listened to from the moment it appears.</li>"
        "<li>The machines of your last power-on are listed first, in their order, as <b>○ to turn on</b>: the line "
        "above says which one comes next.</li>"
        "<li>A machine silent for 3 s (15 s if it has sent nothing yet) shows <b>✓ started</b>: turn on the next one.</li>"
        "<li><b>SysEx</b>: the first bytes of each system-exclusive message, as received. Their meaning is not decoded.</li>"
        "<li><b>Analyse the recording</b>: what the recording holds so far (each machine's start, the clocks and "
        "their tempo), to save as a dataset.</li>"
        "<li><b>Start the mix</b> closes the window; the live set recording goes on.</li></ul>"
        "What a machine sends before its input opens (the first half second) can't be heard.",
    ),
    "live-monitor.md",
)

MIDI_ROUTING: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI Routing"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "One-way routes from a MIDI input to a MIDI output.<ol>"
        "<li>Click <b>Turn routing on</b> (off by default: it touches real hardware).</li>"
        "<li>Pick a source and a destination, <b>Add route</b>.</li>"
        "<li>Optionally <b>Edit transform…</b> to change the channel, offset the note/CC "
        "or invert the value, or to remap single controls (one note or CC in, another out, "
        "or blocked). To remap a controller, route it to <i>DJ MIDI Studio Remap</i> and pick "
        "that port in your DJ software instead of the controller (macOS / Linux).</li>"
        "<li><b>Start routing</b>. Only the ports your routes use are opened.</li></ol>"
        "Routes that would loop back on themselves are refused.",
    ),
    "midi-routing-and-clock.md",
)

MIDI_CLOCK: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI Clock"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Forwards or generates MIDI Clock (Start/Stop/Continue + 24 ticks per beat).<br><br>"
        "Serato doesn't send MIDI Clock but shares its tempo over Ableton Link: tick "
        "<b>Enable Clock mirror policy</b>, choose <i>Ableton Link (DJ MIDI Studio)</i> as "
        "the source and your hardware's MIDI output as the destination, <b>Add Clock "
        "route</b>, then <b>Start routing</b>. Serato never sends Start over Link: press "
        "<b>Start the clock on the next bar</b> and your gear starts on Serato's next "
        "downbeat, no Ableton Live needed. The status line shows "
        "<i>CLOCK ACTIVE</i> while ticks flow.",
    ),
    "midi-routing-and-clock.md",
)

MY_LOOKS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "My looks"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Your own look for the live tools and the virtual controllers.<ul>"
        "<li><b>Start from</b> a ready-made look, give it a <b>Name</b>, then click a colour to change it: "
        "the small machine below shows the result at once.</li>"
        "<li><b>Save this look</b> keeps it in your workspace's Looks folder. It then shows in "
        "<b>Preferences → Look → Live tools</b> and in the Designer's <b>Look</b> list.</li>"
        "<li>Pick one of yours in <b>Look</b> to change it, or <b>Delete this look</b>: what wore it goes back "
        "to Machines.</li>"
        "<li><b>Export this look…</b> makes a file to give to another DJ; <b>Import a look…</b> adds one "
        "somebody gave you.</li>"
        "<li><b>Propose for the library…</b> opens a pre-filled issue on the project's page: say what finish "
        "inspired it, then submit it. Nothing leaves the app until you do.</li></ul>",
    ),
    "looks.md",
)


LIVE_DASHBOARD: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Live Dashboard"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Your whole rig while you play. The line on top says if everything follows the master, and if not, what "
        "to fix first.<ul>"
        "<li><b>Master</b>: what the clock follows (Ableton Link, a sound, your taps), its tempo and where it is "
        "in the bar. <b>Force this tempo everywhere</b> sends the BPM beside it once to Link and the machines.</li>"
        "<li><b>Machines the app drives</b>: one line per Clock route. ◀ ▶ move a machine one tick, ◀◀ ▶▶ one "
        "beat, ↻ 1 starts it again on the next bar; 🎧 listens to its sound and says how far off it is. "
        "<b>↻ All back on the 1</b> starts them all together.</li>"
        "<li><b>Controllers</b>: each controller you touched, with its last message and the deck each side is on.</li>"
        "<li><b>Attach to the app</b> puts the dashboard inside the app's window; <b>Own window</b> takes it out, to "
        "keep it beside Serato.</li></ul>",
    ),
    "midi-routing-and-clock.md",
)


TEST_CENTER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Test Center"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every check of your gear, your DJ software and your live set in one place.<ul>"
        "<li><b>Clean test</b>: <b>Pause what acts by itself</b> before a test, so a macro, a sync on plug-in or a "
        "pad sound firing on its own doesn't blur the result. Nothing is changed in your files.</li>"
        "<li><b>Next for your rig</b>: what your plugged-in gear still needs, each with its button; "
        "<b>Check again</b> looks again at what is plugged in.</li>"
        "<li>Below, a card per test, grouped by what it checks: start with the first one.</li></ul>",
    ),
    "hardware-session.md",
)


SYNC_CONSOLE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Sync Console"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Everything that keeps time, against the beat your Clock routes follow, refreshed four times a second: "
        "the reference, each clock sent or heard (tempo, offset, how even it is), the click.<ul>"
        "<li>A machine that only receives the clock sends nothing back: plug its sound into an audio input, pick "
        "it in <b>Machine's sound</b>, then <b>Listen to this machine</b> to see how many milliseconds it is ahead "
        "or behind.</li>"
        "<li>Aligned: within 0.1 BPM and 5 ms. The console only reads: it sends nothing.</li></ul>",
    ),
    "midi-routing-and-clock.md",
)


GENERATE_SET: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Build a set from the library"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "A set built from your whole collection, instead of ordering the draft by hand.<ul>"
        "<li>Pick a <b>Target duration</b> (or <b>No limit</b>) and a direction, then <b>Generate</b>: the chain "
        "and its running time show below.</li>"
        "<li><b>Filters</b>: tick <b>Styles</b> (none = every style), words that must be there in <b>Contains</b> "
        "or that leave a track out in <b>Leave out</b>, and a BPM range; <b>Half or double time counts too</b> "
        "keeps a dub at 72 in a set from 140 to 150.</li>"
        "<li><b>Use this set</b> replaces the draft with it. Your files are never changed.</li></ul>",
    ),
    "music-library.md",
)


ROUTE_TRANSFORM: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Edit route transform"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "What a MIDI route changes in the messages it passes on.<ul>"
        "<li>For every message: invert the value, send it on another channel, or move its note or CC number by an "
        "offset.</li>"
        "<li>For one control: <b>Add remap</b>, then <b>Learn</b> and press the control on your controller; "
        "give it the message it should become. <b>Remove</b> takes a row away.</li></ul>",
    ),
    "midi-routing-and-clock.md",
)


SYNC_SET_EDITOR: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Sync set"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "The messages this sync set sends to the controller, in this order.<ul>"
        "<li>Double-click a value to change it (channel 1 to 16, data 0 to 127).</li>"
        "<li><b>Move up</b> / <b>Move down</b> change the order, <b>Delete</b> takes a message away.</li>"
        "<li><b>Send selected</b> sends one message to the controller now, to see what it does.</li></ul>",
    ),
    "controller-sync.md",
)


COLOUR_CHART: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Colour chart"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Names many colours of a controller at once.<ul>"
        "<li>Every light of the chart lights together, each on another value: type the colour each one shows, as "
        "you see it. Leave a box empty when it is off or you are not sure.</li>"
        "<li><b>Next page</b> goes on up to value 127; <b>Light this page</b> sends the page again.</li>"
        "<li><b>On value</b> and <b>Off value</b>: some controllers light on 0 and go dark on 127.</li></ul>",
    ),
    "profile-check.md",
)


LED_PROBE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Probe a light"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Finds how one light of your controller answers.<ul>"
        "<li><b>Try every value</b> sends 1, 2, 3… up to 127: stop on a colour, type its name and "
        "<b>Name this value</b>. Until colours are named, the app only knows on and off.</li>"
        "<li><b>Try every channel</b>, for a light that stayed dark: the same note on channels 1 to 16.</li>"
        "<li><b>Try every note</b>, for a light that answers another note than its button.</li>"
        "<li><b>Send this value</b> / <b>Send off</b> try one value by hand.</li></ul>",
    ),
    "profile-check.md",
)


RING_FINDER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Rings of LEDs"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Finds the rings of LEDs around knobs.<ul>"
        "<li>Turn a knob that has a ring: the app hears its channel and Control Change.</li>"
        "<li><b>▶ Go round</b>: one LED should go round the ring. Set <b>LEDs around</b> to the last LED it "
        "reached and <b>Knobs in a row</b> to how many knobs like it stand side by side.</li>"
        "<li><b>All off</b> sends the <b>Off value</b> to every ring of the row: if they stay lit, try another "
        "value.</li></ul>",
    ),
    "profile-check.md",
)


SAMPLER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Sampler"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "A pad grid played as a sampler: each row a sound, each pad a step.<ul>"
        "<li>Click the pads to switch steps on, then <b>Play</b>: a light runs along the pads in time and every "
        "step switched on plays its sound.</li>"
        "<li><b>● Rec</b> records the pads you press while it plays. Hold <b>Accent</b> and press a pad: its step "
        "plays louder than the others. Hold <b>Roll</b> to repeat a few steps, the time going on underneath.</li>"
        "<li><b>Song</b> chains your patterns one pass each; <b>Play the song</b> plays them in order, "
        "<b>Song with</b> gives that switch to a button of your controller.</li>"
        "<li><b>Swing of a sound</b> gives one sound its own swing.</li>"
        "<li><b>Clear the steps</b> switches every step off.</li></ul>",
    ),
    "surface-designer.md",
)


LOOPER: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Loop what plays"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Records the sound your pads and samplers play, for a few bars, then plays it again and again.<ul>"
        "<li><b>Record a loop</b>: on the next bar when a sampler runs or the clock has a master, otherwise at "
        "once; it then plays by itself.</li>"
        "<li><b>Add a layer</b> records what you play over one turn; <b>Undo the last layer</b> takes it away.</li>"
        "<li><b>Play the loop</b> starts and stops it; <b>Save as a sample</b> keeps it in Music › Samples, "
        "ready for a pad; <b>Clear the loop</b> forgets it.</li></ul>",
    ),
    "surface-designer.md",
)


LOOK_LIBRARY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Library of looks"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every look as a small machine: the library, inspired by the finishes of DJ gear, then yours.<ul>"
        "<li>Click one to use it: the one in use is framed.</li>"
        "<li>From Preferences, tick <b>Also dress my drawn controllers (Designer)</b> first and every "
        "controller you drew wears it too.</li>"
        "<li>Make your own with <b>My looks…</b> in Preferences.</li></ul>",
    ),
    "looks.md",
)


PREFERENCES: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Preferences"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Everything the app does on its own, one tab per subject.<ul>"
        "<li><b>General</b>: the language, expert mode, what happens when the app starts, your files.</li>"
        "<li><b>Look</b>: the theme, how the live tools look (<b>Library…</b>, <b>My looks…</b>), and which "
        "tools and pages show as hardware.</li>"
        "<li><b>Sound</b>: where the pads' sounds play.</li>"
        "<li><b>Plugins</b>: the controllers and DJ software the app shows.</li>"
        "<li><b>Controller sync</b>: when to sync your controllers, and their sync sets.</li></ul>"
        "Nothing changes until you click <b>Save</b>.",
    ),
    "workspace.md",
)


METRONOME: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Metronome"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Plays the rows captured in <b>Controller → Setup</b> to an output port: the selected "
        "rows or all of them once, or on a loop at the chosen frequency and value. Handy "
        "to blink LEDs, test a mapping, or keep a device awake.",
    ),
    "midi-routing-and-clock.md",
)

LIBRARY_FOLDERS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Music folders"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Add folder…</b>, then <b>Scan &amp; read tags</b>. Later scans only re-read "
        "files that changed; a file that disappears (an unplugged drive) is greyed out as "
        "missing instead of being forgotten. <b>Relink missing…</b> finds where moved files "
        "went (same name and size) and relinks them, playlists included. <b>Health report…</b> "
        "lists files that need attention (corrupt, untagged, no cover, low bitrate). "
        "<b>Analyse BPM/key</b> estimates the tempo and key of tracks whose tags lack "
        "them (needs the optional analysis component); the estimates are amber "
        "suggestions until you apply them from the Track panel.<br><br>"
        "The index stores paths, sizes, dates and a cache of the tags, never the audio. "
        "Serato, Traktor and Rekordbox library files are only ever read, except the Serato crate "
        "and Traktor playlist entries you confirm in a repair (each file backed up first).",
    ),
    "music-library.md",
)

LIBRARY_TABLE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Browse and filter"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Click a column header to sort. The search box looks in titles, artists, genres, "
        "BPM, keys and comments; the filters under it combine:"
        "<ul><li><b>Category</b>, <b>Genre</b>, <b>Key</b>.</li>"
        "<li><b>Camelot</b>: tick <i>+ compatible</i> to add the keys that mix "
        "harmonically with it.</li>"
        "<li><b>BPM min – max</b>: both ends included.</li></ul>"
        "An amber <i>? Family / Name</i> category is only a suggestion. "
        "<b>Reset filters</b> clears everything.",
    ),
    "music-library.md",
)

LIBRARY_TRACK: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Track tags"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Edit the selected track's tags and click <b>Write tags</b>: only the changed "
        "fields are written, and Serato/Traktor data inside the file is preserved. "
        "<b>Undo</b> writes the old values back.<br><br>"
        "<b>Set cover…</b> embeds a JPEG/PNG as the front cover and <b>Remove cover</b> "
        "removes it (both undoable); other pictures and tags are untouched.<br><br>"
        "<b>Write tags to selection…</b> writes chosen tags to every selected track as "
        "one undo step, with a progress window you can cancel. "
        "<b>Apply analysis suggestions…</b> writes the selected tracks' estimated BPM/key "
        "into their empty tags, after listing them, as one undo step. "
        "<b>Confirm suggested category</b> turns an amber suggestion into a permanent "
        "alias; <b>Confirm all suggestions</b> does it for every track shown, after listing them. <b>Clean noise frames…</b> lists leftover junk tags and removes them only "
        "after you confirm. <b>Rename files…</b> renames the selected files from their "
        "tags (e.g. <i>{artist} - {title}</i>) after a preview, as one undo step.",
    ),
    "music-library.md",
)

LIBRARY_RENAME: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Rename files"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Type a template such as <i>{artist} - {title}</i>; fields are {artist}, {title}, "
        "{album}, {genre}, {bpm}, {key}, {camelot} and {filename} (the current name). The "
        "preview shows each selected file's new name before anything changes."
        "<ul><li><b>Skipped</b>: a field of the template is not tagged.</li>"
        "<li><b>Conflict</b>: the new name is already taken (on disk, in the library, or by "
        "another selected track) -- that file is left as it is.</li>"
        "<li><b>Refused</b>: the file is outside your music folders or inside a DJ software "
        "folder (<i>_Serato_</i>, <i>PIONEER</i>, …).</li></ul>"
        "Files stay in their folder; characters a file name can't hold become <i>_</i>. "
        "<b>Undo</b> renames them back. Serato, Traktor and Rekordbox will show renamed "
        "files as missing until relinked: keep the old → new CSV offered after renaming.",
    ),
    "music-library.md",
)

LIBRARY_ORGANIZE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Organize into folders"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Moves each selected track into <i>&lt;its library root&gt;/Family/Name</i>, following the "
        "confirmed category the table already shows it -- the filename itself never changes."
        "<ul><li><b>Skipped</b>: no confirmed category yet (a fuzzy suggestion is never used; "
        "confirm it first).</li>"
        "<li><b>Conflict</b>: a file already exists at the target path (on disk, in the library, or "
        "another selected track lands there too) -- that file is left as it is.</li>"
        "<li><b>Refused</b>: the file is outside its own library root or inside a DJ software "
        "folder (<i>_Serato_</i>, <i>PIONEER</i>, …).</li></ul>"
        "<b>Undo</b> moves them back. Serato, Traktor and Rekordbox will show moved files as "
        "missing until relinked.",
    ),
    "music-library.md",
)

LIBRARY_PREVIEW: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Audio preview"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Play</b> the selected track to check its category or key by ear, without "
        "opening your DJ software. Drag the slider to move through it. While a track "
        "plays, selecting another one switches to it. Tick <b>Start at 30%</b> to skip "
        "the intro. <b>Vol</b> sets the volume (remembered). In the track list, "
        "<b>Space</b> plays/pauses and <b>Left</b>/<b>Right</b> jump 10 s. Tick "
        "<b>Auto-advance</b> to play the next track when one ends. Playback stops "
        "when you leave the tab.",
    ),
    "music-library.md",
)

LIBRARY_CATEGORIES: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Genre categories"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Two-level categories (<i>Family / Name</i>, e.g. <i>Tek / PsyTrance</i>), "
        "assigned from folder names and Serato crate names first, then the genre tag. "
        "Create, rename, merge and delete categories here, and add aliases so several "
        "spellings (<i>DnB</i>, <i>D&amp;B</i>, <i>Drum and Bass</i>) mean the same "
        "category.",
    ),
    "music-library.md",
)

LIBRARY_DUPLICATES: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Duplicate tracks"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Find duplicates…</b> lists two kinds of groups from the scanned folders:"
        "<ul><li><b>Exact copies</b>: byte-identical files. Only files of the same size are "
        "read and compared by content hash.</li>"
        "<li><b>Same artist + title</b>: tags that match once case, accents, punctuation, "
        "<i>feat.</i> credits and <i>(Original Mix)</i> are ignored. Other versions "
        "(<i>Extended Mix</i>, <i>Radio Edit</i>, remixes) stay distinct. A candidate, not "
        "proof: compare format, size and bitrate.</li>"
        "<li><b>Other versions of the same song</b> (suggestions): same artist and title once "
        "a trailing <i>(Radio Edit)</i>, <i>(Extended Mix)</i>, <i>[Remastered]</i>, remix… is "
        "ignored. Listed for review only: never tickable, never sent to the Trash.</li></ul>"
        "Open a group to see which copy to keep (★) and why: lossless or higher bitrate first, then "
        "DJ software data (cue points, analysis), inside your library folders, more tags. A copy "
        "holding Serato or Traktor data the kept one lacks is flagged ⚠. <b>Tick all but the "
        "suggested copies</b> ticks the others everywhere, never a flagged one. "
        "<b>Merge onto the kept copy…</b> (the selected file, else the suggested one) copies the "
        "tags it lacks from the other copies, field by field, and points this app's playlists and "
        "set preparation at it, without discarding anything. <b>DJ software playlists…</b> does "
        "the same in Serato crates or Traktor's collection.nml, when you ask for it: a preview "
        "first, each file backed up, refused while that software is running. "
        "<b>Reveal in Finder</b> (or double-click) shows a copy. Tick the copies you don't want "
        "and click <b>Move ticked to Trash…</b>: after a confirmation they go to the Trash "
        "(never deleted outright) and show as missing. One copy of each group must stay. "
        "Playlists of this app listing a discarded copy follow the kept one; when a Serato crate "
        "or a Traktor playlist lists it too, the repair window opens for those entries.",
    ),
    "music-library.md",
)

LIBRARY_HEALTH: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Library health report"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Health report…</b> opens every scanned file's header and tags once (read-only, "
        "no audio decoded) and lists:"
        "<ul><li><b>Unreadable / corrupt</b>: the file can't be parsed or opened.</li>"
        "<li><b>Zero length</b>: an empty (0-byte) file or a 0&nbsp;s duration.</li>"
        "<li><b>Empty title</b> / <b>Empty artist</b>: the tag is missing or blank.</li>"
        "<li><b>Missing artwork</b>: no embedded cover picture.</li>"
        "<li><b>Low bitrate</b>: 128&nbsp;kbps or less.</li></ul>"
        "Untick an issue type or type in the filter box to narrow the list. "
        "<b>Show in library</b> (or double-click) selects the track in the table to fix its tags; "
        "<b>Reveal in Finder</b> shows the file. <b>Export CSV…</b> saves the rows shown.",
    ),
    "music-library.md",
)

LIBRARY_CHANGE_HISTORY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Change history"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Every write this app makes to your files is logged in the library index, so it "
        "survives a restart (Undo only lasts the session): tag edits, <b>Write tags to "
        "selection…</b>, applied analysis suggestions, covers set or removed, <b>Rename "
        "files…</b>, their undos, and duplicates moved to the Trash. <b>Change history…</b> "
        "lists them newest first; select one to see each file's before → after."
        "<ul><li><b>Revert…</b> on a tag change writes the old values back, but only to files "
        "still holding what this app wrote: a tag changed since (in Serato, say) is left "
        "alone and listed.</li>"
        "<li>On a cover change it puts the previous front cover back (or removes the added "
        "one), only while the file still holds the cover this app wrote.</li>"
        "<li>On a rename it moves each file back to its old name, unless another file took "
        "it, and updates the library and this app's playlists.</li>"
        "<li>On a Trash move it puts each copy back where it was, unless another file took its "
        "place. Playlists pointed at the kept copy stay that way.</li></ul>"
        "A revert is itself logged, so it can be reverted too. The last 1000 changes are kept.",
    ),
    "music-library.md",
)

LIBRARY_STATS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Library statistics"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Statistics…</b> charts the tracks the table currently shows (its filters apply; "
        "missing files are left out):"
        "<ul><li><b>Categories</b> and <b>Genres</b>: tracks per confirmed category and per "
        "genre tag.</li>"
        "<li><b>BPM</b>: a histogram in 5&nbsp;BPM steps.</li>"
        "<li><b>Keys</b>: the 24 Camelot keys in wheel order.</li>"
        "<li><b>Added per month</b>: by file modification date.</li>"
        "<li><b>Most played</b>: play counts and never-played tracks, once DJ history is loaded "
        "in the History panel.</li></ul>"
        "Hover a bar for its exact count. The window is a snapshot: reopen it after a scan or a "
        "filter change. Read-only.",
    ),
    "music-library.md",
)

LIBRARY_PLAYLISTS: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Playlists"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<ul><li><b>New from selection</b>: the selected tracks.</li>"
        "<li><b>Auto: sort visible</b>: every visible track, grouped by category, then BPM "
        "range, then key.</li>"
        "<li><b>Auto: match current</b>: the selected track followed by visible tracks "
        "within ±6&nbsp;% BPM and a compatible key.</li>"
        "<li><b>Auto: mix path…</b>: visible tracks chained so each one mixes into the next "
        "(BPM rising, falling or steady), from the selected track, with your BPM tolerance "
        "(±&nbsp;%) and an optional maximum length (both remembered); tracks that don't fit go "
        "to a separate <i>(leftovers)</i> playlist. Only the tracks the current filter shows "
        "are used.</li>"
        "<li><b>New smart playlist…</b>: saved rules (category, BPM range, Camelot key or "
        "compatible keys, not played for N days…) evaluated against the whole library, and "
        "refreshed after every scan, history load, or <b>Refresh smart playlists</b>. "
        "<b>Edit smart rules…</b> changes the selected one.</li></ul>"
        "Import Serato crates, Traktor playlists or a Rekordbox USB export (read only); "
        "export to a new Serato crate or Traktor playlist file where you choose. "
        "<b>Repair Serato and Traktor playlists…</b> finds the entries of your Serato crates and "
        "Traktor playlists whose file is gone and, after you check the list, points them at the "
        "file that replaced it (refused while that software runs, every file backed up first). "
        "<b>Compare with crate…</b> / <b>Compare with Traktor…</b> / <b>Compare with rekordbox…</b> list the tracks only on each "
        "side and the tracks in a different order, without changing either side.",
    ),
    "music-library.md",
)

LIBRARY_HISTORY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Play history"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "<b>Load DJ history</b> reads Serato's and Traktor's own history from "
        "<i>~/Music/_Serato_/History</i> and <i>~/Music/_Traktor/History</i>, and the "
        "rekordbox player history of an export in <i>~/Music/PIONEER</i>; "
        "<b>Load from folder…</b> takes another one (a rekordbox USB stick, say). Each session lists the tracks "
        "played, with the time and deck; double-click one to select it in the table. "
        "Grey rows were only loaded (or pre-listened in Traktor), or aren't in your "
        "indexed folders.<br><br>"
        "<b>Select never played</b> selects the visible tracks no session played, ready "
        "for a playlist. History files are only ever read, never changed.<br><br>"
        "The <b>Gig journal</b> below is yours to write in: a free-text note per gig, not "
        "tied to any track. <b>Add journal entry</b> saves it; double-click an entry to "
        "edit it (the button becomes <b>Save changes</b>); <b>Delete entry</b> removes the "
        "selected one(s). Kept only in this app's own index.",
    ),
    "music-library.md",
)

LIBRARY_SET: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Set preparation"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Build a set by hand: drag tracks from the table into the list (or use <b>Add "
        "selection</b>), then drag them inside the list to reorder. Each track plays once.<br>"
        "The curve shows BPM (blue, left scale) and energy (orange, 1-10, from the Energy tag). "
        "A transition is <span style='color:#d64545'>red</span> and marked ⚠ when the BPM jumps "
        "past your tolerance or the keys clash on the Camelot wheel; dashed grey means a BPM or "
        "key is missing so it can't be checked. Nothing is reordered for you.<br>"
        "The draft is remembered. <b>Save as playlist…</b> stores it as an app playlist; the "
        "export buttons write a new Serato crate or Traktor playlist where you choose.",
    ),
    "music-library.md",
)

STYLE_BLEND: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Mix styles"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Builds a set that alternates two groups of styles from your library, for example reggae, "
        "ragga and dub with psytrance, drum &amp; bass, tribe or hardcore.<ol>"
        "<li>Tick the styles to <b>Start with</b> and the ones to <b>Alternate with</b> (each list "
        "shows how many tracks have a BPM, and their BPM range).</li>"
        "<li>Choose how many tracks per block and the target duration.</li>"
        "<li><b>Build the mix</b>, check the preview (<b>Another version</b> picks other tracks), then "
        "<b>Use this set</b>.</li></ol>"
        "Inside a block, each mix stays within your BPM tolerance. At a switch the BPMs may also "
        "meet by half or double time: dub at 72 BPM into psytrance at 144, ragga at 87 into drum "
        "&amp; bass at 174. Compatible keys are preferred, never required: the <i>Mix in</i> column "
        "says whether the keys match, clash or are unknown. A style comes from the track's genre "
        "category, else its genre tag.",
    ),
    "music-library.md",
)

MAPPING_DIFF: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Compare mappings"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Lists what changed between two mappings by what each trigger <i>does</i>, not "
        "by XML text:<ul>"
        "<li><b>Re-assigned</b>: a trigger now drives a different function.</li>"
        "<li><b>Added</b> / <b>Removed</b>: functions bound only on one side.</li>"
        "<li><b>Changed values</b>: same function, different translation or alias values "
        "(e.g. <i>alias on: 127 → 100</i>).</li>"
        "<li><b>Duplicate count</b>: Serato repeats every trigger (often 10×); a file that "
        "gained or lost copies shows here once, not as many adds or removes.</li></ul>"
        "Functions show their short name (<i>Loop roll</i>); hover a change for the original "
        "Serato tags.<br><br>"
        "Click a row to highlight that control on the layouts and select it in "
        "<b>By Channel</b>. Opened from <b>File → Compare Mapping With…</b> or "
        "<b>File → Compare With Previous Version</b> (the <tt>.bak</tt> kept by the last save).",
    ),
    "mapping-diff.md",
)

# Controller Setup's own panels (plain text, not rich text: kept as they were
# written in controller_setup.py before issue #320 moved them here).

CONTROLLER_SETUP_TAB: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "What is Controller Setup?"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Controller Setup builds a *controller profile* — the map from a device's MIDI "
        "triggers to readable physical control names — for a controller DJ MIDI Studio "
        "doesn't know yet. It does NOT open a Serato mapping for editing; that is "
        "File → Open.\n\n"
        "Workflow: (1) get the triggers — learn them from the hardware under MIDI input, "
        "Import them from an existing Serato XML, Traktor TSI or rekordbox CSV mapping, or Start from a controller "
        "already in the "
        "catalog (a named copy to adapt); (2) type a Section and Name for each "
        "row; (3) Apply / Export to use the profile now or write it to disk.",
    ),
    "controller-setup.md",
)

CONTROLLER_SETUP_CAPTURE: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "MIDI input (learn from controller)"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "MIDI input / learning: tick the input port(s), press Start learning, then press "
        "discrete buttons/pads one at a time — each new trigger becomes a row. Continuous "
        "controls (faders, TRIM/EQ knobs, jog wheels, touch strips) are captured too but "
        "aren't in scope for a profile — delete those rows before exporting.",
    ),
    "controller-setup.md",
)

CONTROLLER_SETUP_IMPORT: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Learn triggers from a mapping"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Learn triggers from a Serato XML or a Traktor TSI mapping: adds one row per "
        "unique (channel, type, control) the file uses. It seeds the profile so you don't "
        "have to press every button on the hardware — it does NOT open the mapping for "
        "editing (that's File → Open Mapping). Mapped functions aren't physical control names, so "
        "Section and Name still have to be filled in by hand. A TSI export can hold several "
        "devices (one per controller); you pick which one to import. After importing you're "
        "offered to open the same file as an editable mapping too.\n\n"
        "A rekordbox CSV (rekordbox ships one per supported device) names its controls: "
        "its buttons and pads arrive with Section and Name filled in; knobs, faders and jogs "
        "are left out.",
    ),
    "controller-setup.md",
)

CONTROLLER_SETUP_APPLY: HelpEntry = (
    QT_TRANSLATE_NOOP("HelpTexts", "Apply / Export"),
    QT_TRANSLATE_NOOP(
        "HelpTexts",
        "Install saves this profile in your Controllers folder (Documents/DJ MIDI Studio/Controllers) "
        "with a copy of its picture, activates it in every view now, and loads it again at every "
        "launch. Installing again under the same name updates it. <b>Share…</b> "
        "opens a pre-filled GitHub issue with the profile JSON so it can be reviewed and shipped as "
        "a built-in (reference images are not included). In Expert mode, one more button "
        "generates a Python catalog module for developers.",
    ),
    "controller-setup.md",
)
