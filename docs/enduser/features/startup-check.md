# 🩺 Startup check

> What's plugged in, compared with what the app knows about it: each thing
> still missing comes with the one button that finishes it. It opens on its
> own when something new needs you.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Startup check

## Table of Contents

- [What it does](#what-it-does)
- [What it looks at](#what-it-looks-at)
- [When it opens](#when-it-opens)
- [Related](#related)

## What it does

![The startup check: what a plugged controller still needs](../../images/layout/startup-check.png)

One card per device you have plugged in. Each line says what's missing in
plain words, with a coloured dot and a button:

| Dot | Means |
|---|---|
| 🔴 Red | Something you set up can't work right now |
| 🟠 Amber | It works, but a step is missing |
| 🟢 Green | Ready |

The button opens the tool that finishes that step; nothing is changed until
you use it. **✕** hides a line for good. **Check again** looks at your
devices again after you plug one in.

On the Dashboard, the **Your setup** card turns it into a path per plugged-in
controller: `DDJ-XP2 ●●○○ 2/4 · next: find its lights` with the next step's
button. The four steps are: the app knows its controls, every control checked,
its lights found, its light scene designed. At 4/4 it is *ready for the live ★*.
When a step started from that button is finished (the check window closed,
the controller taught and applied, the light scene saved) and the controller
moved forward, a small **Step done** window shows its new score and offers the
next step's button (**Later** to stop there).

Of the card's three buttons, the coloured one is your next step:
**See what's missing** while something still needs you, **Set up a controller**
when nothing is plugged in (the card then says *Plug in your controller to
start*), **Prepare a set** once everything is ready. With nothing plugged in,
the **Controller overview** below says that its cards are the models the app
knows, not yours.

## What it looks at

| Line | Button |
|---|---|
| A device the app doesn't know | **Teach it**: Controller Setup, to learn its controls by pressing them |
| A MIDI interface (numbered ports such as *MIDI4x4 Midi In 1* … *4*) | One ✓ line that names its ports, left aside: no card per port. **Teach it** stays there for a controller plugged into its MIDI sockets |
| A controller never checked on your unit | **Check it**: the guided check of every button (for a controller nobody on the project owns, it asks you to send the report at the end) |
| Its lights were never probed | **Probe its lights**: Check a Controller on its Lights tab, which lights each LED and tries the usual values for you ([guide](profile-check.md)) |
| No light scene for it | **Create a scene**: the Atelier's scene designer |
| No DJ software is running and none of the controller's pads carries a sound yet | **Put sounds on its pads**: the Designer, on that controller's surface (made for you the first time); drop a sound file on a pad and it plays it and lights up ([guide](surface-designer.md#sounds-on-pads)). Close the line with × if you don't want it |
| An IAC bus is offline while macros send to it | **Open Audio MIDI Setup**, to turn the bus on (Window → Show MIDI Studio, IAC Driver, *Device is online*) |
| A macro's port isn't connected | **Edit the macros** |
| A macro's controller is unplugged | Nothing to fix: plug it in |
| A sync set presses SYNC on a controller Serato plays by itself (the XDJ-XZ): the button lights up but Serato never syncs | **Let the app press SYNC in Serato**: writes a copy of your loaded Serato mapping named *… + DJ MIDI Studio* (your own file stays as it is) with SYNC for decks 1–4 on channel 16, notes 96–99. Load that copy in Serato's **Setup** → **MIDI** for *DJ MIDI Studio Follow*; with the deck follow on, a sync then presses SYNC in Serato itself |
| *Enable Output Lighting* is on in Serato's Setup → MIDI (shown first, as blocking): Serato then sends its mapping's lights to every MIDI device and controllers stop behaving (lights coming back as presses, a DDJ-XP2 jammed). Keep it off | Nothing to click in the app: in Serato, open **Setup** → **MIDI** and untick **Enable Output Lighting**. Serato lights the controllers it supports by itself without it |
| Serato lights its mapping (*Enable Output Lighting*) **and** listens to the IAC bus: the lights it sends there come straight back as presses and can jam a controller (shown first, as blocking) | The app has its own port to the DJ software, which sends nothing back: in **Audio MIDI Setup**, open the **IAC Driver** and untick **Device is online** (if no other software needs it). Don't untick the IAC bus in Serato: Serato turns every virtual port off with it, the app's own too |
| A macro still reaches the DJ software through an IAC bus (blocking when the bus is offline) | **Move them to the app's port**: its macros send through `DJMidiStudio Monitor` instead. Serato already knows their notes: a Serato preset doesn't name its devices |
| A macro's trigger pad is also used by your Serato mapping for that controller (one press would do both) | **Move to …**: moves the trigger to the first free pad of the same mode, in one click |

Serato keeps one mapping file per device in `Music/_Serato_/MIDI/Xml`; only
the files whose name names the controller (`ddj-xp2-custom.xml` for the
DDJ-XP2) are read, never written.

It only reads port names, the app's own files and your Serato mapping files:
no MIDI is sent and nothing outside the app's workspace is written. Only
**Move to …** changes something: that macro's trigger, in the app's own
`Macros` folder.

## When it opens

In **simple mode** (the default) nothing pops up: the Dashboard's **Your
setup** card lists the first three things that need you, each with its
button (**Check it**, **Probe its lights**, **Create a scene**…), and names the
DJ software found on this computer (Serato DJ, Traktor, rekordbox, Mixxx;
"(open)" when it runs). When your Serato, Traktor or rekordbox mapping folder
holds a file named after a plugged-in controller, **Open my Serato mapping for
the DDJ-XP2** opens the newest one, without asking which software it's for.
rekordbox keeps one file per MIDI port (e.g. `CMD LC-1.midi.csv`, in
`~/Library/Application Support/Pioneer/rekordbox6/MidiMappings`); a port you
never mapped in rekordbox's MIDI LEARN isn't offered.
**See what's missing** opens the full window.

In **Expert mode** the window opens on its own, as before: at startup when a
line you haven't hidden needs you (instead of the Helpful Notes), and when a
device you plug in brings something new. Untick **Show at startup when
something needs you** to stop that; it's always in **Help → Startup
Check…**.

## Related

- [Controller Setup](controller-setup.md)
- [Studio](atelier.md)
- [MIDI macros](midi-macros.md)
- [First-run setup](first-run-wizard.md)
