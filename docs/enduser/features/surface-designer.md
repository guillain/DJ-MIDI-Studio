# ✏️ Designer

> Draw your controller: drag pads, buttons, knobs and faders onto a surface,
> then click each one to choose what it does, without typing MIDI.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Designer

## Table of Contents

- [What it does](#what-it-does)
- [Draw the surface](#draw-the-surface)
- [Give each control a function](#give-each-control-a-function)
- [MIDI messages and conflicts](#midi-messages-and-conflicts)
- [Sounds on pads](#sounds-on-pads)
- [Play a matrix as a sampler](#play-a-matrix-as-a-sampler)
- [Zoom and full screen](#zoom-and-full-screen)
- [Dress it like a machine](#dress-it-like-a-machine)
- [Use your real controller](#use-your-real-controller)
- [Start from my live set](#start-from-my-live-set)
- [Where it is kept](#where-it-is-kept)
- [Start from a Serato mapping](#start-from-a-serato-mapping)
- [Export for Serato](#export-for-serato)
- [Cheat sheet](#cheat-sheet)
- [What comes next](#what-comes-next)
- [Related](#related)

## What it does

**Controller → Designer** is a blank controller you build yourself: useful for
a controller whose layout you can change (custom pad pages, user modes), or
to plan a mapping before writing it. You place the controls, then say what
each one does on each deck and layer. The app picks the MIDI messages and
warns you when two controls would send the same one.

![The Designer: a deck with its jog wheel, fader and knobs, a pad matrix and a mixer matrix](../../images/layout/surface-designer.png)

## Draw the surface

- Drag a **Pad**, **Button**, **Knob**, **Encoder**, **Fader**, **Jog
  wheel**, **Crossfader**, **Touch strip** or **Switch** (a selector with set
  positions, like a crossfader assign A / THRU / B) onto a free cell. Clicking it
  instead puts one on the first free place.
- Some controls take more than one cell: a jog wheel 2×2, a fader and a
  touch strip 1×2, a crossfader 2×1. Change it with **Size** in the
  control's settings (refused when it would cover another control).
- **New surface** starts from a blank surface or a **template**: a 2-deck or
  4-deck controller (decks with jog, tempo fader, Load, Sync, Cue, Play,
  Shift and Censor, their pads, mixer channels, crossfader), a pad
  controller, an 8×8 pad grid or a 2-channel mixer. A template is only a
  layout with functions Serato's own files use; every control gets the
  next free MIDI message, to change or learn from your controller.
- **New surface → A controller of the catalog** lays out a supported
  controller (DDJ-XP2, XDJ-XZ, CMD LC-1…): every control with the exact
  message it sends, one matrix per section and deck, each laid out with the
  rows and columns of the real unit (measured on its photo), top to bottom as
  on the unit (plain layer, first pad mode, decks 1 and 2), with its SHIFT
  button, its jogs and the faders and knobs its official MIDI list gives (the
  mixer, tempo and effect knobs of the XDJ-XZ (with its VINYL SPEED ADJUST knobs, its X-PAD, its MIC EQ, AUX TRIM and ROTARY SELECTOR), DDJ-FLX4, DDJ-REV1, DDJ-800,
  DDJ-1000, DDJ-FLX10 and DDJ-REV5; the browse encoders of all of them but
  the XDJ-XZ, and of the DDJ-XP2, and the DDJ-XP2's touch strips; the Hercules DJControl Inpulse 500's knobs, faders, crossfader curve switch and encoders (from its MIDI COMMANDS sheet) and the Inpulse 300's (with its FX and DRY/WET knobs) and 200's (from Mixxx's mappings, on Hercules' own top-down photo); the Korg nanoKONTROL2's eight faders, eight knobs, S / M / R and transport buttons (from Mixxx's mapping, on Korg's own top-down photo); the Numark Mixtrack Pro FX's and Mixtrack (Pro) 3's knobs, faders, encoders,
  FX toggles and touch strips, from Mixxx's mappings; the DDJ-S1's knobs, faders, NEEDLE SEARCH strips, encoders (AUTO LOOP, EFFECT SELECT, PARAMETER, BROWSE) and switches (FX CH SELECT, FADER START, C.F.REV, crossfader curve) and the CMD LC-1's eight
  encoders, from real units; and for every other controller of the catalog and its library, the knobs, faders and encoders rekordbox's or Mixxx's mapping of it binds; the CMD Micro's pitch and volume faders, MAIN/CUE LEVEL, BROWSE and crossfader and the CMD Studio 4a's FX, EQ and MAIN knobs, faders, crossfader and BROWSE encoder from their Traktor export, on their photos), each where it sits on the
  unit (the DDJ-REV5's front-panel knobs excepted). A control the photo
  doesn't place yet goes in a row under its matrix, or in a matrix of its own. No function is set: give
  each control its function, then **Export for Serato…**.
- **Add a matrix** adds another grid of cells (4×2, 4×4, 8×2, 2×2, 1×4,
  8×1, or **Custom size…** up to 16×16), or a **filled matrix** (a deck,
  pads, a mixer channel, a crossfader, an FX unit, a transport row) whose
  functions go on the deck shown at the top, under the others: build the whole controller from several matrices,
  a deck, its pads, the mixer. Drag a matrix by its title bar to place it:
  it moves in small steps, and with **Magnet** ticked (above the board) it
  sticks to the edges of the others, one small gap apart. Dropped on another
  matrix, that one moves down to make room (and the ones under it in turn).
  Click a matrix to rename it, change its columns and rows, give it a
  **Background** colour, duplicate or remove it.
- Reuse what you prepared: **Duplicate** a matrix (a copy with new MIDI
  messages) or **Duplicate for the next deck** (its functions move one deck
  on, "Deck 1" becomes "Deck 2"), **Duplicate** a control from its
  settings, and **This surface → Duplicate this surface** or **Delete this
  surface…**. **Remove this matrix** takes its controls with it, after a
  question.
- Drag a control to move it, to another matrix too. Dropped on another
  control, the two swap when each fits in the other's place.
- Select a control and press Delete, or click **Remove**.
- Changed your mind? **Undo** (or Ctrl+Z) undoes the last change, **Redo** (or
  Ctrl+Shift+Z) redoes it, up to 100 steps back, until you open another
  surface.
- **New surface** starts another one. The **Surface** list is also where its
  name is typed: type over the name and press Enter to rename it.

## Give each control a function

Click a control: the **Selected control** panel shows its settings in two
columns, **The control** (name, type, size, function, its MIDI message) and
**Light and sound** (colours, sound, what a press does).

- **Normal** / **SHIFT** and **Deck 1** to **Deck 4** at the top choose the
  layer and deck you are setting. A control can do something different on
  each of them; the surface shows the functions of the layer and deck chosen.
- **Function** lists the Serato functions found in real mapping files (the
  same names as the Mapping tabs), grouped by category: Transport (Play,
  Cue, Sync…), Hot cues, Loops, Beat jump, Tempo and key, Beat grid and
  quantize, Effects, Sampler, Flip, Mixer, Library and loading, Screen and
  layout, DVS and inputs, Modifiers (SHIFT), then Other. A function's
  category comes from its own name; one whose name doesn't say what it does
  stays in Other. Choose **No function** to clear it.
- **Slot** is Serato's slot number for that function. For **Hot cue** it reads
  as the hot cue number. What a slot means for other functions (a loop length,
  for instance) is not confirmed, so it stays a number.
- Pads and buttons get a **Colour at rest**. On a surface made from a controller
  (**A controller of the catalog**, a live set, or one learned from your
  controller), the colour also lights the real pad, and every open
  [Controller Emulator](controller-emulator.md) of that controller shows it:
  - colours you named in the [Studio](atelier.md)'s colour chart show as
    chips with their names (`bleu`, `rouge`…): click one;
  - a light whose colours have no name yet lights in its usual colour, and
    **Find its colours…** opens the colour chart;
  - a control with no light recorded says **Shown in the app only**.
- **Several pads at once**: ⌘-click or Shift-click pads to add them to the
  selection (again to take one out), or select a matrix and click **Select its
  pads**, or drag a rectangle from a free cell over them, or press ⌘A (Ctrl+A)
  for the whole matrix. A colour at rest, a colour when pressed, **On press**, the volume,
  **Plays on** and **No sound** then go to every selected pad (the line at the
  top of the settings says how many); a changed press mode keeps each pad's own
  volume. A **Function** goes to all of them too: **Hot cue** numbers them in
  reading order, row by row, from the number shown (a grid of 8 pads → hot
  cues 1 to 8; past hot cue 16 the pads keep what they had). The name stays
  per control. Delete removes them all.
- **One deck per column** (or per row): with several pads selected, **On decks**
  chooses where their function goes. **The deck shown above** puts it on the
  deck chosen at the top; **One deck per column** makes the first selected
  column play deck 1, the next deck 2, and so on (deck 1 again after deck 4),
  with hot cues starting again at the top of each column — on a CMD LC-1, four
  columns of hot cues for four decks in one click. A pad playing another deck
  than the one shown says it: **Deck 3 · Hot cue 1**.
- **Colour when pressed** is the colour the pad shows while you press it on
  your controller (**Unchanged**: a press keeps its colour at rest). Picking
  one shows it on the real pad for a moment. **On press** says how long it
  stays: **Once** (a short flash, or as long as its sound plays), **Until
  pressed again** (the next press puts it back at rest) or **While held**. The
  app lights it whenever it is open, without any DJ software, on controllers
  whose lights it knows. In the Designer, a pad you press on your controller
  shows its colour when pressed on the surface too.
- **Try it** (under the pad's settings) works like the pad itself: hold it
  and the pad's sound plays and the real pad shows its colour when pressed,
  as **On press** says, without touching the controller.

## MIDI messages and conflicts

Each new control gets the next free message: a **Note** for pads and buttons
(from 36), a **Control Change** for knobs, encoders and faders (from 16), on
channel 1. The control's panel says it in words (**Sends**: *Note 36 on
channel 1*): click **Learn from the controller** and press the real control
to take its message, no number to type. Expert mode shows **Message**,
**Number** and **Channel** to edit by hand. A red outline means two controls send the same message on the same
channel: the DJ software couldn't tell them apart.

A fader can also send **Pitch Bend**, as the CMD Studio 4a's pitch faders do
(they come with its surface): Pitch Bend has no number, so only one control
per channel can send it. Serato export leaves such a fader out (no real
Serato file binds a function to Pitch Bend yet), and Mix Together doesn't
play it on the other computers.

The line under the surface says what is left: conflicts, controls without a
function on deck 1, or that the surface is complete.

## Sounds on pads

Put your own sounds (a sample, a stem, a jingle) on the pads of a surface, and
the app plays them when you press those pads on your controller. It plays them
itself, on the sound card you choose: nothing is sent to your DJ software.

- **Drop a sound file** (WAV, MP3, FLAC, AIFF, M4A, OGG…) on a pad of the
  surface: the pad shows `♪` and the file's name. Dropped on a free cell, it
  makes a new pad for it. Your file is only read, never changed or moved.
- **Several sound files dropped at once** on a matrix (or its **Put sounds on
  its pads…** button) go one per pad, sorted by name, along the rows from where
  they land: free cells get a new pad, knobs are skipped, the files past the
  end are left out (the line under the surface says how many). The pads that
  got one stay selected, ready for a colour or a press mode.
- **Sound** in the settings of the selected pad shows the file; **Choose a
  sound…** picks another one and **Remove** takes it off.
- **Ready-made sound** is for when you have no file at hand: pick a **Kick**, a
  **Snare**, a **Siren**, a **Bass drop**… (14 sounds in Drums, Effects and
  Bass) and the pad plays it right away. The app makes these sounds itself, so
  there is nothing to download or license. Each one is written once as a WAV
  in the `Sounds/Starter` folder of your workspace, and the pad then uses that
  file like any other: copy it, or replace it with your own under the same
  name. With several pads selected, they all get the sound.
- **On press** chooses what a press does: **Once** (to the end; pressing again
  starts it over), **Until pressed again** (a press starts it in a loop, the
  next one stops it) or **While held** (it stops when you let go). It is the
  same setting as for the colour when pressed: the light follows the sound. **Volume** sets how loud that pad
  plays.
- **Sounds of:** (next to Normal / SHIFT / Deck) chooses whose pad sounds you
  see and set: **Every scene** (the default set) or one of your scenes (the
  **Scene:** menu at the top right of the window). A scene plays the sounds of
  Every scene until you change one of its pads here; from then on it keeps its
  own (a pad can even be silent in it), and **Use the sounds of Every scene**
  makes it follow the default set again. Switching the app's scene switches
  the sounds the pads play, and the Designer shows that scene.
- While pad sounds play, a **♪ 2 · Stop** lamp shows at the top right of the
  window (and in Stage Mode) with how many play: a click stops them all and
  puts the pads lit by a loop back to their colour at rest.
- It plays whenever the app is open, the Designer on screen or not, as long as
  the controller's presses reach the app (the Live Monitor listens to your
  controller).
- In **⚙ Preferences → Sound**, **Play on** chooses the sound card
  (headphones, a mixer channel, speakers; by default the computer's output), and
  **Outputs** its pair of outputs: on a DJ mixer or an all-in-one (an XDJ-XZ has
  12 outputs) each pair goes to one of its channels, so you choose which channel
  the pads play on; set that channel's input to USB. On an XDJ-XZ each pair
  shows where it arrives: **1-2 · mixer channel 1** to **7-8 · mixer channel
  4**, **9-10 · master** (past the channels) and **11-12 · headphones** (to
  pre-listen a pad in your headphones only).
- **Plays on** (in a pad's settings, when the sound card has more than two
  outputs) sends that pad to its own outputs, so one pad plays on a mixer's
  channel 1 and another on channel 2; **As in Preferences** follows the outputs
  chosen in the Sound tab.
  **Test the sound** plays a beep there, and **Measure the delay** says in
  milliseconds what the app adds between a press and the sound (great under
  20 ms, fine up to 40; a sound card of an audio interface does best). While a
  pad carries a sound the app reads your controller more often, and the card
  stays open through the pauses of a set so that the first press is as quick as
  the next. The card is only opened at the first
  press, and let go after a few seconds of silence.

- **The pad lights up on your controller** when it has a sound, so you see
  which pads play without any DJ software running. It uses the colour you
  picked for the pad, else the pad's usual light. This works for controllers
  whose lights are known to the app, and the lights come back when you plug the
  controller in again. A pad that has no light data stays dark: the app never
  guesses one.

A pad whose file has moved says so in the status bar when you press it. Faders,
knobs and wheels take no sound, but a knob or a fader can turn them:

- **Click a knob, a fader or an encoder**: **Turns** chooses what it does to the sounds,
  **Volume**, **Filter** or one band of an equaliser: **Lows (EQ)**,
  **Mids (EQ)**, **Highs (EQ)**, or **Echo**. **Of** chooses **Every sound** of the surface or one
  pad.
- **Filter** works like a DJ mixer's: in the middle everything goes through,
  to the left it keeps the lows (a low-pass), to the right the highs (a
  high-pass).
- An **equaliser knob** works like a mixer's too: in the middle the sound is as
  it is, to the left its band goes away (−24 dB, a kill), to the right it is
  lifted (+6 dB). It adds to the pad's own shape.
- An **Echo** knob sends the sounds into a live echo, as on a DJ mixer's
  effects: turned to the left there is none, the further right the more of
  each hit comes back ¾ of a beat later (at the app's tempo), again and
  again, quieter each time. The repeats ring on after the pad stops; stopping
  every sound stops them too.
- **Throw an echo** in one go: click a button (or a pad) with no sound and
  choose **Hold to** › **Throw an echo**. While you hold it, everything playing (or
  only the pad chosen in **Of**) goes into the echo at once; let go and the
  repeats ring on and fade. No Echo knob needed.
- **Cut the dry sound** (another **Hold to** choice): while you hold it, the
  sounds go silent and only their echo is heard; let go and they come back
  where they are, as they never stopped. Hold it together with a **Throw an
  echo** button for an *echo out*: the track leaves on its repeats.
- **Cut the lows**, **Cut the mids** and **Cut the highs** (other **Hold to**
  choices): while you hold one, that part of the sounds (bass, middle or
  treble) goes at once, like the kills on a DJ mixer; let go and it is back.
- **Switch the filter off** (another **Hold to** choice): while you hold it, the
  **Filter** knob does nothing and the sound comes back open; let go and the
  filter is back where the knob stands.
- **Mute** (another **Hold to** choice): while you hold it, the sounds go silent
  and so does their echo (unlike **Cut the dry sound**, which keeps the
  echo); they play on underneath, so letting go brings them back in time.
- An **encoder** (an endless knob, like the CMD LC-1's eight or a Pioneer
  BROWSE knob) moves them a step each notch: about a full turn from silent to full volume, 32 notches
  from the middle of the filter to one end.
- A knob with a **ring of LEDs** around it (the CMD LC-1's encoders, once found
  with Check a Controller → Lights → **Rings of LEDs…**) gets **Ring at rest**:
  the LED the app lights while it is open (**Off**, or **LED 1 of 15** to **LED 15
  of 15**), drawn as a ring of dots around the knob on the board. A knob that **Turns** a sound starts at **Where its sound stands**,
  and its ring follows as you turn it: LED 1 at the left end, the middle one
  with the filter open, the last one at the right end. The app chooses which
  LED lights; no ring colour has been found on a controller yet. An encoder
  whose ring isn't recorded yet shows **Find its ring of LEDs…** instead: it
  opens Check a Controller on that controller's Lights with Rings of LEDs…
  started; once saved, **Ring at rest** appears in its place.
- A surface made from a controller before the app knew some of its controls
  (the CMD LC-1's encoders) says so under the board: **This surface → Add the
  controls it lacks** puts them in a new matrix at the bottom, and leaves the
  rest as it is.
- It acts at once on the sounds that are playing, and the next press of a pad
  keeps where the knob is. Turning it never plays a sound.
- Renaming a pad keeps the knobs that turn it. For the filter, a knob for one pad
  wins over one for every sound; the volumes combine (a pad
  at half under every sound at half plays at a quarter).

### Shape the sound

Under **Sound**, **Shape the sound…** changes how the pad plays its file;
the file itself is never touched.

- **Equaliser**: **Low**, **Mid** and **High**, from a cut (all the way left,
  like a mixer's kill) to +12 dB.
- **Filter**: left muffles it (low-pass), right thins it (high-pass), the
  middle leaves it alone.
- **Pitch**: up to an octave higher or lower. Like a record, higher plays
  faster and shorter, lower slower and longer.
- **Play it backwards**.
- **Echo** (how loud the repeats are, and the time between them) and
  **Reverb** (from a small room to a big hall): they ring on after the sound.
  The echo's time is in beats (¼, ½, ¾, 1 or 1½) by default: it follows the
  app's tempo (the MIDI Clock's master, else the samplers' **Tempo**), so the
  repeats land in time; in ms it stays fixed whatever the tempo.

Hold **Listen** to hear it as set, **Flat** puts everything back. With
several pads selected, **OK** gives them all the same shape, each keeping its
own file. The pad's name then says what is changed (*kick · EQ, echo*), the
shape is saved with the surface, and a sampler's steps play the shaped sound
too. The live knobs (volume, filter) still act on top.

## Play a matrix as a sampler

A pad grid can become a sampler: a light runs along its pads in time, like a
chaser, and every pad you switch on plays a sound when the light reaches it.
Each row of the grid is one sample; the sampler loops, so what you add plays
again on every pass. On a Behringer CMD LC-1, its 8 rows of 4 pads give 8
sounds and 4 steps (turn the steps to get 4 sounds and 8 steps).

The quickest way in: **Controller › My controllers**, then **Make a sampler**
(or **Open the sampler**) on your controller's card. The Designer opens on its
pad grid, already set as a sampler, with the grid and its settings in view. It
works in Simple mode too. By hand:

1. Click the matrix's title bar, then tick **Play it as a sampler**. Under
   **Sampler**, the line below **Play** says what is ready and what to do next.
2. Each row is one sound: drop a sample on its first pad (or use **Put
   samples on its pads…**). The steps run left to right; **Steps run** turns
   them top to bottom, and then each column is a sound.
3. Press pads on your controller: each press switches its step on or off.
   Clicking one of its pads here shows **Sampler settings…**, which takes you
   back to the sampler's settings.

**Its lights on your controller.** When the colours of its pads are recorded
(Tests › Check a Controller, the light check, as on the CMD LC-1), two lists
under **Sampler** colour the whole grid at once: **Steps switched on** and
**Running light**, each in a colour of that chart (or **Lit as usual**). A new
sampler starts with its steps in the chart's first colour and the running
light lit as usual: on the CMD LC-1, green steps and a red light, so you always
see where the light is. A step that would look the same as the light goes out
as it passes. Pads you coloured one by one stay as drawn (**As drawn on each
pad**) until you pick a colour for all. A
   step switched on while the sampler is stopped plays its sound once, so you
   hear what you add.
4. Click **Play**. The light runs and the steps that are on play. **Stop**
   (or the ♪ Stop lamp) stops it; **Clear the steps** switches them all off.

- **Tempo**: when the MIDI Clock has a master (Ableton Link, the sound,
  your taps or the tempo set in the MIDI Clock panel), the sampler follows it
  and its first step falls on the bar's 1. Otherwise it plays at the
  **Tempo** you set here, and **Play** is the 1.
- **A step lasts**: automatic makes one run about a bar (8 steps = eighths,
  16 = sixteenths); pick a beat, a half, a third (triplets) or a quarter.
- **Start / stop with**: a button of your controller, outside the grid, that
  starts and stops the sampler, so you can play it without the computer.
- On the real pads, a step switched on shows the pad's colour at rest and the
  light shows its colour when pressed. A step that would look the same goes
  out while the light is on it, so you always see where the light is. Pads
  light only when their colours were found in the Studio.
- A step always plays its sound once from the start, whatever **On press**
  says. The volume, trim, outputs and sound knobs of that first pad apply.
- The steps are saved with the surface, and **Undo** takes back a step you
  switched by mistake.

**Swing** makes every second step a little late, for the groove of a
shuffle: from a touch (55 %) to heavy (75 %), 66 % being the triplet feel;
hits played live with **● Rec** go on the swung steps too. **Swing of a
sound** gives one sound its own swing (pick the sound, then its swing): the
hi-hat shuffles while the kick stays straight. **Like the sampler** gives it
back the sampler's.

The sounds of the steps leave a little ahead of the beat (as long as the
app's sound output takes to play them, about 30 ms), so they land on it; the
light runs exactly on the beat.

### Accents

Press **Accent** (next to **● Rec**): while it is down, a pad you press accents
its step instead of switching it off. An accented step plays at full volume and,
once a pattern has an accent, its other steps play a little softer (70 %), so
the accent stands out without getting louder than the sound itself. On the
board an accented step has a bigger dot. Press the pad again with **Accent**
down to take the accent off (the step stays on). Each pattern keeps its own
accents.

### Mute a sound live

**Sounds** under **Patterns** shows a chip per sound of the sampler, with its
name. Click one to mute that sound: it stops playing at once, its chip reads
**(muted)** and its steps stay on the board, faded and dashed (on your
controller, its pads go dark). Click it again to bring it back, steps and all.
Great for a drop: take the kick away for a few bars, then slam it back.

From your controller: pick a matrix of buttons in **Mute sounds with** (on the
CMD LC-1, the eight number buttons). Its first button mutes or brings back the
first sound, the second the second one, and so on; each button stays lit while
its sound plays.

### Roll: repeat a few steps live

While the sampler plays, hold **Roll** (next to **Accent**): from the step
playing, **Roll length** of steps (half a beat, a beat or two) repeat over
and over, a stutter like your DJ software's loop roll, with the light on the
pads showing it. The time keeps going underneath: let go and the sampler lands
exactly where it would have been, still on the beat. The button reads
**Rolling…** while you hold it.

From your controller: pick a button in **Roll with**; hold it to roll, let go
to come back.

### Patterns: variations live

A sampler keeps four patterns of steps. **Patterns** under **Sampler** shows
them: **1 2 3 4**, the one playing ticked. An empty one reads **+**: click it
and it starts as a copy of the pattern playing, so you only change a few steps
for a variation (a fill, a break). Click a pattern to play it: while the sampler
plays, it waits for the end of the pass (its button reads **…**) so the switch
stays in time; stopped, it plays at once.

From your controller: pick a button in **Next pattern with**. Each press moves
to the next pattern that has steps (never to an empty one, which would play a
silent pass), from the next pass.

**Song** chains the patterns: **+ 1** … **+ 4** add a pass of that pattern at
the end (up to 16, shown as 1 → 1 → 2 → 3), **Remove the last** takes one
out. With **Play the song** on, the sampler plays one pass of each, in that
order, then starts the song again; the screen shows **SONG 2/4** and the
song's line puts the pass playing in brackets (1 → [1] → 2). Off, the
pattern you pick plays on, as before. From your controller: pick a button in
**Song with**; each press switches the song on or off, and the button stays lit
while the song plays.

### Make a loop live

Click **● Rec** next to **Play**: the sampler starts, and now you play the
pads in time instead of switching them. Each hit sounds at once and goes on
the step nearest to the beat; any pad of a row or column plays its sound, so
you can play a whole lane from one pad. Every pass adds to the loop, and a
hit just before a step is not played a second time when the light gets
there. Click **● Rec** again to go back to switching steps on and off;
**Undo** takes back the last hits one by one.

### Loop what plays

Under a sampler's settings, **Loop what plays** records the sound itself:
everything your pads and samplers play, for a few bars, then plays it again
and again. It is an audio looper, so a loop can hold a filter sweep, a pad
held down or a roll you could not put on steps.

1. **Record a loop**. When a sampler runs or the MIDI Clock has a master,
   recording starts on the next bar; otherwise at once. It lasts the
   **Loop length** (one run of the sampler, or 1, 2, 4 or 8 bars) at the
   tempo of that moment, then the loop starts playing by itself.
2. **Add a layer**: what you play over the loop for one turn goes on top.
   **End the layer** keeps what it got so far.
3. **Undo the last layer** takes it away, **Stop the loop** / **Play the loop**
   stop it and bring it back, **Clear the loop** forgets it.

A sentence under the buttons says where the looper is (waiting for the bar,
recording, playing with N layers). **Loop with** gives it a button of your
controller, one button for everything: it records when there is no loop,
adds a layer while the loop plays, ends the layer, and plays a stopped loop
again. The On air lamp's **♪ Stop** stops the loop too (it is kept).

That button lights up to show where the looper is, with the colours you gave
it (**Colour at rest**, **Colour when pressed**), on the controller and on its
emulator:

| Looper | Button |
|---|---|
| No loop | Off |
| Waiting for the bar | Colour when pressed, blinking fast |
| Recording | Colour when pressed |
| Playing | Colour at rest |
| Adding a layer | The two colours in turn |
| Stopped | Colour at rest, blinking slowly |

Give it two different colours to tell recording from playing. It lights
only on a controller whose lights the app knows (recorded LED data).

**Save as a sample** keeps the loop: it is written as a WAV file in your
workspace (`Sounds/Loops`, named with its tempo and length, such as
*Loop 124 bpm 2 bars 2027-01-01 14-05-09*) and added to **Music › Samples**
at once, as a loop at that tempo. **Choose a sample…** on a pad, or a drag
from the Samples page, then puts it on a pad like any other sample.

The loop plays on the pad sounds' output; until you save it, it is for the
moment.

While a sampler plays or the MIDI Clock has a master (Link, your taps…),
the loop stays in time with that clock. A loop that drifts a little from it
is put back in place where it starts again, so nothing jumps mid-loop; far
off (the tempo jumped, or you pressed **Play the loop** after stopping it),
it goes back to its place at once. A loop recorded with no clock takes the
clock's bar as its start when one comes.

When the clock's tempo changes, the loop follows it: it plays faster or
slower by as much (from half to double speed), so it stays on the beat.
**When the tempo changes** chooses what its pitch does:

- **Keep its pitch** (the default): the loop is stretched, its note stays
  where it was, like the key lock of your DJ software.
- **Like a record: its pitch moves too**: faster sounds higher, as with a
  turntable's pitch fader.

The line under the looper says so ("Made at 120 BPM, it follows 126.0 BPM:
+5 % speed, same pitch"). A layer added meanwhile lands in the loop's own
time. Back at the tempo it was made at, it plays exactly as recorded. The
app remembers your choice.

## Zoom and full screen

Above the board: **−** and **+** zoom out and in (or Ctrl + mouse wheel, a
pinch on a trackpad), **Fit** shows the whole board, **1:1** the actual size.

**Full screen** puts the board alone on the whole screen, for a live: the
MIDI inputs open, and each control you touch on your controller lights up on
the board. **Leave full screen** or Esc brings it back into the page. The
settings of the selected control stay in a narrow column on the right, so
the board gets the room. Need more room for the settings? Drag the line
between the board and the column (⋮) to the left: the column widens and the
buttons above the board go on two lines. The app keeps that width for the next
time. The column never gets narrower than readable; when its settings are
taller than the window, it scrolls on its own.

## Dress it like a machine

**Look** (next to the zoom) dresses the controller you drew. **Usual board** keeps
it as it always was. **Machines: like hardware** gives each matrix a metal
faceplate with screws and each control a key lit from above. Your own looks
(see [Live tools that look like machines](looks.md#live-tools-that-look-like-machines))
and the library of looks inspired by DJ gear (club black, battle black, white
club mixer, rotary silver…) are in the same list; **Library…** next to it
shows them all as pictures, a click dresses the controller. A matrix's colour tints its faceplate. The look is kept
with the controller, in full screen and in Mix Together too: when you share it
there, your own look travels with it, so the other DJs see your colours (and
can keep the look).

## Use your real controller

With the Designer on screen, your controller drives it:

- **Touch a control** on the controller: the control of the surface that
  sends that message lights up and gets selected, ready to set.
- **Learn from the controller** (in the settings of the selected control):
  the button reads **Listening… press a control**. Press or turn the real
  control: the surface control lights up, now sends its message, and its
  **Message**, **Number** and **Channel** stand out for a moment. Learn takes
  one press only; click it again for another control.
- **Add each control I touch** (under the surface): every control you press
  or turn that isn't on the surface yet is added on the next free cell, a pad
  for a note, a knob for a control change. Change its **Type** afterwards
  (pad, button, knob, encoder, fader): it keeps its message.

The MIDI inputs open the first time you use Learn or tick the box. If none
is open, the line under the surface says so: plug in the controller and try
again. A message no control sends is named there too.

## Start from my live set

Played a set while [recording it](live-monitor.md#record-a-whole-live-set)? Click **From my live set**
at the top, pick the set (the latest ones are listed by date), then the
machine (DDJ-XP2, XDJ-XZ, …). A new surface opens with the controls you
really used: what you pressed on the top rows, what you turned or slid
after, most used first, as many as the grid holds. Each control keeps the
exact message your machine sent, and its corner shows how many times you
used it (**×59**).

![A surface made from a live set on an XDJ-XZ](../../images/layout/surface-from-live.png)

No function is set: the recording says what you touched, not what Serato
did with it. Give each control its function, starting with the busiest.

## Where it is kept

Every change is saved at once, one file per surface, in the **Controllers**
folder of your [workspace](workspace.md) (`<name>.surface.json`). Controller
profiles in the same folder are not affected.

## Start from a Serato mapping

Click **From a Serato mapping…** and pick a Serato MIDI mapping file (Serato
keeps them in `Music/_Serato_/MIDI/Xml`). A new surface opens with one
control per message of the file (its nine or ten copies count once), each
with its functions per deck. The file is only read, from a copy: nothing in
it changes. Change what you like, then **Export for Serato…** writes a new
file.

Not read yet, and listed when you open the file: bindings inside a layer
(`<case>`, such as SHIFT), a second function on the same deck, and pitch
bends.

## Export for Serato

Click **Export for Serato…**, choose where to save the file (the **Exports**
folder of your workspace is offered; nothing is written into Serato's own
folders), and a report lists every control: **Exported** with its function
and deck, or **Left out** with the reason.

Every binding is copied from a real Serato file: your own MIDI Learn in
Serato DJ Pro 5.1 (Play, Sync, hot cues) and a real Serato 4.0 mapping
(loops, loop rolls), plus a knob learned in Serato DJ Pro 5.2: the first
knob of the first effect (**Effect level 1 slot parameter 1**), written exactly
as Serato learned it, whatever the deck. Only those functions can be exported
today. Also left out, for now:

- other functions on knobs, encoders and faders: their real bindings are
  notes; and the effect knob on a button, since Serato binds it to a knob;
- a second deck on the same control: the first deck set is kept.

**SHIFT layer**: give one button the function **Modifier 1**: in Serato it
becomes SHIFT, and every function you set on the **SHIFT** layer works while
it is held. This was played in Serato DJ Pro 5.2 on a DDJ-XP2 (one pad held
as SHIFT turned another pad's hot cue into Play). Without a Modifier 1 button
the SHIFT layer is left out, and the report says how to fix it.

Each control is written nine times, as Serato DJ Pro 5.1 saves its own
files. An exported file was loaded in Serato 5.1 and drove it (hot cues,
Play/Pause, Sync). Still, check each control once in Serato before playing live
with it.

## Cheat sheet

Click **Cheat sheet**: a page of the surface opens in your browser, one
grid per layer (Normal, then with SHIFT held), each control with its name
and its function on each deck, on the colour you gave it. Pads with a
sound or a colour when pressed show them too (`♪ air horn · Once`, a dot of
the pressed colour), with what a press does. Print it and keep it next to
the controller. It is saved in the **Exports** folder of your
workspace.

The line under the surface also says how many functions can't go to
Serato yet; **Export for Serato…** lists them with the reason.

## What comes next

Play a surface with other DJs from two places: **This surface → Play it
with other DJs** opens [Mix Together](remote-mix.md#a-shared-controller)
with it picked for the **Shared controller**. Planned next: a Mixxx
mapping.

## Related

- [Studio](atelier.md)
- [Controller Emulator](controller-emulator.md)
- [Cheat sheet](cheat-sheet.md)
