# ✅ Verify a controller profile

> ✅ Press what is framed on the photo, then say which lights answer: the
> app checks your controller against its profile, keeps what it learns as
> the controller's library, and gives you an audit and a report to share.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Verify a controller profile

## Table of Contents

- [Why](#why)
- [Run a check](#run-a-check)
- [Read the results](#read-the-results)
- [Check the lights](#check-the-lights)
- [The audit](#the-audit)
- [What the app keeps](#what-the-app-keeps)
- [Share the report](#share-the-report)
- [Related](#related)

## Why

Most controller profiles were transcribed from the vendor's MIDI
documentation, or built from rekordbox's mappings, and have never been
pressed on a real unit (`Not yet` in
[Supported controllers](../controller-profiles.md#built-in-controllers)).
Real units also surprise: a Pioneer DDJ-XP2 sends other notes for some
buttons, and has its pad modes 5–8 at all, only while Serato drives it.
A check on your own controller tells you — and everyone, if you share it —
what is really true.

## Run a check

1. Connect the controller, and keep your DJ software as you play with it
   (open or closed).
2. **`File` → `Controller Profile` → `Verify Profile with the Controller…`**,
   tab **`Check`**. The controller detected on your MIDI inputs is
   preselected; pick another one in **Controller** if needed.
3. Set **`DJ software running`** to what is running right now.
4. Untick the **`Categories`** you want to leave out (deck buttons, pads,
   effects…). In **`Ask`**, choose **`Every control`**, **`Only what isn't
   checked yet`** (to carry on another day) or **`Only mismatches and odd
   ones`** (to redo them).
5. Click **`Start`** and press what is **framed in yellow** on the photo —
   then `Hold SHIFT and press…` when the control has a SHIFT layer. The
   frame turns green when it matches, red when it doesn't.
6. **`Skip (not on my unit)`** for a control your controller doesn't have,
   **`Back`** to redo the previous one, **`That was odd`** to flag an answer
   you want to look at again.

Good to know:

- Any deck counts, and for a pad any pad mode: switching decks (SHIFT + a
  deck button, a double SHIFT…) never spoils the check. The line under the
  prompt says what the app heard (deck, pad mode, control).
- **Encoders** (the CMD LC-1's eight, in an `ENCODER` category after the buttons) are *turned*, not pressed: `Turn Encoder 1 a few steps to the right, then to the left`. Any step of that encoder counts, whichever way it goes. Their frame isn't on the photo yet: find them by name.
- Holding SHIFT is never taken for the control asked; the app waits for the
  control itself.
- The app listens a moment after each press (counted from the last one),
  so a control that sends two messages, a double press or a long press is
  judged on all of them.
- Some controls exist only while the DJ software drives the controller. On
  a DDJ-XP2 with no DJ software running, a second click on PAD MODE 1-4
  sends PAD MODE 1-4 again, never PAD MODE 5-8. The check warns at the start
  when the controller is made for a DJ software that isn't chosen, and a
  mismatch that repeats a control already asked says to start it.
- A control without a marker on the photo is not framed: the prompt names
  it.

The app listens through the [Live Monitor](live-monitor.md) (started for
you). While the window is open, the presses are only used for the check:
they don't fire [macros](midi-macros.md).

## Read the results

![A profile check in progress: two controls confirmed, one mismatch](../../images/layout/profile-check.png)

Each answer is listed as it comes:

- ✓ the control sends what the profile says;
- ✗ it sends something else — the line says what, and whether the profile
  gives that message to another control (two controls swapped) or doesn't
  know it at all (a wrong note number);
- ? flagged as odd;
- – skipped.

## Check the lights

Tab **`Lights`**. A button's light often answers another message than the
button sends, so the app never takes a light for granted:

1. Pick the controller's output in **`Send to`** and a **`Category`**.
2. **`Light the next one`**: the app lights one LED and frames the control
   it expects. Answer **`✓ It lit there`**, **`✗ Nothing lit`**, or pick the
   control that lit instead and click **`Another one lit`**. On **`✗ Nothing
   lit`** the app first tries a few other values on the same light (0, 1,
   64, 2, 5), one click each: many lights stay dark on 127 and answer 0 or 1
   (the CMD LC-1's pads light on 0 and go out on 127). When one lights, **`✓
   It lit there`** keeps that value, and the next lights of the same category
   are lit with it first (the other buttons of a row usually answer the same
   value), today and in the next checks. After the last one, or on **`No light at
   all`**, it is saved as "no light": the light show and the next checks
   leave that control out, and the audit shows **none (checked)**.
   A bar under the question fills as you go; at the end the app cheers with
   the tally (lights found, lights with none).
   Each answer lights the next one by itself; **`◀ Previous`** goes back to
   the light before (or to the last one once all were asked) to answer it again.
   A light of the right deck (decks 2 and 4) is framed on the right deck.
   On a DDJ-XP2 with no DJ software running, the pad rows read from the bottom up (the top-left pad
   sends note 12, note 0 lights the bottom-left pad): the framed pad is the one that really lights.
3. **`Colours or other channel…`** (while a light is asked) opens the LED
   probe on it:
   - **`Try every value`** sends 1, 2, 3… up to 127 one at a time: click
     **`■ Stop: I see it`** on a colour, type its name and click **`Name
     this value`**; go on for the next colour. Until colours are named,
     the app only knows on and off.
   - **`Try every channel`**, for a light that stayed dark: the same note on
     channels 1 to 16 in turn; stop when the control lights.
   - **`Try every note`**, for a light that answers another note than its
     button: the on value on notes 0 to 127 of the channel, each one dark
     again before the next. Stop when a light comes on; if another control
     lit, note which (a controller's light notes can be shifted). Try it with
     an on value of 127, then 0, then 1.
   - **`Save`** records the light (channel, note, values, colours) as verified.

   A control answered **`✗ Nothing lit`** is left out of the next checks;
   tick **`Lights marked as none too`** to look for its light again.
   When other values were tried and nothing lit, two buttons appear: **`No light at all`** (this control has no
   light) and **`It has a light, not found`** (it has one, but none of the values lit it). The second is kept apart:
   the control is never counted as lit or as having none, the light show leaves it out, and it is asked again.
   A button with no light whose effect shows on Serato's screen instead: **`It shows on the DJ software`**
   (kept as no light, noted as a display).
   Tick **`Only the lights without an answer`** to be asked only what was never answered, plus what was left as
   not found, instead of every light again.
4. **`Colour chart…`** (next to **`Colours`**, or straight from **Tests →
   Name a Controller's Colours…**) names many colours at once: every light of the
   category picked in **`Category`** (else the pad grid), those answered **`✗ Nothing lit`** included, lights together, each on another value, shown in
   its box (laid out like the grid). Type the colour each one shows,
   **`Next page`** up to value 127 (4 pages for 32 pads), then **`Save`**:
   the colours go to every light of the chart. Leave a box empty when it is
   off or you are not sure. **`On value`** and **`Off value`** are saved for
   every light too: some controllers light on 0 and go dark on 127 (the CMD
   LC-1 does). Opened again, the chart shows the colours named before.
   **`Controller`** at the top switches to another one, and **`Send to`**
   picks that controller's own MIDI output when it is plugged in.
5. **`▶ Play the light show`** lights the whole category in turn, then,
   once colours are named, all the lights together in each colour (once per
   colour name); answer
   **`Each one lit`** or **`Some didn't`**.

Each answer is recorded as verified LED data, which the
[Studio](atelier.md) then uses.

Rings of LEDs around knobs (the CMD LC-1's encoders: 15 LEDs, the knob's own
Control Change, value N lights LED N, 0 clears it) are kept with the other
lights once checked on the unit: the light show then turns one LED round
every ring, and the audit counts them.

To find them, click **`Rings of LEDs…`** (next to **`Knobs`**) and turn a
knob that has a ring: the app hears its channel and Control Change. Click
**`▶ Go round`**: one LED should go round the ring. Set **`LEDs around`** to
the last LED it reached and **`Knobs in a row`** to how many knobs like it
stand side by side (they usually send the next Control Changes: 8 on a CMD
LC-1), name them and **`Save`**. **`All off`** sends the **`Off value`** to every ring of the row: if the
rings stay lit, try another value until they go dark; that value is saved
with the rings and used by the Studio (0 = all off) and the light show.

## The audit

Tab **`Audit`**: every control of the controller with its message, its
status — verified, control verified (on another deck or pad mode),
mismatch, flagged as odd, not on the unit, never tested — what it was
captured with (per DJ software) and whether its LED is verified.
**`Copy audit`** and **`Save audit…`** give it as a Markdown table.

**Correct a line by hand.** The **Status** and **Light** columns are lists you can change:

- **Status**: verified, mismatch, flagged as odd, not on the unit or never tested (asked again by the
  next check). It is saved for the DJ software chosen on the **Check** tab.
- **Light**: **Has a light (seen)**, **Has a light, not found**, **No light**, **Shows on the DJ
  software (no light)** — the button has no light, what it does shows on Serato's screen — or
  **Not checked**. A
  control set to **No light** is never lit by the app (Studio, pad colours, light show): if a light
  check took a pad for dark, set it back to **Has a light (seen)** and the app lights it again.

A mismatch with no DJ software running doesn't count against a control
verified while a DJ software drives it: profiles describe the controller as
you use it.

## What the app keeps

Everything stays in your workspace's `Controllers` folder, one file per
controller: what each control sent, under which DJ software, on which day
(`<controller>.captures.json`), and the lights you confirmed
(`<controller>.leds.json`). Together with the profile they are the
controller's library, which the other tools read: the **Feature** card of
the [Studio](atelier.md) and of the Controller Emulator shows each
control's verdict and verified LED as soon as you answer. Nothing here ever
changes the profile itself.

## Share the report

**`Submit to the project…`** opens a pre-filled GitHub issue (label
`profile-check`) with the report in your browser; nothing is sent until you
submit it there. A long report is copied to the clipboard instead, to paste
into the issue. **`Copy report`** and **`Save report…`** (Markdown, in the
`Exports` folder by default) keep it for you. The report names the
controller, the app version, the input and the DJ software running — no
mapping or personal file is included.

Nobody on the project owns most controllers: their profiles come from the
maker's documents or another DJ program's mapping. For those, the end of the
check says so and makes **`Submit to the project…`** the default button: your
report is what confirms the profile for every DJ who plays that controller.

## Related

- [Supported controllers](../controller-profiles.md): which profiles are verified.
- [Controller Setup](controller-setup.md): build or correct a profile.
- [Studio](atelier.md): use the controller's features, lights included.
- [Live Monitor](live-monitor.md): watch raw MIDI from your controller.
