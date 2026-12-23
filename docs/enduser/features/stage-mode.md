# 🎤 Stage Mode

> One full-screen, high-contrast view for playing live: a Controller
> Emulator and a compact Live Monitor, nothing else. Esc to leave.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Stage Mode

## Table of Contents

- [What it does](#what-it-does)
- [Open and leave Stage Mode](#open-and-leave-stage-mode)
- [The emulator](#the-emulator)
- [Your prepared set](#your-prepared-set)
- [The compact monitor](#the-compact-monitor)
- [Related](#related)

## What it does

On stage the main window is too busy and too small to read from a step
away. Stage Mode opens a separate window that fills the screen with black
background, white text and large type, showing only what you need while
playing: your controller, lighting up as you touch it, and the last few MIDI
messages it sent.

![Stage Mode](../../images/layout/stage-mode.png)

## Open and leave Stage Mode

The **Stage Mode** button at the top right of the window (or `Ctrl+Shift+F`, `⌘⇧F` on macOS) opens it. Press
**Esc**, click **Exit (Esc)**, or click **Stage Mode** again to go back to
the main window, which stays exactly as you left it.

Opening Stage Mode starts the [Live Monitor](live-monitor.md) on every MIDI
input if it isn't running yet, since the view is empty without live input.
Stage Mode is not remembered: it is off at every launch.

## The emulator

The left side is a regular [Controller Emulator](controller-emulator.md). It
starts on the controller of your first open emulator window, or else the one
shown in Controller Images; pick another in its list at any time. It follows
the hardware exactly like an emulator window: a hit flashes the control, a
held button stays amber, and Serato's LED messages latch it. Clicking a
control still shows what the loaded mapping does, and `Live send` still
works.

## Your prepared set

![Stage Mode with a prepared set: current track, next track and transition](../../images/layout/stage-mode-set.png)


Above the monitor, Stage Mode shows the set you prepared in
[Music Library → Set](music-library.md):

- **Set 3/12 · 34:12 left** — where you are in it, and how much of the set
  is left from here to the end (summed from each track's own audio file,
  not a tag — a `+` after the time means at least one later track's
  duration isn't known yet, so the real time left is at least that much);
- the **current track** in large type, with its BPM, Camelot key and
  energy (when its tags have them);
- **Next:** the following track, the same way;
- the **transition** into it: green *Transition OK* with the BPM change, or
  in red what clashes (BPM jump beyond the set's tolerance, incompatible
  keys), grey when a BPM or key is missing.

**`Next ▶`** and **`◀ Previous`** move through the set, and so do
**PageDown** / **PageUp** — what most presenter remotes send, so a remote in
your pocket can turn the page. The app can't know which track your DJ
software is playing, so moving on is your click. Leaving and reopening
Stage Mode during the session resumes at the same track.

**Stage notes** — a reminder you wrote for a track ("long intro", "mix out
on the break") — appear in large yellow type under the current track, and
the next track's note under its line. Write them in the Music Library's
Track panel, `Stage note` field; they stay in this app and are never
written into your files.

Below the buttons, **Off the plan, these mix well** lists up to five
tracks from your library that would also follow the current one: a BPM
within the set's tolerance and a compatible Camelot key, closest BPM
first. Tracks already in the set, missing files and tracks without a BPM
or key tag are left out. It's a list to glance at when the crowd asks for
something else — nothing is added to the set or loaded anywhere.

## The compact monitor

The right side shows the latest MIDI message in large yellow type and the
last few below it, newest first: direction (`IN` / `OUT`), the physical
control's name when the app knows it (for example
`XDJ-XZ CUE/LOOP CALL PREV`), otherwise the raw channel and number, and
`ON` / `OFF` for a button or the 0–127 value for a knob.

Jog-wheel turns are left out — they send dozens of messages a second and
would push every press off the list. The full, detailed log stays in the
Live Monitor window.

## Related

- [Controller Emulator](controller-emulator.md)
- [Live Monitor](live-monitor.md)
- [Workspace and preferences](workspace.md#performance-mode)
