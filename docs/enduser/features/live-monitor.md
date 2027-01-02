# 📡 Live Monitor

> See every MIDI message your controllers send, in real time, already
> translated into the physical control and the DJ-software function it
> triggers. The whole app reacts as you play.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Live Monitor

## Table of Contents

- [What it does](#what-it-does)
- [Start monitoring](#start-monitoring)
- [Read the event log](#read-the-event-log)
- [Spot conflicts live](#spot-conflicts-live)
- [The whole app lights up](#the-whole-app-lights-up)
- [Which deck each controller is on](#which-deck-each-controller-is-on)
- [See what Serato sends back (LED feedback)](#see-what-serato-sends-back-led-feedback)
- [Record a whole live set](#record-a-whole-live-set)
- [Record your machines' power-on](#record-your-machines-power-on)
- [Analyse a recorded set](#analyse-a-recorded-set)
- [Save a set as a dataset](#save-a-set-as-a-dataset)
- [Limits](#limits)
- [Related](#related)

## What it does

Live Monitor listens to your MIDI inputs and logs each event with its
source device, channel and value, plus the **physical control** (`PAD ·
Pad 3`) and the **mapped function** from the loaded mapping. Every live
event also drives the controller layouts, the [Controller
Images](controller-images.md) overlay and every open [Controller
Emulator](controller-emulator.md), so the screen mirrors what your hands do
on the hardware.

![Live Monitor](../../images/layout/live-monitor.png)

## Start monitoring

By default there is nothing to start: as soon as a mapping is loaded, the
app listens on every available MIDI input (⚙ Preferences → `Auto-start Live
Monitor when a mapping is loaded`, on by default). A port that is busy is
skipped quietly.

To choose ports yourself, open `Tools → Live Monitor`, then:

1. `Refresh ports`, then tick the inputs to watch (or `Select all sources`).
2. Click `Start monitoring` (in the accent colour while it is the next step; in a
   narrow window the ports sit above it).
3. Press a button or pad on the controller.

Your manual port choice is never overridden by the auto-start.

While [`● Rec`](controller-sync.md) records, `Start monitoring`/`Stop monitoring`
and the input list are greyed out until `■ Stop`: the recording reads the inputs
the monitor already holds, so they must not change underneath it. A mapping
loaded meanwhile starts the monitor right after `■ Stop`.

## Read the event log

The log takes all the room the buttons don't need. Drag the line between the buttons and the log to give
either more height, and drag a column's edge in the header to widen it.

| Column | Meaning |
| --- | --- |
| Time | When the message arrived |
| Dir | `in` (controller → computer) or `out` (software → controller) |
| Source device | The MIDI port it came from |
| Channel, Type, Data1, Data2 | The raw MIDI message (Note On/Off, Control Change or Pitch Bend, number, value) |
| Physical / Serato | The physical control, then the mapped function |

In Simple mode the log shows only Time, Source device and Physical / Serato:
what you pressed, by name. **Show every tool** (top right of the Dashboard) adds the
raw MIDI columns, the full filter row, **Save log…** and the virtual monitor
destination.

A **Pitch Bend** message has no number (Data1 is 0) and a value from 0 to
16383, 8192 being the centre. It is logged and saved with the log, but it
never selects or lights a control.

### Filter the log

In Expert mode, the **Show** row under the controls narrows what the log shows: one port
(**All ports** lists every port seen so far), **In only** or **Out only**,
**Notes**, **CC** and **Pitch bend**, and **Hide jog wheels** (a jog sends
dozens of messages per turn). It only hides rows: everything else —
the drawings, captures, macros, and **Save log…** — still gets every
message, and changing a filter shows the hidden rows again at once. The
count on the right says how many rows are hidden. Simple mode keeps only
**Hide jog wheels**, and switching to Simple mode shows every other row again.

Physical names are matched against the source device, so a pad on one
controller is never mistaken for the same note on another one.
`Clear log` empties the table; `Save log…` exports it, either as a CSV
table or as a **MIDI file** (`.mid`, pick it in the file type list). The
MIDI file keeps the real timing — one track per port, plus a `(out)` track
for what the DJ software sent back — so a session can be opened in a DAW
or any MIDI tool, replayed, or attached to a bug report. `Sync controllers`
runs [Controller Sync](controller-sync.md).

A controller can send hundreds of messages in a fraction of a second (a
jog wheel spun fast, a fader swept, LED feedback): the drawings redraw once
per batch of messages, so the window keeps up. Such a burst is noted in the
log file with what sent it, and if the window ever stops responding for
5 seconds, the log records where — attach the log to a problem report
(`Help → Report a Problem…`).

## Spot conflicts live

When a button or pad you press triggers **two or more different functions
on the same deck** of the loaded mapping, its log row turns amber and the
`Physical / Serato` column starts with `CONFLICT`, followed by the deck and
the clashing functions (for example `CONFLICT deck 1: cue (slot 0), play
(slot 0)`). The `Conflicts:` counter under the status counts those hits and
how many different triggers they came from; `Clear log` and loading another
mapping reset it.

Serato writes every trigger several times over with identical content; that
repetition is normal and is **never** reported as a conflict. The same
function on two different decks isn't a conflict either, and LED messages
(`out`) are not checked. A release (`Note On` at velocity 0) is still
flagged in its row but not counted again.

## The whole app lights up

For the controller each view is showing:

| You do | The screen shows |
| --- | --- |
| Hit a pad or button | The red selection border jumps to it and the glyph flashes white |
| Hold a button down | A steady amber "held" highlight until you release it |
| Turn a knob, move a fader | The knob rotates / the fader thumb moves, and stays where you left it |
| Spin a jog wheel | The jog glyph turns (XDJ-XZ, DDJ-1000, DDJ-FLX10, DDJ-FLX4, DDJ-REV1, DDJ-REV5, DDJ-800, Hercules DJControl Inpulse 500) |

## Which deck each controller is on

With four decks and two controllers, each controller switches between decks
1/3 and 2/4 on its own, and Serato follows each one. As soon as a controller
switches, a **Decks** line under the monitor buttons says where each one
stands, for example `Decks: DDJ-XP2 1 | 2 · XDJ-XZ 3 | 2`. A ⚠ line warns
when two controllers play different decks on the same side, or when one
moved to deck 3 or 4 while the other hasn't switched since the app started.

While they differ, the warning also shows big in **Stage Mode** and in a
red, blinking window at the top of the screen, over Serato and every other
app. It says which controller to switch: the one that didn't move last
(`⚠ DDJ-XP2 on deck 1 · XDJ-XZ on deck 3` / `→ switch DDJ-XP2 to deck 3`).
It goes away by itself as soon as both play the same deck again.

It reads the messages the controllers send when they switch: CC 102 from the
XDJ-XZ (SHIFT pressed twice, as its official MIDI list says) and Note 60 from
the DDJ-XP2 (captured with Serato running). The app sends nothing: neither
controller documents a message that switches its deck from outside, and
neither switched when sent its own messages back (test of 2026-11-28,
issue #550; the XDJ-XZ's own CC 102 sent back on both its ports changed
nothing either, 2026-12-21).

### The DDJ-XP2's deck light blinks

Switch the XDJ-XZ to deck 3 (or 4) and the DDJ-XP2's **DECK 3** (or **DECK
4**) light — its INT button — blinks until you switch the XP2 too
(**SHIFT + INT**); switch the XZ back and it blinks until the XP2 leaves deck
3. Once they agree, the light shows the XP2's real deck again. Serato leaves
that light alone and the XP2 keeps its own pad modes: nothing to change in
Serato. Turn it off in **⚙ Preferences → Controller sync → Blink the DDJ-XP2's
DECK 3/4 light…** (on by default). The light's message was captured on the
maintainer's XP2 (channel 3/4, note 114).

### The DDJ-XP2 follows the XDJ-XZ

So switch decks on the XDJ-XZ only and let the app carry the DDJ-XP2 along:
click **Let the DDJ-XP2 follow the XDJ-XZ** under the deck warning (it shows
while those two disagree), or tick **⚙ Preferences → Controller sync → The DDJ-XP2 follows the XDJ-XZ's
decks (1↔3, 2↔4)**. The app then moves every DDJ-XP2 message to the deck the
XDJ-XZ is on, side by side (deck 1 pads to deck 3 when the XZ's left side is
on deck 3), and passes it on through its virtual port **`DJ MIDI Studio
Follow`**. In Serato DJ Pro → Setup → MIDI, untick the DDJ-XP2 and tick
`DJ MIDI Studio Follow` with your XP2 preset instead: Serato then plays what
your preset maps (your PAD MODE 5 pads, for example) on the XZ's deck.

> ⚠️ **Never both ticked.** With the DDJ-XP2 *and* `DJ MIDI Studio Follow`
> enabled in Serato, every press reaches Serato twice: an on/off pad (a stems
> FX pad) switches on and straight back off. And with the XP2 unticked,
> Serato sees it as a plain MIDI device: only what your preset maps works,
> not the XP2's own pad modes. If you need those, leave the follow off (the
> default; ticking it asks first).

The lights come back too: what Serato lights through `DJ MIDI Studio Follow`
(your preset's outputs) goes on to the DDJ-XP2, on the deck layer it shows (it
knows when you switch it with SHIFT + INT), for the deck it plays now; the lights
of the other deck are kept and shown again when you switch back. Only lights the
DDJ-XP2 really has go on to it: anything else Serato sends to that port (an echo,
another preset's outputs) is left out, so it never lights the XP2 wrong. A sync
of the DDJ-XP2 (● Sync, a scene) then *presses* in Serato
instead of only lighting the XP2: Serato really turns the effect or the pad
mode on and lights it itself, and a control Serato already shows lit is left
alone, so a sync never turns an effect off. One limit stays: what Serato maps
natively for the XP2 without a preset (its other pad modes) no longer reaches
Serato; map it in your preset.

Serato DJ Pro supports the DDJ-XP2 natively and keeps lighting it for the deck
the XP2 itself is on (hot cue colours, pad modes, the deck 3/4 lights): Setup →
MIDI can't untick it. So while the XP2 follows, the deck warning changes: it
says **⚠ DDJ-XP2 plays deck 3 · its lights show deck 1** as long as the XP2's
own deck differs from the XZ's. Switch the XP2 to the same deck (SHIFT + the
deck 3/4 button on the XP2) and the warning goes away: pads and lights then show
the same deck.

## See what Serato sends back (LED feedback)

DJ software lights the controller's LEDs by sending MIDI *out* to it. macOS
doesn't let a third app see that traffic directly, so add the app's virtual
port **`DJMidiStudio Monitor`** as an *extra* MIDI output in Serato's MIDI
settings. LED messages then appear as `out` events and latch the same amber
highlight on screen until Serato switches the LED off.

> ⚠️ Enabled in Serato, this port stopped a DDJ-XP2's custom pad mode (the
> stems FX row) on the maintainer's rig. If a control stops working, untick
> **Enable MIDI Device** for `DJMidiStudio Monitor` in Serato's MIDI setup.

## Record a whole live set

The event log keeps the last 500 events, and **Save log…** saves those. A
live set produces far more: a 2.5-hour set sent over 200,000 events, most of
them jog wheel ticks. To keep all of it, click **Record live set** before
you play. Monitoring starts on every MIDI input if it isn't running yet
(plug every controller in first), and every event from then on is written
straight to a file, with no limit: the count shows under the button. Click
**Stop recording** at the end; stopping monitoring or quitting the app
stops it too.

The file also keeps what the app sent itself while you played (sync sets,
macros, pad lights, the DDJ-XP2 following the XDJ-XZ), marked `app`: you see
what lit a controller, not only what it sent.

The file lands in `Documents/DJ MIDI Studio/Logs`, named after the start
time (`live-20261116-183915.jsonl`), one event per line: its time, port,
direction, channel, type and values. It's written as you play, so a crash
loses about a second at most. Keep it to look back at what you actually
used during a set: which buttons, how often, which ones follow each other.

While it records, a red **● REC set** lamp blinks in the top-right corner of
the window with the time recorded, on every tab and in Stage Mode; click it
to see the Live Monitor. The other recordings light their own lamp: **REC
setup** while ● Rec records the controllers' setup, **REC mix** while Mix
Together records the mix.

If a machine goes away while you record (a cable pulled, a hub switched
off), the app says so at once: a red **⚠ XDJ-XZ (1) disconnected: check the
cable** window blinks over every app, Serato included, and in Stage Mode for
20 seconds, and a line under the record button keeps the time it went away.
Both go as soon as the machine is back. While the **Machines Power-On**
window is open nothing is said: machines come and go on purpose then.

Everything that goes through MIDI is kept, not only buttons and faders:
SysEx, MIDI Clock, start/stop, aftertouch and program changes are written
as their raw bytes. A controller switched on while recording is opened at
once, so what it sends when it starts up is in the file too. Beside the
recording, files with the same name make a dataset you can load in your own
tools (pandas, a notebook):

| File | What it holds |
|---|---|
| `live-….jsonl` | Every MIDI message, time `t` in seconds |
| `live-….tracks.jsonl` | Each track Serato or Traktor's history shows played (title, artist, file, deck), read while you play, on the same clock |
| `live-….events.jsonl` | What the app saw: deck changes of each controller, deck warnings, macros played, controllers plugged in or out |
| `live-….system.log` | On a Mac: the system's own lines about USB devices and the MIDI driver while recording (macOS `log stream`, nothing sent anywhere), read by **Analyse a set** for the **USB** tab |
| `live-….manifest.json` | What was plugged in, the app version, the mapping file (name and fingerprint), the time zone, and `wall_offset`: `t + wall_offset` is the clock time |

To record every set without thinking about it, tick **Record every live set
from launch** in Preferences: recording starts when the app opens, or as
soon as a controller is plugged in. Stopping it by hand keeps it stopped
until the next launch. `djmidi --record-live-set` does the same once.

A recording also opens the **virtual monitor** port (Preferences → **Also
record what my DJ software sends**, off by default), so what Serato sends to
your controllers is recorded too (`dir` = `out`). Add that port once as an
extra MIDI output in Serato's MIDI setup; without it nothing goes out to
record, and the manifest says `software_output_monitor: false`. It was on by
default until v0.50.203; it is off now and asked again, because the port
enabled in Serato can stop a controller's pad mode (see the warning above).

## Record your machines' power-on

**Tests → Machines Power-On…** starts the live set recording (if it isn't
running) and listens to each machine as you switch it on. Turn them on **one
at a time**: a machine shows **✓ started** after 3 s of silence (15 s while
it has sent nothing, as its ports may still be appearing), then turn
on the next one, then your DJ software. The table counts what each machine
sent and lists the first bytes of its SysEx messages (not decoded). **Start
the mix** closes the window; the recording goes on, and the events file keeps
a `machine_ready` row per machine so the power-on stays apart from the mix.
While the window is open, new MIDI inputs are looked for every 0.1 s (0.5 s
otherwise), so as little as possible of a machine's first messages is missed.
**Analyse the recording** opens the analysis of what is recorded so far.

The window remembers your last power-on: its machines are listed first, in
the order they started, marked **○ to turn on**, and the big line says which
one comes next (`✓ XDJ-XZ has started. Next, as last time: turn on
DDJ-XP2.`). Machines that came up together, such as the inputs of a MIDI
interface, count as one step. A machine that wasn't there last time is
simply added.

![Machines Power-On: the XDJ-XZ started, the DDJ-XP2 being listened to](../../images/layout/power-on.png)

## Analyse a recorded set

**Analyse a set…** opens a recording from the `Logs` folder and shows what
it says about how you play. Nothing is changed. Once you stop a recording,
**Analyse this set** appears under the record button: one click opens it.
A sequencer or drum machine that sends MIDI Clock (an Electribe behind a
MIDI interface) plays music, not buttons: its notes are counted apart, on
their own line, and never named after a controller's buttons.
Each machine's own clock gets a line too: its tempo and when it sent it
("MIDI4x4 Midi In 1 at 160 BPM from 1 to 18 min"). A machine that stops
sending its clock has switched to follow another one (set to EXT, following
the app's clock).
Everything the app sends to the machines besides the ticks (Start, Stop,
Continue, routed notes) is recorded too (`dir` = `app`), so a recording shows
the Start that started them.
When a set mixes your DJ controllers with other machines, a **Parts of the
set** line says, minute by minute, when the machines played alone and when you
mixed over them (stray minutes join the longer stretch beside them).
A track replaced on its deck within 30 seconds (loaded by mistake, or one of a
few you tried) isn't counted as played: the summary says how many were left
out, and their presses go to the track that played.

Above the tabs, ⚠ lines list what deserves a look after the set: a machine
whose MIDI port went away while you played (with the reason macOS gave, such
as *hardware connection lost*), USB devices macOS lost together (a hub and
what hangs on it make one line), and a clock off the others' tempo. Inputs
lost together also make one line; a port back within a second (macOS
refreshing its MIDI list) isn't listed, and a loss in the last minute says it
is most likely you switching the machines off. The
written analysis of a dataset starts with the same list, under **To check**.

| Tab | What it shows |
|---|---|
| **Machines** | Every MIDI input in the order it appeared: when it was plugged in, when it had started (Machines Power-On), its first message, its message and clock-tick counts, the first bytes of its SysEx, and when it was unplugged. Times are from the start of the recording |
| **USB** | On a Mac: every USB device macOS saw arriving (with its speed) or leaving (with the reason: unplugged, hub powered off…) while recording, from the system's own log kept beside the recording (`.system.log`). The **USB** column of **Machines** is when the machine's device arrived: a few tenths of a second before its MIDI port opens |
| **Clocks** | Each MIDI Clock heard (drum machines, grooveboxes…), from when to when, and its tempo counted over the whole run. A ⚠ line above the tabs names a machine that is not at the tempo of the others, nor at their double or half |
| **Decks** | The stretches when two controllers drove different decks on the same side (the deck alert of the Live Monitor and Stage Mode): from when, till when, how long, and what the app showed then. Its tooltip, and the written analysis, give how many times and the minutes in all |
| **Tracks** | The tracks played (minute into the set, deck, title), each with the buttons pressed until the next one. A set recorded without its tracklist takes it from the DJ software's history over the set's time (Serato DJ Pro 4+ library, Traktor, read-only) |
| **Audio** | When the DJ software recorded the set too (Serato DJ Pro's **REC**, saved or still in its `Recording temp` folder), the app finds the file by its time, nothing to pick: its level and loudest sample every 30 s beside the last track loaded, and above the tabs one line with the overall level, any clipping and the **drops** (6 dB below the set's usual level: a gap in a transition, or a wanted cut). Read-only: the recording is never moved or changed |
| **Buttons** | Every press per physical control (deck told apart by its channel), most used first |
| **Jogs, knobs and faders** | The continuous controls that moved, by number of messages; named from the maker's MIDI list where we have it (XDJ-XZ mixer, EQ, COLOR, tempo; DDJ-XP2 touch strip and browse), else shown as `CC n · ch c` |
| **Sequences** | Two different buttons pressed within 1.5 s of each other, and how often: a CUE then PLAY you repeat is a macro waiting to be made |
| **Activity** | Presses per 10 minutes: where the set was busy, where you paused |

Controls are named by your controllers' profiles; one no profile knows
keeps its note or CC number and channel. Recordings made by the earlier
standalone recorder script open too.

**Replay on screen** in the analysis window plays the set again on your
controllers' pictures, one tab per controller: every press flashes, knobs and
faders move, jogs turn, at the moment you played them, with the track that was
playing. Pick a speed (1× to 16×) and drag the timeline to jump anywhere.
Nothing is sent to your controllers or to your DJ software.

![Replay on screen: a set played again on the DDJ-XP2](../../images/layout/set-replay.png)

## Save a set as a dataset

**Save as a dataset** in the analysis window gathers everything about the set
in one folder, `Datasets/<recording name>` in your workspace:

- the recording and its companion files (manifest, events, tracks, the
  macOS system log), copied:
  the files in `Logs` stay as they are;
- `Sync/`: your sync scene files, as they are when you save;
- `analysis.md`: the analysis written out (machines, clocks, tracks, most
  pressed buttons, sequences), in the app's language;
- `dataset.json`: the recording's name, the active sync scene and the list
  of files.

Saving again replaces that folder's files. A typical session: **Tests →
Machines Power-On…**, switch each machine on, record your init scenes, mix,
stop the recording, **Analyse this set**, **Save as a dataset**.

## Limits

- VU meters don't react: no level data is available to drive them.
- An LED is matched on the same note number as the button that triggers it,
  which is Serato's usual convention.

## Related

- [Controller Emulator](controller-emulator.md): the same live feedback on
  an interactive schematic.
- [Controller Sync](controller-sync.md): the `Sync controllers` button.
- [MIDI Routing and Clock](midi-routing-and-clock.md): forward MIDI between
  devices.
