# 🗺️ Mapping editor

> Open a Serato or Traktor MIDI mapping and see it the way a DJ thinks: per
> channel, per deck, or per physical control. Edit safely, validate, and
> save a file your DJ software opens again.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Mapping editor

## Table of Contents

- [What it does](#what-it-does)
- [Open a mapping](#open-a-mapping)
- [Dashboard](#dashboard)
- [Three views of the same mapping](#three-views-of-the-same-mapping)
- [Modifier layers (case blocks)](#modifier-layers-case-blocks)
- [Find which control triggers a function](#find-which-control-triggers-a-function)
- [The controller layout](#the-controller-layout)
- [Edit safely](#edit-safely)
- [MIDI Learn](#midi-learn)
- [Validate and save](#validate-and-save)
- [Related](#related)

## What it does

A Serato mapping file can run to 16,000+ lines of XML. The mapping editor
parses it into decks, channels, controls and functions, shows it next to a
drawing of your controller, and keeps every edit undoable and validated.

![By Controller](../../images/layout/by-controller.png)

## Open a mapping

`File → Open Mapping…` and choose a Serato `.xml` or Traktor `.tsi` mapping
(the dialog starts in your DJ software's mapping folder; `File → Open Recent
Mapping` lists the last ones). The
app recognizes the format from the file's content; when it isn't sure, it
asks which software the file belongs to. The software is then shown as a
badge on the Dashboard (Serato in orange, Traktor in teal) and in the window
title.

Traktor `.tsi` files have their own page: [Traktor mappings](traktor-mappings.md).

## Dashboard

The first tab summarizes the loaded file and gives each registered
controller its own overview: reference picture, MIDI availability
(`MIDI: available` when a connected port matches the controller), and
shortcuts into the `Channel`, `Controller` and `Images` views.

![Dashboard](../../images/layout/dashboard.png)

## Three views of the same mapping

| View | Organized by | Use it to |
| --- | --- | --- |
| **By Channel** | MIDI channel → control → event → function | Inspect or fix one raw XML mapping precisely |
| **By Deck** | Serato deck → slot → function | Edit a function once for all its duplicate copies |
| **By Controller** | Controller → section (PAD, DECK, EFFECT…) → physical control | Find what a physical button does |

Each view shows one column per channel, deck or controller. When a mapping
uses more columns than fit, the row scrolls sideways instead of squeezing
them.

Selecting anything in one view highlights the matching controls in all
three layouts. Clicking a control in a layout jumps to its raw entry.

![By Deck](../../images/layout/by-deck.png)

![By Channel](../../images/layout/by-channel.png)

## Modifier layers (case blocks)

Hand-edited Serato mappings can give one button several functions, one per
modifier state: Play while a modifier is off, Reverse while it is on. Serato
writes each layer as a `<case>` block with a `<condition>` naming the
modifiers (`modifier_1` … `modifier_3`) and whether each must be on or off.

DJ MIDI Studio keeps these blocks exactly as written when you save, in their
original order, and shows them everywhere:

- **By Channel** shows a `Case: modifier_3 = off` row under the control,
  with its bindings inside; select a binding to edit it as usual.
- **By Deck**, the function search, the cheat sheet and Compare mappings add
  the condition in brackets (`reverse [modifier_1 = on]`).
- Two functions on the same button under *different* conditions are not a
  conflict; two under the *same* condition still are.
- A modifier's own definition (`<modifier_3>`) needs no deck or slot.

### Edit a layer

Select the `Case` row: the edit panel shows each condition as a
**Modifier**, an **Operator** and a **Value**. The lists offer the modifiers
and operators your file already uses (`equal`, and `on` / `off` for values),
but you can type anything.

- Change them, **Add condition** or **Remove condition**, then click
  **Apply conditions**. A layer keeps at least one condition.
- **Remove layer** turns its bindings back into ordinary ones, active
  whatever the modifiers.
- To put an ordinary binding on a layer, select it (the `click` or
  `output` row), pick the modifier and its value, and click **Move into a
  modifier layer**.
- In **By Deck**, select a function: the panel shows its layer. A function
  inside a layer gets the same conditions, **Apply conditions** and
  **Remove layer**; an ordinary one gets **Move into a modifier layer**. The
  function stays selected in By Deck afterwards, under its new layer. When
  the binding also carries other functions, the panel says so: they move
  with it.

Each of these is one step of **Edit → Undo**. A file you don't edit is
still saved exactly as it was. Serato repeats a trigger several times in a
mapping, and the copies must stay identical: a layer change applies to
every identical copy of the trigger at once (the panel says how many), and
is still one undo step. A copy that already differs is left alone.

## Find which control triggers a function

The trees answer "what does this button do?". The **Find function** field,
at the top of the editing column on the three mapping tabs, answers the
reverse: type what you want a control to *do* and the list shows every
control bound to it.

- Words match the [readable function names](function-names.md) and the
  original Serato tags, ignoring case, accents and underscores: `loop roll` finds
  `auto_loop_roll_specific_length`, shown as `Loop roll`.
- `deck 2` or `slot 3` keep only that deck or slot, numbered as the file
  stores them (the same numbers the By Deck tab shows); a bare number
  matches either one.
- `output` (or `led`) keeps only LED feedback, `click` only button presses.
- French keywords work too, whatever the interface language, and mix with
  the English ones: `platine 2` = `deck 2`, `emplacement 3` = `slot 3`,
  `sortie` / `voyant` = `output`, `clic` / `appui` = `click`.
- The list under the field picks a **category** (Transport, Hot cues,
  Loops, Effects…, each with how many functions the mapping has in it):
  with an empty field it lists that whole category, with words it keeps
  only the matches of that category. The same categories group the
  functions of the [Designer](surface-designer.md).

Each result shows the function, its deck and slot, then the MIDI trigger
and the physical control it resolves to (hover for every controller that
shares that trigger). Selecting a result outlines **all** its controls in
red on the layouts and selects the first one in the current tab, like
clicking it on the layout.

![Find function: “loop roll” and the controls it outlines](../../images/layout/function-search.png)

## The controller layout

Under each tree, a dark performance-style drawing of the controller shows
which controls are mapped, colored by deck. Pads, buttons, knobs, faders and
jog wheels have their own shapes. For the controllers with measured
geometry (DDJ-XP2, XDJ-XZ, DDJ-1000, DDJ-FLX10, DDJ-S1, DDJ-REV1, Numark Mixtrack Pro
FX, Behringer CMD LC-1, CMD Micro and CMD Studio 4a, Korg nanoPAD2), controls sit at their true positions on the real controller photo
(the `Controller`, `MIDI` and `Layout` [display
layers](controller-images.md#display-layers)); other controllers use a tidy
grid.

`By Deck` adds a deck filter to color only one deck. The last few selections
stay softly highlighted so you can follow where you've been. With the
[Live Monitor](live-monitor.md) running, the layouts also react to the real
hardware.

## Edit safely

The panel on the right edits the selected item; every change is undoable
(`Edit → Undo` / `Redo`).

Serato repeats each trigger several times in a mapping, and those copies
must stay identical, so deleting them breaks the mapping. In **By Deck**,
one edit updates every copy at once, so they can never drift apart. Prefer
it over editing copies one by one in By Channel.

## MIDI Learn

To move a function to another button, let the controller tell the app which
one:

1. Select the function: a group in **By Deck** (moves every duplicate copy
   at once), or a control or function in **By Channel**.
2. Click **Learn** in the editing panel, then press the new control on your
   controller within 10 seconds. Click **Cancel** to stop early.
3. The trigger (MIDI channel, Note/CC and number) is replaced. It is one
   ordinary edit: `Edit → Undo` puts the old trigger back.

Only a press is learned: releasing a button or LED feedback never counts.
Learn listens through the [Live Monitor](live-monitor.md) and starts it on
every input if it isn't running; with no MIDI input connected, it says so.

If the control you press is already used by another function, the app lists
what it is bound to and asks before reassigning: say **No** to keep the old
trigger. In By Channel, the trigger belongs to the whole control, so
learning on a function moves every function of that control with it.

## Validate and save

1. `Edit → Validate` checks the structure and looks for conflicts; results
   appear as errors, warnings and info in the right-hand panel. Duplicate
   copies are reported as *info* only, since they are expected.
   **Ready for live…** (next to it, or `Edit → Ready for Live…`) runs a
   pre-gig check — see [Ready for live](live-ready-check.md).
2. `File → Save Mapping` or `Save Mapping As…` shows the exact changes (a
   diff) before writing. The version it replaces is kept next to the file
   (`<name>.bak`) and the file is written in one atomic step.
3. `File → Restore Previous Version…` puts that previous version back, even
   in a later session. `File → Show Mapping in Finder` shows where the file is.
4. `File → Compare With Previous Version` (or `Compare Mapping With…` for
   any other file) lists what changed, trigger by trigger — see
   [Compare mappings](mapping-diff.md).

An unedited file saves back byte-for-byte identical.

## Related

- [Traktor mappings](traktor-mappings.md)
- [Compare mappings](mapping-diff.md): what changed between two mappings
- [Ready for live](live-ready-check.md): a pre-gig check of the mapping.
- [Readable function names](function-names.md): the short names the trees
  and Find function show.
- [Controller Emulator](controller-emulator.md): click through the mapping
  on an interactive controller.
- [Controller Setup](controller-setup.md): add a controller the app doesn't
  know yet.
