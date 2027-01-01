# 🧪 Tests menu and hardware scenarios

> 🧪 Every functional test and hardware check in one menu, **`Tests`**
> (between `Macros` and `Help`): step-by-step scenarios on real controllers
> and DJ software, Serato MIDI Learn, a guided check of Export for Serato, set recording and analysis, and the
> MIDI latency test.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Tests menu

## Table of Contents

- [The Tests menu](#the-tests-menu)
- [Clean test](#clean-test)
- [Why](#why)
- [Open it](#open-it)
- [Run a check](#run-a-check)
- [The checks](#the-checks)
- [Share the report](#share-the-report)
- [Serato MIDI Learn](#serato-midi-learn)
- [Check a Serato export](#check-a-serato-export)
- [Related](#related)

## The Tests menu

**Start with `Tests → Test Center…`** (Ctrl+Shift+T, ⌘⇧T on a Mac). On top,
*Clean test* lists what the app does by itself ([below](#clean-test)). Then
*Next for your rig* lists what your plugged-in gear still needs (a controller
never checked, lights never probed…), each with the button that fixes it
(**Probe its lights**, **Check it**…, or **Check again** once you've plugged it in). Below, every test as a
card, grouped by what you want to know: **My controllers**, **My DJ software**,
**My live**. `Live Dashboard…` sits right under it; every other tool is one
submenu away in `All Tests and Tools`.

| Entry | What it does |
| --- | --- |
| **Hardware Scenarios…** | The checklist below: each scenario's steps, a capture, pass / fail and a report |
| **Check a Controller…** | [Verify a controller profile](profile-check.md), control by control and light by light |
| **Serato MIDI Learn…** | Teach Serato the notes the app sends on the IAC bus ([below](#serato-midi-learn)) |
| **Check a Serato Export…** | Try what [Export for Serato](surface-designer.md) writes in Serato, one function at a time ([below](#check-a-serato-export)) |
| **Record a Live Set** | Starts the [Live Monitor](live-monitor.md)'s set recording |
| **Analyse a Set…** | Which controls a recorded set used, how often, in which order |
| **MIDI Latency Test…** | [Round-trip latency](midi-latency.md) through a port that echoes |

## Clean test

A test only tells the truth when nothing else acts at the same time. The
*Clean test* box of the Test Center lists everything the app does by itself:
the macros a controller press fires, the sync sets sent when a controller is
plugged in or at launch, the pads that play a sound, the DDJ-XP2 following the
XDJ-XZ, MIDI Clock at launch. It also names what can blur a test from outside:
an input that keeps sending dozens of messages a second (a machine playing, a
sequencer or a drum machine, does: click **“…” is an instrument** and it is never
listed again (⚙ **Preferences** → **Advanced** lists them, **Remove** takes one back); anything else, unplug it or untick it in your DJ software), and *Enable Output Lighting* when it is on in Serato DJ Pro (read only, nothing is
changed in Serato): untick it before a test or a Serato MIDI Learn, they go wrong with it on.

**Pause what acts by itself** before a test: macros fired by presses, syncs
on plug-in and pad sounds wait (⏸ in the list). A **⏸ Test mode · Resume**
lamp stays next to the menus (and in Stage Mode) while it's on: click it, or
**Resume what acts by itself**, when you're done. Nothing is changed in your
files, and quitting the app resumes everything. The deck follow and the
launch-time sends are listed but not paused: turn them off in
**⚙ Preferences** if a test needs it.

Some checks know what they must see. Their capture lists what is **still to
see** (each move named as you do it) and the check is marked passed by itself
once everything is there. A check that needs nothing else acting offers
**Pause what acts by itself** (the [clean test](#clean-test)) before you start.

## Why

Some answers can't come from documentation. For example, the DDJ-XP2's
official MIDI list and rekordbox's own mapping disagree on two note numbers,
and nobody has recorded what the CMD jog wheels send. This window lists those
open questions, in one place, for whoever has the hardware.

## Open it

**`Tests` → `Hardware Scenarios…`**. The window can stay open beside the app.
What you do is saved as you go (`Exports/hardware-session.json` in the
workspace), so a session can be continued another day.

## Run a check

1. Pick a check on the left and read its steps. The checks are grouped by
   controller, then Serato, Traktor, lights and the app; each heading says
   how many of its checks are done. For a new controller, start with
   **Any controller: find every light** (under lights): the steps that found
   all the lights of the CMD LC-1, in order. Every controller of the catalog has its
   test bench under its heading: **Check every control** (Check a Controller
   on it) and **Find every light** (its Lights tab), each with a button that
   opens it on that controller.
2. For a check that listens to the controller, click **`Start capture`**,
   do what the steps say, then click **`Stop capture`**. Every message
   received is listed. The line under the list says what the capture means.
   For the DDJ-XP2 loop buttons, it says which source the notes you pressed
   agree with. **`Clear capture`** starts again.
3. A check done in another tool has a button that opens it (Check a
   Controller, Serato MIDI Learn, Record a live set, the Studio tab, the
   macros, the Startup Check).
4. Mark the check **`Pass`**, **`Fail`** or **`Skip`**, and write what you saw
   in the note. **`Reset`** brings it back to *to do*.

The app listens through the [Live Monitor](live-monitor.md), which is started
for you. While a capture runs, presses only go to the capture: they don't
fire [macros](midi-macros.md). Pitch bend shows as `Pitch Bend` lines, with a
value from 0 to 16383 (8192 is the centre).

## The checks

| Check | What it settles | Issue |
| --- | --- | --- |
| DDJ-XP2: 1/2X and 2X notes | Notes 18 / 19 while Serato runs (rekordbox, this profile); 16 / 17 with no DJ software (official PDF) | #356 |
| CMD Micro jogs | Confirms the jogs (CC 17 / 33, from your Traktor export and Mixxx's mapping) turn on screen | #356 |
| CMD Studio 4a: jogs and pitch faders | Confirms the jogs (CC 26 / 58) turn on screen and the pitch bend comes from the pitch faders, as your Traktor export and Mixxx's mapping say | #356 |
| Atelier: probe the LEDs | Real LED addresses, via [the Studio](atelier.md)'s LED probe | #413 |
| Pioneer pad colours | Which value shows which colour | #413 |
| No freeze during a live session | The freeze fix, and which port sends MIDI bursts | #356 |
| Serato: MIDI-learn the CUE button | Serato's name for Cue (Play, Sync and hot cues are known) | #194 |
| Traktor: import a playlist | Whether Traktor accepts this app's `.nml` | #356 |
| Traktor: learn Sync and Hotcue 1 | Traktor's command numbers for the `.tsi` writer | #233 |
| DDJ-XP2 following the XDJ-XZ: switch both to deck 3 | The follow and the XP2's own lights agree on deck 3 | #550 |
| DDJ-XP2: pad lights with Serato | What a pad's light does when a hot cue is set, pressed, deleted, and with Serato closed | #451 |
| DDJ-XP2: what Serato sends to the lights | Serato's LED messages, spied with MIDI Monitor | #451 |
| DDJ-XP2: the app lights each pad | The pad LEDs, from the Lights tab with Serato closed | #451 |
| Startup Check: each button opens its tool | The Startup Check's buttons | #451 |
| Macros: each one does what its name says | Macros played into Serato | #486 |
| The DDJ-XP2 follows the XDJ-XZ in Serato | The XP2's pads play the deck the XZ is on, through **DJ MIDI Studio Follow** | #550 |
| XDJ-XZ decks 3 and 4 light the right side of its photo | Decks 1/3 light the left side, 2/4 the right, on [the photo](controller-images.md) | #550 |
| CMD LC-1: one deck per column of pads | *On decks → One deck per column* in [the Designer](surface-designer.md), played in Serato | #413 |
| CMD LC-1: the rings of LEDs of the sound knobs | A sound knob's ring follows it, and shows what *Ring at rest* says | #413 |
| Record a set and analyse it | Named controls and repeated gestures in a real set | #488 |

## Share the report

**`Copy report`** or **`Save report…`** gives the whole session as Markdown,
in English. It contains the results, your notes and the captured messages.
Paste it into the issue each check names. The app never sends anything
itself.

## Serato MIDI Learn

Macros and scenes sent to the IAC bus only reach Serato's functions once
Serato has learned their notes. **`Tests` → `Serato MIDI Learn…`** walks
through them: deck 1 and 2 Play, Cue and Sync, then deck 1's eight hot cues.

1. In Serato, enable the bus in Setup → MIDI and switch MIDI mode on.
2. Click **`Send`**: a 5-second countdown starts. Click the function in
   Serato before it ends and stay there.
3. The note leaves on its own. The step turns ✓ when the note comes back on
   the bus, and the next step is selected. **`Back`** and **`Next`** move
   between steps.
4. At the end, save the MIDI preset in Serato.

The app writes nothing in Serato's files.

## Check a Serato export

**`Tests` → `Check a Serato Export…`** tries in Serato what the Designer's
**Export for Serato** writes: hot cue 1 and hot cue 3, Play/Pause and Sync
on deck 1, and the first knob of FX 1. Each one is sent on the IAC bus
(channel 16) after a countdown, and you say whether Serato did it.

1. Save your own MIDI preset in Serato: the test preset replaces Serato's
   MIDI settings until you load yours again.
2. Click **`Put the test preset in Serato`**: `djmidi-check.xml` is written
   into Serato's MIDI folder (`~/Music/_Serato_/MIDI/Xml`), and nothing else
   there is touched. In Serato: Setup → MIDI, enable the bus and load
   `djmidi-check`.
3. For each check, prepare what the window asks (a track, a hot cue, an
   effect), click **`Start`** and look at Serato: the message leaves after
   8 seconds. A knob is turned all the way up and down, twice.
4. Answer **`It worked`** or **`It didn't`**: the next check is selected and
   the answers are saved in the workspace's `Logs` folder
   (`serato-check-….json`).
5. Load your own MIDI preset again in Serato.

Two things can't be checked from the bus, as tested in Serato DJ Pro 5.2:
a **SHIFT layer** (Serato never turns its modifier on from the IAC bus, it
does from a real controller) and **MIDI Learn of a knob** (Serato learns
notes from the bus, not knobs, though it plays a mapped knob). Try those
with your controller.

## Related

- [Verify a controller profile](profile-check.md): check a whole profile, control by control.
- [Live Monitor](live-monitor.md): watch raw MIDI from your controller.
- [Report a problem](report-a-problem.md): send the log after the live session check.
