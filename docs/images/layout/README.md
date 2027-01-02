# Layout Screenshot Index 📸

📍 [Docs](../../README.md) › [Images](../README.md) › Layout screenshots

These screenshots show the main DJ MIDI Studio workspace, its mapping views,
and the independent MIDI tools. Most are generated from
`data/xdj_xz-ddj_xp2-4decks.xml` (a Serato mapping); the Controller Setup
sessions below load a recorded hardware profile instead, the Traktor capture
a real `.tsi` export (`data/traktor/xdj-xz-settings.tsi.zip`), and the Music
Library captures a small synthetic, generated-on-the-fly demo collection
(never a real one). The XDJ-XZ is the example controller of the Atelier,
Layer Map, cheat sheet, macro, controller check and "From my live set"
captures. Both come from `scripts/capture_docs_screenshots.py`,
run without physical MIDI hardware.

## Table of Contents

- [In this section](#in-this-section)

## In this section

### Application views

- [Dashboard](dashboard.png)
- [My controllers](my-controllers.png)
- [Startup check](startup-check.png)
- [Replay a set on screen](set-replay.png)
- [Set insights](set-insights.png)
- [Preferences → Look](preferences-look.png)
- [By Channel](by-channel.png)
- [By Deck](by-deck.png)
- [By Controller](by-controller.png)
- [Controller Setup](controlleur-setup.png)
- [Controller Images](controlleur-image.png)
- [Designer](surface-designer.png) — a deck, pads and a mixer matrix, each
  with its background colour
- [Designer from a live set](surface-from-live.png) — a synthetic XDJ-XZ set
- [Atelier](atelier.png) — an XDJ-XZ light scene
- [Mix Together](mix-together.png) — trying alone with the Demo DJ
- [Mix Together: shared controller](mix-together-shared-controller.png) — the
  Designer's surface shared with the other DJs

See also the [Controller Layout Gallery](../controllers/README.md) — one
[Controller Emulator](../../enduser/features/controller-emulator.md)
screenshot per registered controller, not just the two loaded here.

### Controller Setup sessions

Controller Setup with a real hardware-recorded session loaded (`data/controllers/*.json`
— a Controller Setup draft saved from that tab's own `Session` toolbar
group, not a Serato mapping XML), showing the resulting table of learned
MIDI triggers instead of the tab's blank starting state above:

- [DDJ-XP2 session](controlleur-setup-ddj-xp2.png) (`data/controllers/ddj_xp2.json`)
- [XDJ-XZ session](controlleur-setup-xdj-xz.png) (`data/controllers/xdj_xz.json`)
- [XDJ-XZ and DDJ-XP2 combined session](controlleur-setup-xdj-xz-ddj-xp2.png) (`data/controllers/xdj_xz-ddj_xp2.json`)

### Music Library

- [Track table and Track panel](music-library.png) — a fuzzy category
  suggestion selected, ready to confirm
- [Categories panel](music-library-categories.png)
- [Filters](music-library-filters.png) — 170–180 BPM, harmonically
  compatible with 8A
- [Playlists panel](music-library-playlists.png) — an auto-sorted playlist
  and one matched from a seed track
- [Write tags to selection](music-library-bulk-tags.png) — the bulk tag
  dialog, with Genre ticked for a whole folder
- [Cover art](music-library-cover.png) — a generated demo cover embedded
  in the selected track
- [Statistics](music-library-statistics.png) — tracks per category
- [Smart playlist rules](music-library-smart-playlist.png)
- [Rename files](music-library-rename.png) — the preview for a template
- [Change history](music-library-change-history.png) — a tag edit, a cover
  and a rename

### Dialogs

- [Preferences → Controller sync](preferences-controller-sync.png) — two
  recorded controller sync sets
- [First-run setup: controllers](first-run-controllers.png) and
  [mapping](first-run-mapping.png) — demo port names and copies of the
  fixture in a throwaway home folder
- [Layer Map](layer-map.png) — the fixture's XDJ-XZ, its free pad layers and the mapped EXTENSION1 mode
- [Ready for live](live-ready.png) — the report on the fixture
- [MIDI Latency Test](midi-latency.png) — a finished run through a
  simulated, in-process IAC loopback (illustrative timings, no real port)
- [Command palette](command-palette.png) — the query `save`
- [Interface language: Preferences](interface-language-preferences.png) and
  [Dashboard](interface-language-fr.png) in French

### Traktor mapping

- [A real Traktor `.tsi` in By Channel](traktor-tsi.png) — 10 MIDI channels,
  so the column row scrolls sideways instead of squeezing every column

### MIDI tools

- [Live Monitor](live-monitor.png)
- [MIDI Routing](midi-routing.png)
- [MIDI Clock](midi-clock.png)
- [Metronome](metronome.png)

### Window compositions

- [All MIDI tools docked](midi-tools-docked.png)
- [Live Monitor floating](live-monitor-floating.png)
- [MIDI Routing floating](midi-routing-floating.png)
- [MIDI Clock floating](midi-clock-floating.png)
- [Metronome floating](metronome-floating.png)

The screenshots are reference compositions, not an exhaustive catalogue of
every user-defined dock position or window size. See [Screens and Layouts](../../enduser/features/README.md)
for the annotated visual guide.
