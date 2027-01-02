# 🔀 MIDI Routing, Clock and Metronome

> Forward MIDI between devices, turn Ableton Link tempo into a real 24 PPQN
> MIDI Clock for your hardware, and replay recorded MIDI on a loop.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › MIDI Routing, Clock and Metronome

## Table of Contents

- [What it does](#what-it-does)
- [Turn routing on](#turn-routing-on)
- [MIDI Routing](#midi-routing)
- [Remap single controls](#remap-single-controls)
- [MIDI Clock](#midi-clock)
- [Metronome](#metronome)
- [Related](#related)

## What it does

Three independent tool windows, opened from the `Tools` menu (in Expert
mode):

| Tool | Purpose |
| --- | --- |
| **MIDI Routing** | One-way routes from a MIDI input to a MIDI output, optionally transformed |
| **MIDI Clock** | Forward or generate MIDI Clock (Start/Stop/Continue + 24 ticks per beat) |
| **Metronome** | Replay recorded Controller Setup rows once or on a loop |

Their routes, ports and settings are restored at the next launch.

## Turn routing on

Routing touches real hardware, so it is **off by default**. While it's off,
the window says so with a `Turn routing on` button (the same switch as
`Enable MIDI routing policies` in ⚙ Preferences → Show advanced settings); `Start routing` appears once it is on. Only the ports used
by your routes are opened when you click `Start routing`, and
`Stop routing` closes them again. A port error stops the session safely.

## MIDI Routing

1. Pick a `Source (MIDI in)` and a `Destination (MIDI out)`.
2. `Add route`. Add as many as you need.
3. Optionally select a route and `Edit transform…` to remap the channel, add
   a note/CC offset or invert the value. The `Transform` column summarizes
   it, for example `Ch 3, +12, invert`.
4. `Start routing`.

Routes that would loop back on themselves are refused.

In the machines look, a patchbay above the list shows every route as a cable
from its source jack to its destination jack (dashed when the route is off),
with a light by each output while routing plays; click a cable to pick its
route.

![MIDI Routing](../../images/layout/midi-routing.png)

## Remap single controls

A route can also change **individual controls** — make a pad send another
note, turn a button into a CC, or silence a control your DJ software
misbehaves on:

1. Add a route from your controller to **`DJ MIDI Studio Remap`**: a MIDI
   port the app creates while routing runs (macOS and Linux; Windows has no
   built-in virtual ports — use a loopMIDI port as the destination there).
2. Select the route, **`Edit transform…`**, then under *Remap controls*:
   **`Add remap`** (or **`Learn`** and press the control) and set what it
   becomes — another `Note` or `CC` on any channel, or `Blocked`. The value
   is kept: a press's velocity becomes the CC value, a release becomes 0.
3. `Start routing`, then in your DJ software pick **DJ MIDI Studio Remap**
   as the controller's MIDI input instead of the controller itself.

Every other message of the controller goes through unchanged (with the
route's channel/offset/invert settings, if any). The `Transform` column
counts the remaps, for example `3 remap(s)`.

![Remapping one note to another and blocking a CC](../../images/layout/midi-route-remap.png)


## MIDI Clock

Serato doesn't send MIDI Clock, but it does share its tempo over **Ableton
Link**. DJ MIDI Studio can follow Link and generate a real MIDI Clock for
drum machines, synths or effects:

1. Enable Link in Serato DJ Pro (or any Link app).
2. In `MIDI Clock`, tick `Enable Clock mirror policy`.
3. Choose `Ableton Link (DJ MIDI Studio)` as the source and your
   hardware's MIDI output as the destination, then `Add Clock route`.
4. `Start routing`.
5. Press `Start the clock on the next bar`: Serato shares its tempo and
   phase over Link but never Start/Stop, so DJ MIDI Studio gives the Start
   itself, on Serato's next downbeat (your gear counts bar 1 there). The
   button becomes `Stop the clock`. No Ableton Live is needed.

To skip step 4 at every launch, tick **Send the MIDI Clock to my machines at
launch** in ⚙ Preferences (When the app starts): the saved Clock routes start
as soon as the app opens. It is off by default, because the clock also carries
Start and Stop. Each machine must still be set to follow an external clock,
or it keeps its own tempo.

DJ MIDI Studio follows Link's tempo and phase and never changes it. Another
Link app with *Start Stop Sync* (for example Ableton Live) can still start
and stop the clock instead; the button's Start/Stop reaches it too.

### Without Ableton Link

No Link in your DJ software, or you'd rather not turn it on? Choose one of
these sources instead, then follow the same steps:

- `Automatic: Link, else the sound, else taps (DJ MIDI Studio)`: Link when
  another Link app is there, else the beat heard in your sound, else your
  taps. The line under the buttons says which one it follows.
- `Listening to the sound (DJ MIDI Studio)`: pick the audio input that hears
  your mix in `Sound to listen to` (a mixer's booth or record output, a sound
  card loop). The tempo and the beats come from the sound; the app can't tell
  which beat is the first of a bar, so click `This is the 1` on a downbeat.
- `Tap tempo (DJ MIDI Studio)`: click `Tap` on the beat; the first tap after
  a pause is the 1 of the bar.
- `Tempo you set (DJ MIDI Studio)`: the app is the clock master. Type the BPM
  in `Tempo (BPM)` (the arrows move it by 0.1), or tap it with `Tap`; a change
  keeps the beat going, with no jump. `This is the 1` starts a bar now.

The ticks follow the source's beat: when the sound or the taps move, the clock
moves back onto them (beyond 2 % of a beat), so your gear stays on the beat.

If your machines are still off when the app starts (the MIDI interface plugged in later), the clock
starts by itself as soon as their outputs appear. With no beat to follow (no Link app in the session,
no sound, no taps), the Live Dashboard says so on top: turn Link on in Serato, or click **Use the tempo
you set** and the app becomes the clock master at the tempo set in MIDI Clock. If Link goes once the clock
runs (turned off in Serato), the automatic source keeps the last tempo and the beat goes on: your machines
don't fall back on their own clock. Link back, it leads again without a jump.
If Link is still at 120 BPM (the tempo the app opens it with) while another Link app is there, the
dashboard asks you to check that your DJ software shares its tempo through Link: unless your track is
at 120, your machines play at the wrong tempo.

`Send the clock while stopped` (ticked by default) keeps the ticks going before
the Start and after a Stop, as MIDI allows: your machines already know the
tempo when the Start comes, so their first beat is in time. Untick it only for
a machine that starts playing on the clock alone.

### Top départ

Tick `Start the clock when I press a learned control`, click `Learn a start
control` and press a control on your controller (a CUE on the XDJ-XZ, on the
DDJ-XP2…); learn as many as you like. From then on, pressing one of them starts
every Clock route on the next bar (routing is started if needed): all your gear
starts together on the DJ software's beat. The press still does what it does in
Serato. A second press while they run restarts nothing; `Stop the clock` stops
them. `Forget the start controls` clears the list.

### Live Dashboard

The tempo it shows is also on every tab, at the top right of the window right of **Sync**
(`♩ 124.0 BPM`, a dash with no master yet); click it to open the **MIDI Clock** panel, where you
choose where the tempo comes from.

The **Live Dashboard** button at the top right of the window, or **Tests → Live Dashboard…** (Ctrl+Shift+L, ⌘⇧L on a Mac) shows your whole rig
while you play. It opens in a window of its own, to keep beside Serato. **Attach to the app**
(top right of the dashboard) puts it inside the app's window as a panel on the right, which you can
drag wider or to another side; **Own window** takes it out again. The app remembers your choice for
the next time. Its panels look like machines, the master's tempo on a backlit screen with four beat
lights (see [Live tools that look like machines](workspace.md#live-tools-that-look-like-machines)).


- one line on top says if everything follows the master, and if not, what to
  fix first (a machine keeping its own time, a machine getting no clock, a
  clock not started yet);
- **Master**: what the Clock routes follow (Ableton Link and how many apps
  share it, the sound heard, or your taps), its tempo in big and where it is in
  the bar; `▶ Start on the next bar` / `■ Stop the clock`, `Tap`.
  `Force this tempo everywhere` sends the BPM next to it once to the Ableton
  Link session (Serato and every Link app) and to the machines; a ✓ says what it
  reached. The tempo glides there like a pitch fader, so the decks keep their
  beats together: 2 seconds by default, from 0.5 to 16 s in the **glide** box
  next to the BPM (remembered). The same box and button sit in the
  **MIDI Clock** panel. It is imposed once: whoever changes the tempo afterwards (a pitch
  fader in Serato) wins. Controllers such as the XDJ-XZ have no tempo input:
  in Serato their decks follow Serato;
- **Machines the app drives**: with no Clock route yet, `Open MIDI Clock` takes
  you where you add one; then one line per Clock route with a light (sending,
  starting on the next bar, stopped), the beat it sends and catch-up buttons
  for when a machine slips (small arrow buttons, named over their column and in
  their tooltips): `◀` / `▶` move that machine one clock
  tick (1/24 of a beat) later or earlier, and the app keeps those ticks for
  that machine: at the next launch, or when you remove its route and make it
  again, it starts where you left it. `↻ 1` (back on the 1) stops it, clears its
  ticks and starts it again on the master's next bar. A machine a whole beat
  off: `◀◀` / `▶▶` move it one beat at once (24 ticks, kept the same
  way). `↻ All back on the 1`, next to the big start button, stops every
  machine and starts them all together on the master's next bar. Every start
  (the big button, Top départ) aims all the machines at one same bar. These buttons never change the master's
  tempo (only `Force this tempo everywhere` does);
- `🎧` on a machine's line listens to its sound (pick the audio input it is
  plugged into; the app remembers it, even after a restart): its offset from the master's beat shows
  next to it (+ = late), and the line on top says which button to press and how
  many times, for example *sounds 31 ms late: press ▶ (one tick) 2 time(s)*. One
  machine is listened to at a time; click `🎧` again to stop. Tick `Put the
  machine I listen to (🎧) back on the beat by itself` (remembered) and the app
  does the ticks for you: every few seconds it moves that machine by what its
  sound is off (at most 6 ticks at once; a whole beat off stays for `◀◀` /
  `▶▶`, the sound can't tell it from the next beat);
- **Clocks heard** (only when there is one): a machine sending its own MIDI
  Clock is a second master (for example an Electribe left on its internal clock);
- **Controllers**: each controller you touched, playing or idle, with under its
  name its last message (type, channel, number, value, how long ago), the MIDI
  channels heard from it and, for the XDJ-XZ and the DDJ-XP2, the deck each side
  is on (left | right);
- **Mix Together: shared controllers** (only while you share one with other
  DJs in the Mix Together tab): the controller drawn in the Designer that you
  all play, who shares it, how many controls, the DJs connected, the MIDI port
  it plays into here (and whether the others' moves play there too), and the
  last move (control, value, which DJ, how long ago).

Under each machine, a grey line says what it does: the clock it sends (tempo,
bar, beat), *Starts on the master's next 1*, or *Stopped: no clock sent*. The
master shows its bar and beat in numbers next to the dots.

### Sync Console

**Tests → Sync Console…** shows everything that keeps time against the beat
your Clock routes follow, refreshed four times a second: the reference and its
tempo, each Clock route sent, each MIDI Clock heard on an input (tempo, how far
its ticks are from the reference, how even they are), the click, and a
machine's sound. A machine that only receives the clock sends nothing back:
plug its audio into an input, pick it in `Machine's sound` and click
`Listen to this machine` to see how many milliseconds it is ahead or behind.
`Aligned` means within 0.1 BPM and 5 ms; `Close: check by ear` up to 1 BPM
and 15 ms.

### A click on the beat

Tick `Click on the beat` and pick an audio output (headphones, a mixer
channel): a click plays on the beat the clock follows (its first Clock route's
source, else the automatic one), higher on the first beat of a bar. Nothing
plays until that source has a beat.

- `Click sound`: `Click to hear`, or `Sync pulse (analogue sync input)` for
  gear that steps on pulses from a sync jack (a cable from that output to the
  gear's sync input; set `Clicks per beat` to what its manual says).
- `Click ahead by`: moves the click earlier to make up for the sound card's
  delay, until it sits on the beat you hear.

You can also forward an existing Clock, for example Traktor's MIDI Clock
output, by choosing that MIDI input as the source.

The status line shows `CLOCK ACTIVE` when ticks are flowing and
`CLOCK INACTIVE` with the likely reason when they aren't. Read
[MIDI Clock compatibility](../midi-clock-compatibility.md) before relying
on it live.

![MIDI Clock](../../images/layout/midi-clock.png)

## Metronome

The Metronome plays the rows captured in [Controller
Setup](controller-setup.md) to an output port: `Play selected setup row(s)
once`, `Play all setup rows once`, or start a loop at a chosen
`Loop frequency (Hz)` with a fixed `Value / velocity`. Handy to blink LEDs,
test a mapping, or keep a device awake.

![Metronome](../../images/layout/metronome.png)

## Related

- [MIDI Clock compatibility](../midi-clock-compatibility.md)
- [Live Monitor](live-monitor.md)
- [Workspace and preferences](workspace.md)
