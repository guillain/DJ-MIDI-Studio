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

**For DJs, not programmers.** Plug in your controller: the app recognises it, tells you what is missing
and offers the button that fixes it. It works beside **Serato DJ Pro, Traktor, rekordbox and Mixxx**,
and it never changes their files or your music unless you click the feature made for exactly that.

## Table of Contents

- [Features](#features)
  - [Your controllers](#your-controllers)
  - [DJ software mappings](#dj-software-mappings)
  - [Live and on stage](#live-and-on-stage)
  - [Music and sets](#music-and-sets)
  - [Tests and checks](#tests-and-checks)
  - [The app](#the-app)
- [Supported hardware and software](#supported-hardware-and-software)
- [Install](#install)
- [Documentation](#documentation)
- [Community](#community)
- [For developers](#for-developers)
- [License](#license)

## Features

Every feature has its own page (also bundled in the app, `Help` menu), and every tab has a `?` button.
The app opens in **simple mode** with the essentials; **Show every tool** reveals the rest.

### Your controllers

Plug in any controller: the app recognises it, checks it, and lets you design what it does and how it lights up.

| | Feature | What it does |
| --- | --- | --- |
| 🎛️ | [My controllers](docs/enduser/features/my-controllers.md) | One card per controller: buttons, lights, pads and sounds, DJ software — each with the button that does it |
| 🩺 | [Startup check](docs/enduser/features/startup-check.md) | What's plugged in, what's missing, and the button that fixes each thing — on its own at startup |
| 🧭 | [First-run setup](docs/enduser/features/first-run-wizard.md) | Detect your controllers, open your Serato mapping, record a sync set — on first launch or from Help |
| 🎛️ | [Controller Setup](docs/enduser/features/controller-setup.md) | Teach the app any controller by pressing its buttons, or import a mapping you already use — no manufacturer docs needed |
| ✅ | [Verify a controller profile](docs/enduser/features/profile-check.md) | Press what is framed on the photo, check every light, audit, share the result with the project |
| 🖼️ | [Controller Images](docs/enduser/features/controller-images.md) | Official diagrams and manuals, offline, with the real position of every control |
| 🕹️ | [Controller Emulator](docs/enduser/features/controller-emulator.md) | A clickable twin of your controller on its photo: pad modes, SHIFT, and Live send to play your DJ software from the screen |
| ⟳ | [Controller Sync](docs/enduser/features/controller-sync.md) | Record the buttons you press after plugging in, then put every controller in that state with one click |
| 🎨 | [Studio (light scenes)](docs/enduser/features/atelier.md) | Design what each light shows, per scene, by clicking the controls on the photo |
| ✏️ | [Designer](docs/enduser/features/surface-designer.md) | Draw a controller from matrices and give each control a function per deck and layer; full screen for a live, export for Serato |
| 🧩 | [Layer Map](docs/enduser/features/layer-map.md) | What each control does in every layer — normal, SHIFT, each pad mode — with the free combinations highlighted |

<p align="center"><img src="docs/images/layout/controlleur-setup-ddj-xp2.png" alt="Controller Setup" width="800"></p>

<p align="center"><img src="docs/images/layout/surface-designer.png" alt="Designer" width="800"></p>

### DJ software mappings

Open the mapping your DJ software uses, see it on your controller, change it safely.

| | Feature | What it does |
| --- | --- | --- |
| 🗺️ | [Mapping editor](docs/enduser/features/mapping-editor.md) | Serato mappings by channel, deck or physical control; grouped edits, validation, diff before save, rollback |
| 🎧 | [Traktor mappings](docs/enduser/features/traktor-mappings.md) | Open Traktor `.tsi` mappings and re-assign MIDI triggers byte-safely |
| 🎛️ | [rekordbox mappings](docs/enduser/features/rekordbox-mappings.md) | Open rekordbox `.midi.csv` mappings read-only, every bundled device file included |
| 🎚️ | [Mixxx mappings](docs/enduser/features/mixxx-mappings.md) | Open Mixxx `.midi.xml` mappings and re-assign MIDI triggers byte-safely |
| ✅ | [Ready for live](docs/enduser/features/live-ready-check.md) | A pre-gig check: decks missing Play/Cue/Sync/Load, conflicting controls, buttons without LED feedback — explained, never auto-fixed |
| 🔍 | [Compare mappings](docs/enduser/features/mapping-diff.md) | What changed between two mappings or since the last save, by physical control, highlighted on the layouts |
| 📸 | [Snapshots](docs/enduser/features/snapshots.md) | Named versions of a mapping, compared or restored in one undoable step |
| 📋 | [Copy Deck Mappings](docs/enduser/features/deck-copy.md) | Copy one deck's mappings onto another deck, on its own MIDI channel, as one undo step |
| 🏷️ | [Readable function names](docs/enduser/features/function-names.md) | `Loop roll` instead of `auto_loop_roll_specific_length`, the original tag on hover |
| 🖨️ | [Cheat Sheet](docs/enduser/features/cheat-sheet.md) | Print the mapping on each controller's photo (PDF or web page), one page per pad bank |

<p align="center"><img src="docs/images/layout/by-controller.png" alt="A Serato mapping by physical control" width="800"></p>

### Live and on stage

While you play: see every message, keep every machine on the beat, play from anywhere.

| | Feature | What it does |
| --- | --- | --- |
| 📡 | [Live Monitor](docs/enduser/features/live-monitor.md) | Every MIDI message, named and mapped, with the whole app lighting up as you play; record your live set |
| 🎤 | [Stage Mode](docs/enduser/features/stage-mode.md) | Full-screen, high-contrast emulator and live MIDI for the stage — Esc to exit |
| 🔀 | [MIDI Routing, Clock and Live Dashboard](docs/enduser/features/midi-routing-and-clock.md) | Route MIDI, send a 24 PPQN clock from Ableton Link to your machines, and check the whole rig on one screen |
| ⏯️ | [MIDI Macros](docs/enduser/features/midi-macros.md) | Named sequences of MIDI messages, from a menu, a keyboard shortcut or a button on your controller |
| 🌍 | [Mix together](docs/enduser/features/remote-mix.md) | Two DJs in two places, one tempo: Link across, the other DJ's sound on your grid, a shared mixer and controller |

<p align="center"><img src="docs/images/layout/live-monitor.png" alt="Live Monitor" width="800"></p>

### Music and sets

Your collection, ready to mix — without ever changing your DJ software's data.

| | Feature | What it does |
| --- | --- | --- |
| 🎵 | [Music Library](docs/enduser/features/music-library.md) | Scan your tracks, fix tags in bulk, Camelot keys, genre categories, harmonic playlists and style mixes, export to Serato, Traktor, rekordbox or a USB drive |
| 🥁 | [Sample Library](docs/enduser/features/sample-library.md) | Short sounds for your pads, apart from your tracks: type, loop or one-shot, tags and key, listen, drag onto a pad |
| 🎚️ | [Stems](docs/enduser/features/stems.md) | A track split into vocals, drums, bass and melody on your Mac, for four decks of a standalone player |
| 🗂️ | [My sets](docs/enduser/features/set-catalogue.md) | Every live set you recorded: title, tags, notes, and its analysis |
| 📈 | [Set insights](docs/enduser/features/set-insights.md) | What your sets say: styles, timeline and gaps, two sets side by side, every track you played |

<p align="center"><img src="docs/images/layout/music-library.png" alt="Music Library" width="800"></p>

### Tests and checks

Before the gig: check the gear, the software and the timing, with a report to share.

| | Feature | What it does |
| --- | --- | --- |
| 🧪 | [Tests menu and Test Center](docs/enduser/features/hardware-session.md) | Every check in one place: hardware scenarios, Serato MIDI Learn and export checks, set recording and analysis |
| ⏱️ | [MIDI Latency Test](docs/enduser/features/midi-latency.md) | Round-trip min / median / max and jitter through a port or device that echoes |

### The app

Find anything fast, in your language, and get help when something goes wrong.

| | Feature | What it does |
| --- | --- | --- |
| 🪟 | [Workspace and preferences](docs/enduser/features/workspace.md) | Tabs and tool windows, simple and expert mode, backups, light/dark theme, every setting in Preferences |
| 🎨 | [Looks: the app as hardware](docs/enduser/features/looks.md) | Live tools and any window drawn like DJ gear: a library of looks, your own, shared with other DJs |
| ⌨️ | [Command palette](docs/enduser/features/command-palette.md) | Cmd+K, a few letters, Enter: every menu action, tab, mapping function and library track |
| 🌐 | [Interface language](docs/enduser/features/interface-language.md) | English, French or German, or follow the system language |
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

## Community

| | |
| --- | --- |
| 🤝 [Contributing](CONTRIBUTING.md) | Report a bug, check a controller you own, translate, or send code |
| 💬 [Getting help](SUPPORT.md) | Where to look first, and how to ask |
| 🔒 [Security policy](SECURITY.md) | Report a vulnerability privately |
| 🫶 [Code of Conduct](CODE_OF_CONDUCT.md) | How we treat each other here |
| 📝 [Changelog](CHANGELOG.md) | Where each release's notes live |

## For developers

Running from source takes `uv` and Python 3.14:

```bash
uv sync --group dev
uv run djmidi
uv run pytest -n auto -q
```

Start with the [Quickstart](docs/developer/setup/quickstart.md) and the
[services overview](docs/developer/README.md). Every merge to `main` is tagged and released by GitHub
Actions ([Build and release](docs/developer/cicd/build-and-release.md)).
This project is developed with AI assistance under human review; see
[AI-assisted development](docs/developer/agent/ai-assisted-development.md).

## License

DJ MIDI Studio is free software under the [GNU General Public License v3.0 or later](LICENSE). The release
builds bundle Ableton Link through the GPLv3 `aalink` binding. Controller and DJ-software data come from
official documents, real captures and real files; vendor material (Pioneer photos, rekordbox's built-in
tables) is read on the DJ's machine or kept for personal reference, never relicensed.
