# 🎧 DJ MIDI Studio for DJs

> Everything you can do with DJ MIDI Studio, feature by feature: set up and
> sync your controllers, watch your MIDI live, organize your music, and play
> your controller on screen.

📍 [Docs](../README.md) › End user

![DJ MIDI Studio dashboard](../images/layout/dashboard.png)

## Table of Contents

- [Highlights](#highlights)
- [Every feature, by category](#every-feature-by-category)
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

## Every feature, by category

### Your controllers

Plug in any controller: the app recognises it, checks it, and lets you design what it does and how it lights up.

| | Feature | What it does |
| --- | --- | --- |
| 🎛️ | [My controllers](features/my-controllers.md) | One card per controller: buttons, lights, pads and sounds, DJ software — each with the button that does it |
| 🩺 | [Startup check](features/startup-check.md) | What's plugged in, what's missing, and the button that fixes each thing — on its own at startup |
| 🧭 | [First-run setup](features/first-run-wizard.md) | Detect your controllers, open your Serato mapping, record a sync set — on first launch or from Help |
| 🎛️ | [Controller Setup](features/controller-setup.md) | Teach the app any controller by pressing its buttons, or import a mapping you already use — no manufacturer docs needed |
| ✅ | [Verify a controller profile](features/profile-check.md) | Press what is framed on the photo, check every light, audit, share the result with the project |
| 🖼️ | [Controller Images](features/controller-images.md) | Official diagrams and manuals, offline, with the real position of every control |
| 🕹️ | [Controller Emulator](features/controller-emulator.md) | A clickable twin of your controller on its photo: pad modes, SHIFT, and Live send to play your DJ software from the screen |
| ⟳ | [Controller Sync](features/controller-sync.md) | Record the buttons you press after plugging in, then put every controller in that state with one click |
| 🎨 | [Studio (light scenes)](features/atelier.md) | Design what each light shows, per scene, by clicking the controls on the photo |
| ✏️ | [Designer](features/surface-designer.md) | Draw a controller from matrices and give each control a function per deck and layer; full screen for a live, export for Serato |
| 🧩 | [Layer Map](features/layer-map.md) | What each control does in every layer — normal, SHIFT, each pad mode — with the free combinations highlighted |

### DJ software mappings

Open the mapping your DJ software uses, see it on your controller, change it safely.

| | Feature | What it does |
| --- | --- | --- |
| 🗺️ | [Mapping editor](features/mapping-editor.md) | Serato mappings by channel, deck or physical control; grouped edits, validation, diff before save, rollback |
| 🎧 | [Traktor mappings](features/traktor-mappings.md) | Open Traktor `.tsi` mappings and re-assign MIDI triggers byte-safely |
| 🎛️ | [rekordbox mappings](features/rekordbox-mappings.md) | Open rekordbox `.midi.csv` mappings read-only, every bundled device file included |
| 🎚️ | [Mixxx mappings](features/mixxx-mappings.md) | Open Mixxx `.midi.xml` mappings and re-assign MIDI triggers byte-safely |
| ✅ | [Ready for live](features/live-ready-check.md) | A pre-gig check: decks missing Play/Cue/Sync/Load, conflicting controls, buttons without LED feedback — explained, never auto-fixed |
| 🔍 | [Compare mappings](features/mapping-diff.md) | What changed between two mappings or since the last save, by physical control, highlighted on the layouts |
| 📸 | [Snapshots](features/snapshots.md) | Named versions of a mapping, compared or restored in one undoable step |
| 📋 | [Copy Deck Mappings](features/deck-copy.md) | Copy one deck's mappings onto another deck, on its own MIDI channel, as one undo step |
| 🏷️ | [Readable function names](features/function-names.md) | `Loop roll` instead of `auto_loop_roll_specific_length`, the original tag on hover |
| 🖨️ | [Cheat Sheet](features/cheat-sheet.md) | Print the mapping on each controller's photo (PDF or web page), one page per pad bank |

### Live and on stage

While you play: see every message, keep every machine on the beat, play from anywhere.

| | Feature | What it does |
| --- | --- | --- |
| 📡 | [Live Monitor](features/live-monitor.md) | Every MIDI message, named and mapped, with the whole app lighting up as you play; record your live set |
| 🎤 | [Stage Mode](features/stage-mode.md) | Full-screen, high-contrast emulator and live MIDI for the stage — Esc to exit |
| 🔀 | [MIDI Routing, Clock and Live Dashboard](features/midi-routing-and-clock.md) | Route MIDI, send a 24 PPQN clock from Ableton Link to your machines, and check the whole rig on one screen |
| ⏯️ | [MIDI Macros](features/midi-macros.md) | Named sequences of MIDI messages, from a menu, a keyboard shortcut or a button on your controller |
| 🌍 | [Mix together](features/remote-mix.md) | Two DJs in two places, one tempo: Link across, the other DJ's sound on your grid, a shared mixer and controller |

### Music and sets

Your collection, ready to mix — without ever changing your DJ software's data.

| | Feature | What it does |
| --- | --- | --- |
| 🎵 | [Music Library](features/music-library.md) | Scan your tracks, fix tags in bulk, Camelot keys, genre categories, harmonic playlists and style mixes, export to Serato, Traktor, rekordbox or a USB drive |
| 🥁 | [Sample Library](features/sample-library.md) | Short sounds for your pads, apart from your tracks: type, loop or one-shot, tags and key, listen, drag onto a pad |
| 🎚️ | [Stems](features/stems.md) | A track split into vocals, drums, bass and melody on your Mac, for four decks of a standalone player |
| 🗂️ | [My sets](features/set-catalogue.md) | Every live set you recorded: title, tags, notes, and its analysis |
| 📈 | [Set insights](features/set-insights.md) | What your sets say: styles, timeline and gaps, two sets side by side, every track you played |

### Tests and checks

Before the gig: check the gear, the software and the timing, with a report to share.

| | Feature | What it does |
| --- | --- | --- |
| 🧪 | [Tests menu and Test Center](features/hardware-session.md) | Every check in one place: hardware scenarios, Serato MIDI Learn and export checks, set recording and analysis |
| ⏱️ | [MIDI Latency Test](features/midi-latency.md) | Round-trip min / median / max and jitter through a port or device that echoes |

### The app

Find anything fast, in your language, and get help when something goes wrong.

| | Feature | What it does |
| --- | --- | --- |
| 🪟 | [Workspace and preferences](features/workspace.md) | Tabs and tool windows, simple and expert mode, backups, light/dark theme, every setting in Preferences |
| 🎨 | [Looks: the app as hardware](features/looks.md) | Live tools and any window drawn like DJ gear: a library of looks, your own, shared with other DJs |
| ⌨️ | [Command palette](features/command-palette.md) | Cmd+K, a few letters, Enter: every menu action, tab, mapping function and library track |
| 🌐 | [Interface language](features/interface-language.md) | English, French or German, or follow the system language |
| 🐞 | [Report a Problem](features/report-a-problem.md) | Versions, plugins and recent log in an editable preview, opened as a pre-filled GitHub issue |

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
