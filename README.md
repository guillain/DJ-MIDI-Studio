# DJ MIDI Studio 🎛️

> The DJ's MIDI workbench: set up and sync any controller, watch your MIDI
> live, play your controller on screen, edit Serato and Traktor mappings
> safely, and get your music library mix-ready.

<p align="center">
  <a href="https://github.com/guillain/DJ-MIDI-Studio/actions/workflows/build-executables.yml"><img src="https://github.com/guillain/DJ-MIDI-Studio/actions/workflows/build-executables.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/guillain/DJ-MIDI-Studio/releases"><img src="https://img.shields.io/github/v/release/guillain/DJ-MIDI-Studio?include_prereleases" alt="Latest release"></a>
  <a href="docs/README.md"><img src="https://img.shields.io/badge/docs-local%20%26%20bundled-6f42c1" alt="Documentation"></a>
</p>

<p align="center">
  <img src="docs/images/layout/dashboard.png" alt="DJ MIDI Studio dashboard" width="900">
</p>

## Table of Contents

- [Highlights](#highlights)
- [Also in the box](#also-in-the-box)
- [Supported hardware and software](#supported-hardware-and-software)
- [Install](#install)
- [Documentation](#documentation)
- [For developers](#for-developers)

## Highlights

### 🎛️ Controller Setup and ⟳ Sync

Teach the app **any** MIDI controller by pressing its buttons, or import a
Serato mapping you already use. No manufacturer documentation needed. Then
record the buttons you always press after plugging in with `● Rec`, and put
**every connected controller** in that state with one click on `⟳ Sync` — or
automatically at launch.
→ [Controller Setup](docs/enduser/features/controller-setup.md) ·
[Controller Sync](docs/enduser/features/controller-sync.md)

<p align="center"><img src="docs/images/layout/controlleur-setup-ddj-xp2.png" alt="Controller Setup" width="800"></p>

### 📡 Live Monitor

Every MIDI message, translated into the physical control and the DJ-software
function it triggers — and the whole app reacts as you play: pads flash,
knobs turn, jog wheels spin, Serato's LED feedback lights up on screen.
→ [Live Monitor](docs/enduser/features/live-monitor.md)

<p align="center"><img src="docs/images/layout/live-monitor.png" alt="Live Monitor" width="800"></p>

### 🎵 Music Library

Scan tens of thousands of tracks, fix tags on a whole selection at once, read
every key on the Camelot wheel, sort tracks into genre categories that follow
your own folders and crates, build harmonic playlists for Serato and
Traktor, and mix styles (reggae / dub blocks into tek, by half or double
time) — without ever touching their data inside your files.
→ [Music Library](docs/enduser/features/music-library.md)

<p align="center"><img src="docs/images/layout/music-library.png" alt="Music Library" width="800"></p>

### 🕹️ Controller Emulator

A clickable twin of your controller on its real photo: click a pad to see
what the mapping does, switch pad modes, latch SHIFT, and turn on
`Live send` to play your DJ software from the screen.
→ [Controller Emulator](docs/enduser/features/controller-emulator.md)

<p align="center"><img src="docs/images/controllers/ddj-xp2.png" alt="Controller Emulator" width="700"></p>

## Also in the box

| | Feature | In one line |
| --- | --- | --- |
| 🗺️ | [Mapping editor](docs/enduser/features/mapping-editor.md) | Serato mappings by channel, deck or physical control; grouped edits, validation, diff before save, rollback |
| 🎧 | [Traktor mappings](docs/enduser/features/traktor-mappings.md) | Open Traktor `.tsi` mappings and re-assign MIDI triggers byte-safely |
| 🎛️ | [rekordbox mappings](docs/enduser/features/rekordbox-mappings.md) | Open rekordbox `.midi.csv` mappings read-only, every bundled device file included |
| 🎚️ | [Mixxx mappings](docs/enduser/features/mixxx-mappings.md) | Open Mixxx `.midi.xml` mappings and re-assign MIDI triggers byte-safely |
| ✅ | [Verify a controller profile](docs/enduser/features/profile-check.md) | Check a profile against your controller (photo-guided, per DJ software), verify its lights, audit it, share the report |
| 🧪 | [Tests menu](docs/enduser/features/hardware-session.md) | Hardware scenarios, Serato MIDI Learn, set recording and analysis, latency test: every check in one menu |
| 🔍 | [Compare mappings](docs/enduser/features/mapping-diff.md) | What changed between two mappings or since the last save, by physical control, highlighted on the layouts |
| ✅ | [Ready for live](docs/enduser/features/live-ready-check.md) | A pre-gig check: decks missing Play/Cue/Sync/Load, conflicting controls, buttons without LED feedback — explained, never auto-fixed |
| 🏷️ | [Readable function names](docs/enduser/features/function-names.md) | `Loop roll` instead of `auto_loop_roll_specific_length` in the trees, search, diff and cheat sheet — original tag on hover |
| ⌨️ | [Command palette](docs/enduser/features/command-palette.md) | Cmd+K, a few letters, Enter: every menu action, tab, mapping function and library track, keyboard-only |
| 🖼️ | [Controller Images](docs/enduser/features/controller-images.md) | Official diagrams and manuals, offline, with real control positions |
| 🖨️ | [Cheat Sheet (PDF)](docs/enduser/features/cheat-sheet.md) | Print the mapping on each controller's photo, one page per pad bank |
| 📸 | [Snapshots](docs/enduser/features/snapshots.md) | Named versions of a mapping, compared with the mapping diff or restored in one undoable step |
| 📋 | [Copy Deck Mappings](docs/enduser/features/deck-copy.md) | Copy one deck's mappings onto another deck, on its own MIDI channel, as one undo step |
| 🎨 | [Atelier](docs/enduser/features/atelier.md) | Design a controller's LED state for each sync scene by clicking its controls on its photo |
| ✏️ | [Designer](docs/enduser/features/surface-designer.md) | Draw a controller from matrices (templates, magnet, colours) and give each control a function per deck and layer; zoom and full screen for a live, export for Serato |
| 🥁 | [Sample Library](docs/enduser/features/sample-library.md) | Short sounds for your pads kept apart from your tracks: type, loop or one-shot, tags and key, listen, drag onto a pad |
| 🧩 | [Layer Map](docs/enduser/features/layer-map.md) | What each control does in every layer — normal, SHIFT, each pad mode — with the free combinations highlighted |
| 🔀 | [MIDI Routing, Clock and Metronome](docs/enduser/features/midi-routing-and-clock.md) | Route MIDI, generate 24 PPQN MIDI Clock from Ableton Link, loop MIDI |
| ⏯️ | [MIDI Macros](docs/enduser/features/midi-macros.md) | Named MIDI message sequences with optional delays, from a menu or a keyboard shortcut |
| ⏱️ | [MIDI Latency Test](docs/enduser/features/midi-latency.md) | Round-trip min / median / max and jitter through a port or device that echoes |
| 🧭 | [First-run setup](docs/enduser/features/first-run-wizard.md) | Detect your controllers, open your Serato mapping, record a sync set — on first launch or from Help |
| 🎛️ | [My controllers](docs/enduser/features/my-controllers.md) | One card per controller: buttons, lights, pads and sounds, DJ software, each with its button |
| 🩺 | [Startup check](docs/enduser/features/startup-check.md) | What's plugged in, what's missing, and the button that fixes each thing — on its own at startup |
| 🌍 | [Mix together](docs/enduser/features/remote-mix.md) | Two DJs in two places, one tempo: Link across, the other DJ's sound on your grid, a shared mixer and a shared controller drawn in the Designer |
| 🪟 | [Workspace and preferences](docs/enduser/features/workspace.md) | Dockable tools, Performance Mode, light/dark theme |
| 🎤 | [Stage Mode](docs/enduser/features/stage-mode.md) | Full-screen, high-contrast Controller Emulator and live MIDI for playing on stage — Esc to exit |
| 🌐 | [Interface language](docs/enduser/features/interface-language.md) | French or German interface (Preferences → Language), or follow the system language |
| 🐞 | [Report a Problem](docs/enduser/features/report-a-problem.md) | Versions, plugins and recent log in an editable preview, opened as a pre-filled GitHub issue |

## Supported hardware and software

- **DJ software:** Serato DJ Pro (`.xml` mappings, crates), Traktor Pro
  (`.tsi` mappings, `collection.nml` playlists), Rekordbox (`.midi.csv`
  mappings, read-only; USB `export.pdb` playlists), Mixxx (`.midi.xml` mappings).
- **Controllers:** Pioneer DDJ-XP2, XDJ-XZ, DDJ-1000, DDJ-FLX4, DDJ-S1, DDJ-FLX10,
  DDJ-REV1, DDJ-REV5, DDJ-800, Numark Mixtrack Pro FX, Hercules DJControl
  Inpulse 500, Behringer CMD LC-1, CMD Micro, CMD Studio 4a, Korg nanoPAD2 — plus any controller through Controller Setup.
  [Verification status](docs/enduser/controller-profiles.md).
  Plus a library of 46 more Pioneer DJ / AlphaTheta profiles (DDJ-400, DDJ-FLX6, DDJ-REV7,
  DJM-S11, XDJ-RX3…) built from rekordbox's own mappings and 115 other-brand profiles
  (Hercules, Numark, Reloop, Denon, Allen & Heath…) built from Mixxx's, installed on demand
  ([profile library](docs/enduser/controller-profiles.md#profile-library)).
- **Systems:** macOS, Windows, Linux.

## Install

📦 Download the archive for your system from the
[latest release](https://github.com/guillain/DJ-MIDI-Studio/releases/latest),
unpack it and run `djmidi`. No Python needed; the documentation and
controller manuals are bundled, so the `Help` menu works offline.

- Check the download against the published `SHA-256` checksums.
- macOS: the app is unsigned; on first launch right-click → `Open`.
- To report a problem, run with `--log-level DEBUG --log-file <path>`.

Then follow the [User guide](docs/enduser/user-guide.md).

## Documentation

| | |
| --- | --- |
| 🎧 [End user documentation](docs/enduser/README.md) | Features, user guide, recipes, supported controllers |
| 🛠️ [Developer documentation](docs/developer/README.md) | Services, architecture, setup, CI/CD, AI-assisted development |
| 📚 [Documentation home](docs/README.md) | Map of every page |
| 📖 [Controller references](controllers/README.md) | Bundled manuals and MIDI message lists |

## For developers

Running from source takes `uv` and Python 3.14:

```bash
uv sync --group dev
uv run djmidi
uv run pytest
```

Start with the [Quickstart](docs/developer/setup/quickstart.md) and the
[services overview](docs/developer/README.md). Releases are built by GitHub
Actions from annotated `v*` tags ([Build and release](docs/developer/cicd/build-and-release.md)).
This project is developed with AI assistance under human review; see
[AI-assisted development](docs/developer/agent/ai-assisted-development.md).

## License

DJ MIDI Studio is free software under the [GNU General Public License v3.0 or later](LICENSE). The release
builds bundle Ableton Link through the GPLv3 `aalink` binding. Controller and DJ-software data come from
official documents, real captures and real files; vendor material (Pioneer photos, rekordbox's built-in
tables) is read on the DJ's machine or kept for personal reference, never relicensed.
