# 🎨 Studio (light scenes)

> Design what your controller's LEDs show for each sync scene, by clicking
> its controls on its photo — instead of recording or typing MIDI messages.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Studio

## Table of Contents

- [What it does](#what-it-does)
- [Design a scene](#design-a-scene)
- [Save, send and reload](#save-send-and-reload)
- [Play a scene to the DJ software](#play-a-scene-to-the-dj-software)
- [Several controllers in one scene](#several-controllers-in-one-scene)
- [What is kept](#what-is-kept)
- [Your controller, live](#your-controller-live)
- [What a control does](#what-a-control-does)
- [LED addresses](#led-addresses)
- [Remap a control](#remap-a-control)
- [Build a macro on the photo](#build-a-macro-on-the-photo)
- [Related](#related)

## What it does

A [controller sync set](controller-sync.md) is the list of messages the
app sends a controller at launch, when it's plugged in, or when you click
**⟳ Sync**. For its LEDs, what matters is the state those messages leave
the controller in. The **Controller → Studio** tab (the Atelier) shows that state on the controller's
photo and lets you change it control by control.

## Design a scene

**Your controller works as a mouse here.** While the Studio is on screen,
pressing a control on the real controller does what a click on it in the photo
does: in *Light scenes* it picks the control (choose its light), in *Remap* it
finishes the remap, in *Macros* it adds a step. The control flashes on the
photo. A release, or a press on another controller, does nothing.

1. Pick the **Controller** and the **Scene** (the sync scenes you already
   use, and the active one).
2. Click a control on the photo. It works like the
   [Controller Emulator](controller-emulator.md): a pad mode button picks
   the bank the pads use, **SHIFT** stays held until you click it again,
   and the right-hand pads and buttons are deck 2. The **Feature** card
   shows the control you picked.
3. Under **LED in this scene**, choose **Off**, **On**, a colour by its
   name (`green`, `blue`… as you named them on your controller), or **Not
   set** to leave that LED alone. No number to know: the colour chip lights
   the pad in that colour, right away on your plugged-in controller and on
   every open [Controller Emulator](controller-emulator.md) of it.
4. To colour many pads, pick a colour, tick **Paint the pads I click with
   this colour**, then click pads on the photo (or press them on your
   controller): each one takes it.

A light whose colours have no name yet shows **Find its colours…**: it
opens the colour chart, which shows each colour on your controller once so
you can name it. The raw value (0-127) stays in Expert mode, and for lights
whose colours aren't named.

Lit controls show on the photo, and **Scene state** lists every LED the
scene sets; click a line to select that control again.

When the controller has rings of LEDs around its knobs (found with
[Check a Controller → Lights → **`Rings of LEDs…`**](profile-check.md)), a
**`Rings of LEDs`** box, under the LED box, gives each ring a position: **Not set** leaves it as it is, 0
turns it off, N lights its LED N. The rings are saved and sent with the
scene, and **Clear LEDs** clears them too.

![The Atelier tab: a light scene on the XDJ-XZ](../../images/layout/atelier.png)

## Save, send and reload

| Button | What it does |
| --- | --- |
| **Save the scene** | Stores the scene as the controller's sync set for that scene: the next Sync puts the controller in this state |
| **Send to controller** | Sends the scene to the controller now, without saving, to try it |
| **Clear LEDs** | Removes every LED from the scene (other messages stay) |
| **Reload saved** | Drops this controller's changes and reads its saved sync set again |
| **Save all** | Saves the scene's changes for every controller you edited |
| **Send all** | Sends the scene to every controller it covers at once, saved or not |

## Play a scene to the DJ software

A scene sent to a controller only lights its LEDs: the DJ software (Serato)
doesn't hear about it, its decks and effects stay as they were, and it may
soon relight the LEDs its own way. To change the software itself, play the
scene to it instead:

1. Give the software a virtual MIDI port. On a Mac: open **Audio MIDI
   Setup**, **Window → Show MIDI Studio**, double-click **IAC Driver** and
   tick **Device is online**. In Serato, enable that port in
   **Setup → MIDI**.
2. In Serato, MIDI-learn on that port each function the scene should turn
   on. The app sends the same notes as your controller's buttons, so press
   **Send to DJ software** with a one-button scene while Serato is
   learning.
3. Pick the port under **DJ software port** (controllers aren't listed) and
   click **Send to DJ software**.

Every button whose LED the scene lights is *tapped* (pressed then
released) on that port, as if you pressed it; Serato changes state and
lights the controller itself. LEDs set off, knobs and faders, and messages
the scene keeps as is aren't sent. A tap toggles: start from the state the
scene assumes (effects off, for instance), or the tap turns them off.

## Several controllers in one scene

A scene can set up more than one controller, for example an XDJ-XZ and a
DDJ-XP2 for the same club. Switch the **Controller** list from one to the
other: your changes on each one are kept until you save them or click
**Reload saved**.

The line under the lists names the controllers the scene covers. A
controller with changes not saved yet is marked *(unsaved)*. Controllers
that are part of the scene are shown in bold in the **Controller** list.
**Save all** saves them all, and **Send all** sends the scene to every one
of them in one go. A scene no controller has yet shows neither that line
nor these two buttons: the status line at the bottom says what to do.

## What is kept

A sync set may hold messages that aren't LEDs of this controller (a mode
switch, another device's message). The Atelier keeps them, in place, and
lists them as *kept as is*. When a set lights the same LED twice, the scene
keeps the state the controller ends up in (the last value), at the first
message's place.

## Your controller, live

While the Studio shows a controller that is plugged in, it follows it: hold **SHIFT** on
the unit and the photo shows its SHIFT layer, release it and the plain layer comes back.
A **● Live** line above the status says the deck each side is on once the unit switched
(`● Live · left: deck 3 · SHIFT held`), and warns when another controller plays another deck on the same side (`⚠ XDJ-XZ on deck 1`).

On stage, **Full screen** puts the photo and the **● Live** line (in large type) alone on the
screen, still following the controller; **Esc** or **Leave full screen** brings them back.

![The Studio in full screen, following the DDJ-XP2 with SHIFT held](../../images/layout/studio-full-screen.png)

## What a control does

Click a control (or press it on your controller): the **Feature** card says what it
does, from three sources:

| Row | Where it comes from |
|---|---|
| **The controller does** | What the unit does with it whatever the software: its SHIFT button holds the SHIFT layer, its deck switch (when the catalog knows it) |
| **Your DJ software does** | The functions your Serato DJ Pro mapping binds to its message: the preset Serato has loaded, else a file named after the controller. Read only. A function in a SHIFT layer says so (`with modifier_1 = on`). The tooltip names the file |
| **This app does** | The macros its press fires |

A control nothing uses says **Free**: give it a macro, a pad sound or a function in
your DJ software. A controller Serato DJ Pro drives with its own built-in support (the XDJ-XZ, the DDJ-XP2) is never called
free: that support isn't in any file, so the row says the control isn't in your mapping file and Serato may
still use it.

## LED addresses

Most controller documents don't say which message lights which LED. When
they don't, the app assumes the LED answers on the same note as its button,
which is true for most Serato controllers; the **Feature** card says
*assumed, not verified* until it's been checked on the hardware.

To check it, plug the controller in, select the control and click **Probe
this LED…**:

1. The output port is the controller's own when it's connected.
2. **Send this value** sends the value to the address shown (channel and
   note): look at the control. If nothing lights, try another note.
3. Set the **On value** and **Off value** that work, and for a control
   with colours, send a value, type what you see (`red`, `dim blue`) and
   click **Name this value**; repeat for each colour you want to keep.
4. **Save** records the LED as verified: the Feature card then says
   *verified (LED probe <date>)*, and the Atelier and macros use that
   address and those values.

The results are kept per controller in the workspace's Controllers folder
(`<controller>.leds.json`). The **Lights** tab of
[Verify a controller profile](profile-check.md) records them too, a whole
category at a time.

The card's **On the unit** line says what that check saw the control send:
*verified*, a *mismatch* with the message the unit sent, or *never tested on
the unit*, with the DJ software that was running. A check or a light
recorded while the Atelier or a Controller Emulator is open shows up there
at once, without reloading: your unsaved scene stays as it is.

![The LED probe](../../images/layout/atelier-led-probe.png)

## Remap a control

The Atelier can also make one control act as another, without editing the
DJ software's mapping: messages go through a [MIDI Routing](midi-routing-and-clock.md)
route (from the controller to the DJ software's virtual port), and the
route's remaps rewrite them on the way.

1. Under **Remap through a route**, pick the route (add one in MIDI
   Routing first).
2. Select the control to remap, click **Remap from this control**, then
   click the control it should act as: its presses now leave as that
   control's.
3. Or click **Block this control** to drop its messages on that route.

The list shows each remap in words (`BEAT SYNC (deck 1) → QUANTIZE
(deck 1)`); select one and click **Remove remap** to undo it. Remaps are
the same rules the route's **Transform** dialog edits, and they are saved
with the routes when the app closes.

![A remap in the Atelier](../../images/layout/atelier-remap.png)

## Build a macro on the photo

The **Macros** tab, beside **Scene state** and **Remap**, edits a
[MIDI macro](midi-macros.md) by clicking controls instead of typing
messages.

![The Atelier's Macros tab: two LED steps added by clicking the photo](../../images/layout/atelier-macros.png)

1. Pick the macro. The photo switches to the controller it is about:
   - a macro whose output is a controller changes that controller's LEDs;
   - a macro that *simulates* a controller imitates its presses (a tap, a
     press, a release, or a value for a knob).

   A macro that sends plain MIDI can't be edited this way: give it a
   controller as output, or the controller it simulates, in
   **Macros → Manage Macros…** first.
2. Choose what a click adds in **A click adds**, then click controls on the
   photo. Pad mode buttons and SHIFT work as on the controller.
3. Select a step to set its **Delay**, move it **Up** or **Down**, or
   **Remove** it.
4. **Save macros** keeps the changes; **Revert** drops them.

**Steps** picks the list you edit: the **Main steps**, or the **Second steps
(toggle)**. A macro with second steps is a toggle: it plays them every other
time.

Choose **wait for a press** in **A click adds** to add a step that pauses
the macro until that control is pressed. For such a step the delay field
reads **Wait at most**: how long it waits before giving up (0 = the longest
wait).

Saving in **Manage Macros…** reloads this tab and drops changes not saved
here.

## Related

- [Controller sync](controller-sync.md)
- [Controller Emulator](controller-emulator.md)
- [MIDI macros](midi-macros.md)
