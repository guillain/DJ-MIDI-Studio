# 🕹️ Controller Emulator

> A clickable, on-screen twin of your controller: press pads, switch modes,
> hold SHIFT, turn knobs, and see exactly what the loaded mapping does — or
> send the real MIDI to your software.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Controller Emulator

## Table of Contents

- [What it does](#what-it-does)
- [Open an emulator](#open-an-emulator)
- [Click to resolve a control](#click-to-resolve-a-control)
- [See a control as a feature](#see-a-control-as-a-feature)
- [Modes, SHIFT and selections](#modes-shift-and-selections)
- [Knobs, faders and jog wheels](#knobs-faders-and-jog-wheels)
- [Send real MIDI (Live send)](#send-real-midi-live-send)
- [Mirror: listen or act](#mirror-listen-or-act)
- [Live feedback from the hardware](#live-feedback-from-the-hardware)
- [Pad colours](#pad-colours)
- [Every controller](#every-controller)
- [Related](#related)

## What it does

The emulator draws one controller's surface — on its real photo, at each
control's true position, for the controllers with measured geometry — and
lets you play it with the mouse. Use it to understand a mapping without the
hardware on your desk, to test a mapping change, or to drive your DJ
software from the screen.

![DDJ-XP2 in the Controller Emulator](../../images/controllers/ddj-xp2.png)

## Open an emulator

`Tools → New Controller Emulator…`, then pick a controller. Open as many as
you like, each on its own controller (for example a DDJ-XP2 next to an
XDJ-XZ). Each one is a window you can dock, float, maximize or snap to a
side. The set of open emulators is restored at the next launch.

The [display layers](controller-images.md#display-layers) choose what's
drawn: the `Controller` photo (on by default), the `MIDI` picture alone, and
the `Layout`, which holds the clickable controls.

## Click to resolve a control

Click a pad or button: it flashes, and the status line shows what the
loaded mapping binds that trigger to (deck, function, toggle/explicit
behaviour). Nothing is sent unless [Live send](#send-real-midi-live-send) is
on.

A control mapped as an on/off toggle keeps an amber highlight while "on",
just like the hardware LED.

## See a control as a feature

Under the result line, the **Feature** card shows the control you just
clicked as an object, the way the coming Atelier works with it:

| Row | What it says |
| --- | --- |
| Id | A stable name for this control, e.g. `pad.deck-1-pad-3-pad-mode-2@8` |
| Control | Its name in the controller profile |
| Kind | Button, pad, knob, fader or jog, and its deck |
| Layer | Plain or SHIFT, and the pad mode it belongs to |
| Sends | The MIDI message it sends (channel and note or CC) |
| LED | The message that lights it |
| Actions | What a macro or scene can do with it: tap, press, release, light… |

It follows the emulator's state: the side you click (deck 1 or 2), the pad
mode you picked and a latched SHIFT. The LED row says **assumed, not
verified** when no document gives the LED's address: the app then supposes
it answers on the same note as the button, which is true for most Serato
controllers but not guaranteed until it's checked on the hardware.

## Modes, SHIFT and selections

The emulator remembers state the way the hardware does:

- **Pad modes**: click a mode button (DDJ-XP2 `PAD MODE 1–4`, XDJ-XZ
  `HOT CUE` / `BEAT LOOP` / `SLIP LOOP` / `BEAT JUMP`, Inpulse 500
  `PAD MODE 1–8`, DDJ-FLX4 / DDJ-800 / DDJ-REV5 `… MODE`) and the next pad
  clicks use that mode's bank. On the DDJ-FLX4 and DDJ-REV5, clicking a
  mode button while SHIFT is latched selects its SHIFT mode (e.g. FLX4
  `HOT CUE MODE` → KEYBOARD); release SHIFT to play that mode's pads.
- **SHIFT**: click SHIFT to latch it (it stays lit); pads and buttons then
  resolve to their shifted function. Click again to release. A pad mode
  whose own name contains "SHIFT" (the KEY SHIFT mode of the DDJ-1000,
  DDJ-FLX10 and DDJ-800) is a normal mode, not the SHIFT layer.
- **One-of-many selections** (for example the auto-loop length slots on a
  deck): selecting one lights it and turns the previous one off.

## Knobs, faders and jog wheels

Drag a knob, fader or jog wheel vertically to move it. This is visual only:
continuous controls aren't part of the controller profiles, so dragging
never resolves or sends anything.

With `Mirror my controller` on, the real ones move it too: turn a knob or
slide a fader on your controller and its picture follows, when the app knows
what that control sends (its maker's MIDI list, or a real mapping file). On
a four-deck controller, decks 3 and 4 move the same knobs and faders as
decks 1 and 2. The CMD Studio 4a's pitch faders, which send Pitch Bend,
follow too.

## Send real MIDI (Live send)

Switch `Live send: off` to `LIVE SEND: ON` and pick an output port (`⟳`
refreshes the list). Every pad or button click then also sends the real MIDI
message to that port, so the emulator can play your DJ software. Live send
is off by default.

## Mirror: listen or act

Two switches above the photo make the emulator the real controller's twin, one
per direction:

- `Mirror my controller` (on by default): what you press, turn and light on
  the real controller shows on the photo live (see below), and the emulator's
  SHIFT and pad mode follow the real ones, so a click resolves what the unit
  would send now. Off: the photo ignores the hardware.
- `Act on my controller`: a click on the photo lights that button on the real
  controller (its own port, with the light found by the light check), then,
  a moment later, presses it in your DJ software through the Live send port
  (it turns Live send on). The DJ software can then light it as it does for a
  real press.

## Live feedback from the hardware

Each emulator also follows the real controller, for the controller it shows:
a hardware hit flashes the matching control, a held button gets a thick amber
outline until released, and LED messages sent by Serato fill it amber until
Serato puts the light out (see
[Live Monitor](live-monitor.md#see-what-serato-sends-back-led-feedback)). The
outline is your finger, the fill is the light: a pad Serato keeps lit stays
filled after you release it. A controller Serato drives itself (DDJ-XP2) gets
its pad lights straight from Serato, out of the app's sight.

## Pad colours

Some controllers light each pad in a colour chosen by the MIDI velocity sent
to it. When the controller's official MIDI documentation lists which velocity
gives which colour, the emulator shows a **Pad colours** row. Today that is
only the **Hercules DJControl Inpulse 500**: the Pioneer / AlphaTheta MIDI
message lists only say "colour number 1-127" without the table, and the app
never guesses colour values.

A colour picked in the [Studio](atelier.md) or the
[Designer](surface-designer.md) also shows here: the pad is drawn in that
colour on every open emulator of the same controller.

1. Pick the **deck**, the **pad mode** and whether the colour is for the
   **SHIFT** layer. The documentation gives each pad mode and SHIFT layer its
   own LED, so each one keeps its own colours. These are the same notes the
   pads send, as listed in the
   [controller's profile](../controller-profiles.md#hercules-djcontrol-inpulse-500).
2. Pick a colour (the 19 documented ones, from `No light` to `White`) and
   switch **Paint** on.
3. Click pads. Each one takes the colour in the emulator. With
   [Live send](#send-real-midi-live-send) on, the controller lights up too.
   While Paint is on, a pad click doesn't resolve the pad.
4. Click **Save to sync set**. The colours are stored in the controller's
   [sync set](controller-sync.md) for the active scene, so every Sync
   lights the pads again. A pad that already had a colour in the set gets
   the new one, and the set's other messages are kept.

The row reads saved colours back from the sync set when the emulator shows
the controller or when you switch scene. Switching scene drops colours you
haven't saved.

## Every controller

Every registered controller has an emulator, including ones you build with
[Controller Setup](controller-setup.md). The
[Controller Layout Gallery](../../images/controllers/README.md) shows each
built-in one.

## Related

- [Live Monitor](live-monitor.md)
- [Stage Mode](stage-mode.md)
- [Controller Images](controller-images.md)
- [Mapping editor](mapping-editor.md)
