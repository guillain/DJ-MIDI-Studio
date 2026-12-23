# 🎧 DJ MIDI Studio for DJs

> Everything you can do with DJ MIDI Studio, feature by feature: set up and
> sync your controllers, watch your MIDI live, organize your music, and play
> your controller on screen.

📍 [Docs](../README.md) › End user

![DJ MIDI Studio dashboard](../images/layout/dashboard.png)

## Table of Contents

- [Highlights](#highlights)
- [Also in the box](#also-in-the-box)
- [Get started](#get-started)
- [Simple mode and Expert mode](#simple-mode-and-expert-mode)
- [In this section](#in-this-section)

## Highlights

### 🎛️ Controller Setup and ⟳ Sync

Teach the app **any** MIDI controller by pressing its buttons, or by
importing a Serato mapping you already use. Name the controls, apply, and
the controller shows up everywhere. Then record the buttons you always press
after plugging in with `● Rec`, and bring **every connected controller** to
that state with one click on `⟳ Sync` — or automatically at launch.

→ [Controller Setup](features/controller-setup.md) ·
[Controller Sync](features/controller-sync.md)

![Controller Setup](../images/layout/controlleur-setup-ddj-xp2.png)

### 📡 Live Monitor

Every MIDI message, already translated into the physical control (`PAD ·
Pad 3`) and the DJ-software function it triggers. As you play, the whole app
reacts: pads flash, knobs turn, held buttons glow, jog wheels spin, and even
Serato's LED feedback lights up on screen.

→ [Live Monitor](features/live-monitor.md)

![Live Monitor](../images/layout/live-monitor.png)

### 🎵 Music Library

Scan tens of thousands of tracks without freezing, fix tags on a whole
selection in one step, read every key on the Camelot wheel, sort tracks into
genre categories that follow your own folders and crates, and generate
harmonic playlists exported to Serato crates or Traktor playlists, or a set
that alternates styles (reggae / dub with tek, by half or double time). Serato
and Traktor data inside your files is never touched.

→ [Music Library](features/music-library.md)

![Music Library](../images/layout/music-library.png)

### 🕹️ Controller Emulator

A clickable twin of your controller, drawn on its real photo. Click a pad to
see exactly what the mapping does; switch pad modes, latch SHIFT, turn the
knobs — and switch on `Live send` to play your DJ software from the screen.
Open several, one per controller.

→ [Controller Emulator](features/controller-emulator.md)

![DDJ-XP2 Controller Emulator](../images/controllers/ddj-xp2.png)

## Also in the box

| | Feature | In one line |
| --- | --- | --- |
| 🗺️ | [Mapping editor](features/mapping-editor.md) | Serato mappings by channel, deck or physical control; safe edits, validation, diff before save |
| 🎧 | [Traktor mappings](features/traktor-mappings.md) | Open Traktor `.tsi` mappings and re-assign MIDI triggers |
| 🎛️ | [rekordbox mappings](features/rekordbox-mappings.md) | Open rekordbox `.midi.csv` mappings read-only |
| 🎚️ | [Mixxx mappings](features/mixxx-mappings.md) | Open Mixxx `.midi.xml` mappings and re-assign MIDI triggers byte-safely |
| ✅ | [Verify a controller profile](features/profile-check.md) | Check a profile against your controller (photo-guided, per DJ software), verify its lights, audit it, share the report |
| 🧪 | [Tests menu](features/hardware-session.md) | Hardware scenarios, Serato MIDI Learn, set recording and analysis, latency test: every check in one menu |
| 🔍 | [Compare mappings](features/mapping-diff.md) | What changed between two mappings, by physical control |
| ✅ | [Ready for live](features/live-ready-check.md) | Pre-gig check: missing Play/Cue/Sync/Load, conflicts, unlit buttons |
| 🏷️ | [Readable function names](features/function-names.md) | Short names for Serato function tags, original tag on hover |
| ⌨️ | [Command palette](features/command-palette.md) | Cmd+K: one search over actions, tabs, functions and tracks |
| 🖼️ | [Controller Images](features/controller-images.md) | Official diagrams and manuals, offline |
| 🖨️ | [Cheat Sheet (PDF)](features/cheat-sheet.md) | Print the mapping on each controller's photo |
| 📸 | [Snapshots](features/snapshots.md) | Named versions of a mapping: compare, restore, delete |
| 📋 | [Copy Deck Mappings](features/deck-copy.md) | One deck's mappings copied onto another, channel by channel |
| 🎨 | [Atelier](features/atelier.md) | A controller's LED state per sync scene, designed on its photo |
| ✏️ | [Designer](features/surface-designer.md) | Draw a controller from matrices, a function per control; full screen for a live |
| 🥁 | [Sample Library](features/sample-library.md) | Short sounds for your pads, apart from your tracks: type, tags, key, listen, drag onto a pad |
| 🧩 | [Layer Map](features/layer-map.md) | Every control × every layer (normal, SHIFT, pad modes), free spots highlighted |
| 🔀 | [MIDI Routing, Clock and Metronome](features/midi-routing-and-clock.md) | Route MIDI, MIDI Clock from Ableton Link, MIDI loops |
| ⏯️ | [MIDI Macros](features/midi-macros.md) | Named MIDI message sequences with optional delays, from a menu or a shortcut |
| ⏱️ | [MIDI Latency Test](features/midi-latency.md) | Round-trip latency and jitter through a port or device that echoes |
| 🧭 | [First-run setup](features/first-run-wizard.md) | Detect your controllers, open your Serato mapping, record a sync set |
| 🎛️ | [My controllers](features/my-controllers.md) | One card per controller: what is done, what is left, and the button for it |
| 🩺 | [Startup check](features/startup-check.md) | What's plugged in, what's missing, and the button that fixes each thing |
| 🌍 | [Mix together](features/remote-mix.md) | Two DJs in two places, one tempo: shared mixer, sound and controller |
| 🪟 | [Workspace and preferences](features/workspace.md) | Dockable tools, Performance Mode, Preferences |
| 🎤 | [Stage Mode](features/stage-mode.md) | Full-screen, high-contrast emulator and live MIDI, Esc to exit |
| 🌐 | [Interface language](features/interface-language.md) | French or German interface, or follow the system language |
| 🐞 | [Report a Problem](features/report-a-problem.md) | An editable bug report, opened as a pre-filled GitHub issue |

Supported out of the box: Serato DJ Pro and Traktor mappings, Mixxx mappings, rekordbox mappings (read-only); DDJ-XP2,
XDJ-XZ, DDJ-1000, DDJ-FLX4, DDJ-S1, DDJ-FLX10, DDJ-REV1, DDJ-REV5, DDJ-800, Numark
Mixtrack Pro FX, Hercules DJControl Inpulse 500, Behringer CMD LC-1, CMD Micro and CMD Studio 4a, and Korg nanoPAD2 — and any other
controller through Controller Setup — plus 46 Pioneer DJ / AlphaTheta profiles
from rekordbox's mappings and 115 other-brand profiles from Mixxx's, installed on demand from the
[profile library](controller-profiles.md#profile-library). See
[Supported controllers](controller-profiles.md).

## Get started

1. Download the archive for your system from the
   [latest release](https://github.com/guillain/DJ-MIDI-Studio/releases/latest),
   unpack it and run `djmidi`. No Python needed.
2. Follow the [User guide](user-guide.md): first launch, opening a mapping,
   and the everyday workflow.
3. Pick a feature above, or try a ready-made recipe in
   [End-to-end examples](examples.md).

## Simple mode and Expert mode

The app opens in **simple mode**: the Dashboard, your controllers (Setup,
Images, By Controller), Music and Mix Together, with the menu commands most
DJs need. **Show every tool** (top right of the Dashboard) or **Expert mode**
in Preferences adds the mapping lists by channel and by deck, the Studio, the
MIDI tools (MIDI Routing, MIDI Clock, Metronome), the developer and MIDI reference pages of the Help menu and every menu
command. Nothing is removed in simple mode: a button that needs an expert page
still opens it.

Simple mode also lightens the busiest screens:

- **Menus**: **Tools** keeps the **Command Palette** (search everything), the
  **Live Monitor** and **New Controller Emulator…**; **Tests** keeps one door,
  the **Test Center**, which shows every test and tool as a card (the full
  list, *All Tests and Tools*, is an expert menu). The **Live Dashboard** and
  **Stage Mode** buttons stay at the top right.
- **Dashboard**: only the controllers plugged in, the steps that need you
  with their buttons, and your own mapping one click away.
- **By Controller**, **Images** and the controller tabs under the mapping
  views: only the controllers you own (plugged in, or named in the mapping's
  file name, like `xdj_xz-ddj_xp2-4decks.xml`), not every model whose notes
  happen to match; they follow when you plug a controller in.
- **Music**: Analyse BPM/key stays; the reports (duplicates, health,
  statistics, change history), the file renaming and moving, the playlist
  comparisons and the Categories tab are expert tools.
- **Controller Setup**: the MIDI Output box (sending raw messages by hand) is
  an expert tool.
- **Macros**: the Max gap and Only in scenes rows and Add sync set… are expert
  options; when the steps read as your controller's features ("Pad 1:
  press"), the raw Channel / Data columns step aside.
- **Top bar**: ● Rec, Scene and ⟳ Sync (recording and switching the
  controllers' light set-ups) are expert tools; the sets you recorded still
  play at launch and when you plug a controller in.

## In this section

| Page | What it covers |
| --- | --- |
| [User guide](user-guide.md) | Install, first launch, supported files, everyday workflow, logs, command-line MIDI |
| [Features](features/README.md) | One page per feature |
| [End-to-end examples](examples.md) | Step-by-step recipes |
| [Supported controllers](controller-profiles.md) | Built-in controllers, their sources and verification status, custom profiles |
| [MIDI Clock compatibility](midi-clock-compatibility.md) | What works with Serato, Traktor and Rekordbox, and why |
| [Plugins](plugins.md) | Installing and trusting external plugins |
