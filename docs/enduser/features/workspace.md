# 🪟 Workspace and preferences

> Arrange tabs and tool windows the way you play, switch to a stage-friendly
> view, and set the app's behavior in one Preferences dialog.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Workspace and preferences

## Table of Contents

- [Tabs and tool windows](#tabs-and-tool-windows)
- [Your files](#your-files)
- [Back up and restore](#back-up-and-restore)
- [Window controls](#window-controls)
- [Performance Mode](#performance-mode)
- [Live tools that look like machines](#live-tools-that-look-like-machines)
- [Preferences](#preferences)
- [Helpful Notes and Help](#helpful-notes-and-help)
- [New version notice](#new-version-notice)
- [Startup time](#startup-time)
- [Related](#related)

## Tabs and tool windows

The main window has four tabs, each with its own pages:

| Tab | Pages |
| --- | --- |
| `Dashboard` | Your setup, your files, your controllers at a glance |
| `Controller` | `My controllers`, `Setup`, `Images`, `Studio`, `Designer`, `Mapping` (`By Channel`, `By Deck`, `By Controller`) |
| `Music` | `Tracks`, `Samples` |
| `Mix Together` | Mixing with a DJ somewhere else |

In simple mode (the default) some pages stay hidden until you click **Show every tool**.

`Live Monitor`, `MIDI Routing`, `MIDI Clock`, `Metronome` and every
`Controller Emulator` are **tool windows**: open them from the `Tools` menu
(the Live Monitor always; the others in Expert mode), keep them docked beside the tabs, or float them as
separate windows. Window size, dock arrangement and each tool's settings
are restored at the next launch.

![All MIDI tools docked](../../images/layout/midi-tools-docked.png)

![Live Monitor floating](../../images/layout/live-monitor-floating.png)

## Your files

Everything that is a file in the app is reachable from the **File** menu,
organized by what it is:

| Menu | What it handles |
| --- | --- |
| `Open Mapping…`, `Open Recent Mapping`, `Save Mapping`, `Save Mapping As…` | The Serato `.xml` or Traktor `.tsi` mapping you edit. It stays where your DJ software keeps it |
| `Restore Previous Version…`, `Show Mapping in Finder` | The version kept by your last save, and where the file is |
| `Compare Mapping With…`, `Compare With Previous Version` | What changed between the open mapping and another file or its `.bak` — see [Compare mappings](mapping-diff.md) |
| `Controller Profile ▸` | The controller profile you build in Controller Setup: new, open or save a draft, learn triggers from a mapping |
| `Import ▸` / `Export ▸` | Serato crates, Traktor playlists and Rekordbox exports for the Music Library, and the Live Monitor log |
| `Back Up Workspace…`, `Restore Workspace…` | Everything below plus your preferences, in one zip — see [Back up and restore](#back-up-and-restore) |
| `Import ▸` / `Export ▸` | Serato crates, Traktor playlists and Rekordbox exports for the Music Library, the Live Monitor log, and the [Cheat Sheet (PDF)](cheat-sheet.md) |

The Dashboard's **Your files** card, first on the row with *Known
controllers* and *MIDI tools*, shows the same things at a glance: the
open mapping and its folder, whether a previous version is kept, your recent
mappings, and your controller sync sets, with a button for each.

Everything the app creates for you lives in one folder you can see, back up
and share, `Documents/DJ MIDI Studio` (⚙ Preferences → `Open folder`):

| Folder | Holds |
| --- | --- |
| `Controllers` | Controller profiles you installed from Controller Setup |
| `Sync` | One initialization [sync set](controller-sync.md) per controller |
| `Macros` | Your [MIDI macros](midi-macros.md), one file each |
| `Drafts` | Controller Setup drafts you saved |
| `Logs` | Live Monitor logs you saved |
| `Exports` | Playlists exported from the Music Library, cheat sheets |

Your Serato and Traktor mappings are not moved there: they stay where your
DJ software keeps them, and the app only remembers where they are.

At launch the app **reopens your last mapping** — with the same DJ software,
without asking again — and the last Controller Setup draft you saved or
opened, so you pick up where you left off. Turn it off in ⚙ Preferences
(`Reopen my last mapping and Controller Setup draft at launch`).

## Back up and restore

`File → Back Up Workspace…` (or ⚙ Preferences → `Back up...`, next to your
files folder) saves, in one `.djmidi-backup.zip`:

- the whole `Documents/DJ MIDI Studio` folder — controller profiles, sync
  sets, drafts, logs and exports;
- your preferences;
- **optionally** the Music Library index — the app asks, showing its size.
  It lists your tracks, categories and playlists, never the audio files, and
  a fresh scan can rebuild it.

The backup is saved in `Exports` by default; earlier backups found there are
never put inside a new one. Your Serato and Traktor mappings are not part of
it — they stay with your DJ software (and every save keeps a previous
version next to them).

`File → Restore Workspace…` (or ⚙ Preferences → `Restore...`) opens a
backup — on another Mac too — and first tells you how many files it will add
and which existing ones it will **overwrite**, then waits for your
confirmation; if the backup holds a library index, a checkbox lets you
restore it too (ticked only when this Mac has none yet). Files you have that
aren't in the backup are kept. A file that isn't a DJ MIDI Studio backup, or
one whose paths would land outside your folders, is refused before anything
is written.

**Restart the app after a restore**: the restored preferences, controller
profiles and library are loaded at launch, so the app offers to quit right
away. Until you restart, saving preferences would overwrite the restored
ones.

## Window controls

Each tool window's title bar has:

- **Dock / Undock** to float it or put it back;
- a **Window** menu (the `☰` button): `Maximize` (again to restore), `Reduce to title bar`
  (again to expand), and `Snap left` / `Snap right` / `Snap to top` /
  `Snap to bottom`;
- **Close**.

On first launch the window is sized to your screen. Every tab scrolls
instead of squeezing its buttons when the window is small.

The other windows follow the same rule on a small screen (a 13" laptop,
900x600 and up): Layer Map, Ready for live, MIDI Latency Test, Library
statistics, the Smart playlist editor, Rename files, Change history, the
Command palette and the first-run setup open no larger than your screen,
and when you drag one smaller it stops while its table or list still shows
a few rows and every label, menu and button stays whole. Stage Mode fills
the screen; out of full screen it stops at a size where the controller
stays usable.

## Performance Mode

`Tools → Performance Mode` hides the trees of `By Channel`, `By Deck` and
`By Controller` and zooms their controller layouts, for a clean view on
stage. Turn it off to get your previous layout back exactly. It isn't kept
after a restart. For a full-screen view with just your controller and the
live MIDI, use [Stage Mode](stage-mode.md) instead.

`Tools → Show all controllers` temporarily shows every registered controller,
including the ones you disabled in Preferences.

## Live tools that look like machines

The tools you play with live look like the gear on your desk, so you tell them
apart at a glance: the **Sampler** and the looper (**Loop what plays**) in the
Designer, the **Live Dashboard**, the **Metronome**, **Stage Mode** and the
mixer of **Mix Together**. Each one is a machine: a metal faceplate
with screws, its name engraved on top with a power light (lit while it plays or
while the clock runs), a backlit screen and rubber keys.

- The **Sampler**'s screen shows its tempo, whether it plays or records, the
  pattern and the step the light is on.
- The looper's screen shows where it is (empty, waiting for the 1, recording,
  playing, adding a layer), its length and layers, and a bar going round with
  the loop.
- The **Live Dashboard**'s **Master** shows the master's name and tempo in big
  digits, with four beat lights (the 1 in red).
- The **Metronome**'s **Transport** shows whether it loops and at what rate,
  with a light that blinks on each tick.
- **Stage Mode** shows the track you play and the newest MIDI message on two
  glowing screens, big enough to read mid-mix.
- In **Mix Together**, each DJ's channel and the master section of the mixer
  are faceplates, with rubber **Cue**, **Mute** and **Flat** keys.
- The **MIDI Clock** panel starts with a clock machine: the master's tempo in
  big digits, whether the clock runs (and the bar), waits for the 1 or is
  stopped, and a light per beat (the 1 in red).
- The **Live Monitor** shows the newest MIDI message on its screen, with how
  many came in and from which port; its power light is on while it listens.
- **MIDI Routing** is a patchbay: the ports a route reads on the left, the
  ports it plays to on the right, a coloured cable per route (dashed when the
  route is off) and a light by each output while routing plays. Click a cable
  to pick its route in the list below.

The faceplate is graphite in the dark theme and brushed aluminium in the light
one. Prefer the app's usual frames? **Preferences → Look → Live
tools** offers **Machines: like hardware** (the default) and **Classic: the
app's usual frames**; the change shows at once. A right-click on any machine
offers the same list (and **My looks…**): the look you pick there is kept too.

The list also holds a **library** of ready-made looks inspired by the
finishes seen on DJ gear: club black with blue screens, battle black with red
lights, a white club mixer, a silver rotary mixer with amber screens, a grey
drum machine with orange keys, vintage cream, and more. In the right-click
menu they sit under **Library: inspired by DJ gear**; **My looks…** can start
from any of them too. **Library…** under the list shows every look as a
small machine: click one to use it. Tick **Also dress my drawn controllers
(Designer)** first and every controller you drew wears it too: one look
everywhere.

Each component can be shown as hardware on its own, the whole window on its
faceplate (fields and lists on screens, buttons as keys, tick boxes as
lights): the Live Dashboard, the Live Monitor, MIDI Routing, the MIDI Clock,
the Metronome (all on by default), each Controller Emulator and every page of
the app: the Dashboard, My controllers, Setup, Images, the Studio, the
Designer, the three Mapping views, Tracks, Samples and Mix Together (off by
default). Tick them under **Live tools as hardware** and **Pages as hardware**
on the same tab, or right-click on the component: **Show … as hardware** switches
it right there. An emulator keeps its choice for its controller.

**My looks…** (under that list) makes your own look. **Start from** a
ready-made one (graphite, silver, cream, night blue or red), give it a
**Name**, then click any of its six colours: the faceplate, the engraving, the
screen, the screen's text, the keys and their text. The small machine below
shows the result as you go. **Save this look** keeps it in the **Looks** folder
of your workspace. It then shows in **Live tools** and in the Designer's
**Skin** list, to dress a controller you drew
([Dress it like a machine](surface-designer.md#dress-it-like-a-machine)). Pick
one of yours in **Look** to change it, or **Delete this look**: what wore it
goes back to Machines. A custom look keeps its colours in the light and the
dark theme. **Export this look…** saves it as a file (in **Exports** by
default) to give to another DJ; **Import a look…** adds a look somebody gave
you. **Propose for the library…** opens a pre-filled issue on the project's
page with the look's colours: say in plain words what finish inspired it (no
brand or model names), then submit it. Nothing leaves the app until you do;
looks the project takes join the library for every DJ.

## Preferences

The **⚙** button at the top right of the menu bar opens Preferences (the
**⟳ Sync** button beside it runs [Controller Sync](controller-sync.md), and
**● Rec** records what it sends).

| Tab | Settings |
| --- | --- |
| General | **The app**: [language](interface-language.md) (applied at the next launch) and expert mode. **When the app starts**: reopen your last mapping and Controller Setup draft, sync controllers, start the Live Monitor when a mapping loads, check for a new version, integration detection. **Your files**: the folder (`Open folder`, `Back up...`, `Restore...`). **Show advanced settings** reveals **Advanced**: `Enable MIDI routing policies`, `Trust external plugins`, log level and file, `Controller Setup default file` |
| Look | Theme (`Follow system`, `Light` — the default, `Dark`), **Live tools** (machines, classic or a look of the library, see [above](#live-tools-that-look-like-machines)), **Library…** and **My looks…**; **Live tools as hardware** and **Pages as hardware**: a tick box per component |
| Sound | Where the pads' sounds play |
| Plugins | Enable or disable each controller and software plugin; `Enable all controllers` / `Disable all controllers` |
| Controller sync | When to sync (on plug-in, on scene change, the DDJ-XP2 following the XDJ-XZ's decks) and your [sync sets](controller-sync.md#manage-sync-sets) |
| Expert (expert mode only) | The app's inner timings and thresholds, in five groups (clock and tempo, controllers and machines, DJ software, tests and checks, recorded sets): for example the pause that starts a new run of taps, the silence that ends a machine's start, when the scene is sent again after Serato starts, the Serato MIDI Learn countdown, the silence that counts as a gap in a recorded set. Each one has its default beside it and **↺** to put it back; **Reset all** puts them all back. Those marked **\*** count from the next launch. |

Safe defaults: detection asks before enabling anything, routing is off, and
external plugins are not trusted. Disabling a controller you don't own hides
it from every selector; it stays listed here to enable again. See
[Plugins](../plugins.md) for external plugins.

## Helpful Notes and Help

**Helpful Notes** opens at startup with quick tips; reopen it with
`Help → Helpful Notes…`. When you close it you can choose not to see it
at startup again.

The **Help** menu opens this documentation, the bundled controller manuals
and the official online references, all offline except the latter.

Every tab and tool window also has **`?` buttons** next to the controls they
explain: click one for a short explanation of that area, and `Open full
guide` for its page of this documentation (bundled, so it works offline).

## New version notice

Once a day at most, a few seconds after launch, the app asks GitHub whether a
newer DJ MIDI Studio release exists. The first time a given version is found
this way, a **What's new** window shows that release's own notes (and an
`Open Release Page` button); after that, the status bar shows it instead,
with an **Update available: vX.Y.Z** link on the right that opens the
release page in your browser. Nothing is ever downloaded or installed for
you: you get the new version from that page, when you choose.

The check runs in the background, so it never slows the app down, and it is
silent when you are offline or GitHub doesn't answer — handy at a gig with
no network. Turn it off in ⚙ Preferences → General (`Check for a new version
at launch`).

`Help → Check for Updates…` checks right away and always tells you the
result: a new version (with a button to open its page), up to date, or
GitHub couldn't be reached.

`Help → First-Run Setup…` reopens the wizard shown on the very first launch
— see [First-run setup](first-run-wizard.md).

`Help → Report a Problem…` prepares a bug report you can read and edit
before it opens as a GitHub issue — see [Report a Problem](report-a-problem.md).

## Startup time

At each launch the execution log (set up in
[Preferences → General](#preferences)) records how long the app took to
show its window, with a breakdown per step:

```text
Startup: time to first window 740 ms -- imports 210 ms, preferences and logging 5 ms, Qt application 30 ms, main window built 470 ms, window shown 20 ms, first window 5 ms (total 740 ms)
```

To start faster, the app only does some work when you first need it: the
Dashboard loads each controller card's photo when you open that card, and
the `Mapping` and `Controller → Images` tabs list your MIDI output ports (for
**Live send**) when you first open them. Include this line when you
[report](report-a-problem.md) a slow start.

## Related

- [First-run setup](first-run-wizard.md)
- [Report a Problem](report-a-problem.md)
- [Interface language](interface-language.md)
- [User guide](../user-guide.md)
- [Controller Sync](controller-sync.md)
- [MIDI Routing, Clock and Metronome](midi-routing-and-clock.md)
