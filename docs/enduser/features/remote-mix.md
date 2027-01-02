# 🌍 Mix together from two places

> Two DJs, two homes, two DJ programs (say Serato on a Mac and Traktor Pro 4
> on Windows), one shared tempo. The **Mix Together** tab tests the line
> between you, then keeps your two Ableton Link sessions on one tempo and
> one beat: one DJ leads, the other follows, and you hand the lead over.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Mix together

## Table of Contents

- [The idea](#the-idea)
- [Phase 0 checklist](#phase-0-checklist)
- [The connection test](#the-connection-test)
- [Reading the lights](#reading-the-lights)
- [One tempo for two homes](#one-tempo-for-two-homes)
- [Without Link: the app listens for your beat](#without-link-the-app-listens-for-your-beat)
- [Hear each other on the grid](#hear-each-other-on-the-grid)
- [The console](#the-console)
- [Signals between DJs](#signals-between-djs)
- [Talkback](#talkback)
- [The shared tracklist](#the-shared-tracklist)
- [A shared controller](#a-shared-controller)
- [What travels](#what-travels)
- [Related](#related)

## The idea

Serato DJ Pro and Traktor Pro both speak **Ableton Link**: same tempo, same
beat. Link is made for one local network, though, and sound over the
internet always arrives late (30 to 120 ms between two cities). The plan:

1. carry Link between the two homes (phase 0 tries a VPN; phase 1, the
   bridge in **Mix Together**, works without one carrying Link);
2. delay the other DJ's sound by exactly one bar minus the line's latency,
   so it lands on your grid (phase 2), with a shared mixer driven from your
   controllers (phase 3), compressed with Opus (phase 4), with an EQ and
   a filter per DJ (phase 5);
3. later: back-to-back signals, a shared tracklist, more than two DJs.

**The plan as a page to share** (in French, with the phase 0 checklist to
tick on both sides, the lights and what's ready):
[Mixer ensemble à 500 km](https://claude.ai/artifact/TbJpiDdRP2T56wZKjzAhSC).
It is private: the maintainer shares it with the other DJ from its Share
menu.

## Phase 0 checklist

Do it together, on the phone, each with a cable (not Wi-Fi) to the box.

**1. One private network for the two of you — ZeroTier**

- Both install ZeroTier One (macOS and Windows).
- One of you creates a network on the ZeroTier website and reads out its
  16-character network ID; the other joins it from the ZeroTier menu.
- The creator authorises both computers on the website. Each now has a
  ZeroTier address (often `10.…` or `172.…`). On Windows, answer **private
  network** if asked.
- ZeroTier carries the multicast Link relies on (Tailscale doesn't), which is
  why it is the one to try.
- The Mix Together tab lists your addresses with what each reaches: the
  ZeroTier one first (*private network you share: works from anywhere*), your
  home one last (*home network only*: 192.168.…, it only works for a DJ on the
  same network). **Copy my address** copies the first, and warns you when you
  only have a home address.

**2. Link on, both sides**

- **Serato DJ Pro (Mac)**: in **SETUP → DJ Preferences**, turn Sync on
  (Simple or Smart) and **Snap to Beatgrid**, then click **Link** at the top
  left. The deck's SYNC button becomes LINK. On macOS 15 and later, allow
  Serato on the local network (System Settings → Privacy & Security → Local
  Network).
- **Traktor Pro 4 (Windows)**: click **LINK** in the Global Section (shown
  from **Preferences → Global Settings** if it's hidden) and choose
  **BeatSync** in **Preferences → Transport → Sync Mode**. If the downbeat
  lands wrong, map **Reset Downbeat** (Controller Manager → Add In… → Master
  Clock → Ableton Link). Allow Traktor through the Windows firewall on
  private networks.
- Load a track with a beatgrid on each side and change the tempo on one: the
  other should follow. Write down whether it does.

**3. The connection test (this app, both sides)**

- Both open the **Mix Together** tab (also **Tools → Mix Together…**) — see below.
- Run it 10 minutes with Link on and a deck playing on each side.

**4. Sound, with an existing tool — SonoBus**

- Both install SonoBus (free, macOS and Windows) and join the same group
  name with a password.
- Its input must hear your master: a sound-card input fed by your mixer's
  record or booth output, or a virtual device (BlackHole on Mac, VB-Cable on
  Windows) chosen as your DJ program's output in its audio settings.
- Play the same kick-only loop on both sides, synced by Link: how far apart
  do the two kicks sound? That gap is what phase 2's one-bar delay will fix.

**Green light for phase 1** when Link follows across, the round trip stays
under 150 ms and the jitter under 20 ms. Send each other the reports either
way: a red result tells what to fix first.

## The connection test

**No partner yet? Try alone.** **Try alone** starts a pretend second DJ,
"Demo DJ", on this computer; nothing leaves it. It is connected at once,
follows your tempo, plays your own sound back a bar late (as a real
partner's sound would land), repeats what you say on the talkback and
answers your signals: everything in the tab works, so you can find your
way before the real session.

A banner at the top of the tab always shows the next step, out of four
(connect, Link, sound, mix), with the button that does it: **Start**, **Copy my
address** for the host, **Start the sound** once your tempos are together.

The tab remembers your choices for next time: your role, DJ name, the
host's address, the port, your sound cards and quality (kept in your
workspace, `mix-together-settings.json`). A sound card that isn't plugged in
any more is simply not chosen.

In the **Mix Together** tab (also **Tools → Mix Together…**), on both computers:

| Step | Host | The other DJ |
|---|---|---|
| 1 | Tick **I host** | Tick **I join** |
| 2 | Read out one of **Your addresses** (the ZeroTier one) | Type it in **Host's address** |
| 3 | **Start the test** | **Start the test** |

The step card at the top shows the one thing to do next; while it offers
**Start**, that is the button to click (**Start the test** comes back as
**Stop** once the test runs).

Both sides keep the same **Port** (47800; Expert mode shows it, to change it
on both). The
first time, Windows and macOS may ask whether DJ MIDI Studio may use the
network: allow it on private networks. Leave **Measure Ableton Link too**
ticked so the test also compares your two Link beats.

**Save the report** writes `remote-mix-test-<date>.md` in your workspace's
`Logs` folder: round trip (min / median / 95 %), jitter, losses, clock
offset spread, both Link tempos, the phase gap between your beats and how it
drifts per minute.

## Reading the lights

- **Network** — round trip and lost packets. Green under 150 ms and 1 %,
  orange under 250 ms and 5 %.
- **Stability** — jitter, how much the round trip moves from one ping to
  the next. Green under 20 ms, orange under 40 ms. This matters most: a steady
  delay can be hidden behind a bar, a moving one can't.
- **Tempo and phase** — with Link on both sides: **green** when both run the
  same tempo with beats less than 5 ms apart (Link reaches across); **red**
  with two different tempos (two separate Link sessions: the VPN doesn't
  carry it, phase 1's bridge will). Grey until Link runs on both sides.

## One tempo for two homes

Once the lights answer and Link is on in both DJ programs, a panel appears
under them:

- **Keep our tempos together** (ticked): the DJ who leads sets tempo and
  beat; on the other side the app moves its own Link session onto them, and
  Serato or Traktor follow it like any Link app. The host leads first.
- **Take the lead**: your tempo and beat lead from now on and the other
  side follows — the hand-over of a back-to-back. Change the tempo only on
  the side that leads; the follower's changes are put back.
- **Bar 2 · beat 3 — next phrase in 7**: both windows show the same count
  (phrases of 4 bars of 4 beats), handy to start a track together on the
  first beat of a phrase.

The follower corrects its beat only when it is 3 ms or more off, at most
every two seconds, using the steadiest round trips of the last few seconds,
so a jittery line doesn't make the beat wobble. The **Tempo and phase**
light shows what's left of the gap.

This bridge carries tempo and beat only; the sound comes next.

## Without Link: the app listens for your beat

Set **Beat from** to *Listening to my sound (no Link)* before you start:
the app then finds your tempo and beats in the sound you send (**Send my
sound from**), whatever your DJ software, with Link off. Start the sound and
play a track with a clear kick; after a few seconds the panel reads *Your
beat, heard: 124.0 BPM*.

- The other DJ's sound lands on **your beats**, whole bars late, as with
  Link. Which beat is "one" of the bar isn't known by ear: line up the
  bars by ear, as you would on a single mixer.
- The app can't move your tempo: match the other DJ's BPM with your pitch
  fader. The **Tempo and phase** light shows both tempos and how far apart
  the beats are (within one beat).
- Tried on real tracks against their Serato beatgrids: the tempo was right
  on house (124.0) and drum & bass (176.2); a dancehall track with a
  3-3-2 kick was read at 140 instead of 105. The beat holds steady
  (±5 ms) with a constant offset of a few tens of milliseconds that
  depends on the track: correct it with **Fine-tune** if needed.

Each side chooses its own source: one DJ on Link and the other listening
works too.

**My DJ software's MIDI Clock (Traktor)** is a third source, more precise
than listening: in Traktor, `Preferences → MIDI Clock → Send MIDI Clock` to a
MIDI port this computer can read (on a Mac, an IAC bus), pick that port in
**Clock from**, and press Play in Traktor's Master Clock. The app reads the
24 ticks per beat (polled every 2 ms and smoothed over the last four beats):
the tempo and the beats, without Link and without listening. As with
listening, the bar's first beat isn't sent, and the app can't move
Traktor's tempo. Serato sends no MIDI Clock.

## Hear each other on the grid

Under the tempo panel, **Hear each other on the grid** sends your master to
the other DJ and plays theirs:

| Setting | What to pick |
|---|---|
| **Send my sound from** | The input that hears your master: a sound-card input fed by your mixer's record or booth output, or a virtual device your DJ software plays into |
| **Play their sound on** | Your speakers or headphones |
| **Program mix to** | Optional: an output for a recorder or a stream (a virtual device such as BlackHole or VB-Cable, read by OBS) |
| **Quality** | **Compressed, Opus** (about 0.25 Mb/s each way, the default), **Full, 48 kHz** (about 1.5 Mb/s, uncompressed) or **Light, 24 kHz** (about 0.8 Mb/s) |
| **Fine-tune** | Moves their sound a few ms earlier (−) or later (+) if it still sounds off the beat |

Then **Start the sound**, on both sides.

**How it lands on your grid.** Every 5 ms packet carries the sender's Link
beat. The receiver plays it when its own Link beat is one bar further on.
With the two Link sessions on one beat (above), the other DJ is heard exactly
one bar late, whatever the latency of the line, as long as it stays under a
bar (about 1.9 s at 124 BPM). You hear their mix one bar after they play it,
on your grid; they hear yours the same way.

**The mixer.** Volume for you and for them, a level meter each, and a
crossfader. The volume of **Them** sets what you hear; the **Program mix**
is you and them through the crossfader. **Gaps** in the status line count
the sound that didn't arrive in time (played as silence): above a few %,
try **Light** or a cable instead of Wi-Fi.

**Your controller on the mixer.** Press **Learn** next to **Me**, **Them**
or **Crossfader**, then move a fader or knob on your controller: it drives
that mixer control from then on (the button shows it, for example
`ch7 CC 31`). Faders and knobs only (Control Change or pitch bend), never a
pad. **✕** forgets it. The EQ and filter knobs below learn the same way. The assignments are kept in your workspace, and the
mixer only listens: your DJ software still gets every move. Pick a control
your DJ software doesn't use, or one you're happy to move in both places.

**Compression.** **Compressed, Opus** sends your master at 128 kb/s with
5 ms frames: it sounds like the original for a DJ mix and fits almost any
upload. Both of you need this version (v0.48.253 or later): older versions
don't understand the new sound packets. Pick **Full, 48 kHz** for a
local network or a recording where every bit counts.

**EQ and filter.** Under the mixer, each of you has the knobs of a club
mixer channel: **Low**, **Mid** and **High** (full cut to the left, +6 dB to
the right, flat at noon) and a **Filter** (low-pass to the left, high-pass to
the right, off at noon). The other DJ's knobs shape what you hear and the
program mix; yours shape the program mix (your room hears your own mixer as
usual). **Flat** puts a channel back to noon. Every knob has its own
**Learn**, like the faders: your controller's EQ knobs send 64 at their
centre detent, which is noon here too.

**The tab.** Connecting sits on the left (role, addresses, lights, tempo),
**the mixer** at the centre (one channel strip each, crossfader underneath)
and the sound settings on the right once you're connected. On a small
window the three columns stack.

**One mixer for both of you.** Once connected, the mixer is shared: every
move of a volume, an EQ knob, the filter or the crossfader shows up on the
other DJ's screen and in their sound, about as fast as the line (only the
settings travel; each computer already has both sounds). Your own channel
is **Me** on your screen and carries your name on theirs; the crossfader sends each strip's
side (A left, B right). If you both move the same control, the last
gesture wins, and the line under the mixer says what the other DJ just
moved. A controller assigned with **Learn** waits until you bring it to
where the other DJ left the control before it takes over, so the sound
never jumps.

**The control room (régie).** One computer makes the official mix: the
host, until the other DJ presses **Make this computer the control room**.
Only the control room sends the program mix to **Program mix to** and can
**Record the mix**: a WAV file (48 kHz, stereo) in your workspace's
`Exports` folder, written as you play. The line above the mixer says where
the official mix is made, so you never end up with two different
recordings. Both of you still hear each other and move the same mixer.
Tick **One track per DJ too** before recording to also get each DJ's own
sound, before their EQ and fader, in its own WAV next to the mix
(`…-dj2-Alex.wav`), all on the same timeline: line them up in any audio
editor to re-edit the set.

**Listen without decks.** A third computer (a friend, the next DJ, a laptop
feeding a stream) ticks **I listen**, types the control room's address and
presses **Listen**: it hears the official mix, Opus-compressed (about
0.25 Mb/s per listener), after a short 300 ms buffer. Up to 16 listeners;
the control room shows how many are listening. The control room needs one
more port open: 47802 (UDP) by default. If the other DJ becomes the control
room, listeners type that DJ's address instead.

**More than two DJs.** Up to four DJs mix together, in a star around the
host: everyone else joins the host's address. The host passes each DJ's
sound and mixer moves on to the others (its upload grows with each DJ:
about 0.25 Mb/s per stream with Opus), and keeps the lead of the tempo. The
mixer gets one strip per DJ, named after **Your DJ name**, in the same
order on every computer. Each strip has a crossfader side, as on a club
mixer: **A** (left), **B** (right) or **Thru** (not crossfaded); the host
starts on A, the first guest on B, the others on Thru. Each DJ needs their
own address on the private network (ZeroTier gives one to each).

**Cue and Mute.** Each strip has **Cue**: you hear that DJ in your
headphones, before their fader, to check them before bringing them in; only
you hear it, never the mix. Choose the output in **Headphones (cue,
talkback)** (the talkback goes there too). The host also has **Mute** on
every strip: it cuts that DJ out of the set for everyone.

## The console

![The Mix Together tab trying alone: connected to the Demo DJ, the console in the middle, a signal from the Demo DJ](../../images/layout/mix-together.png)

The mixer is a console every DJ sees and moves, as on a club mixer:

- each strip: **Gain** (-12 to +12 dB, 0 dB at noon), High / Mid / Low,
  Filter, **Cue**, **Mute** (host), its fader and an LED meter (green, amber,
  red, with a peak that holds);
- the master section: **Master** level and its LED meter, a **Delay** that
  echoes on the beat at the session's tempo (1/2, 3/4, 1 or 2 beats) and a
  **Reverb**, both on the official mix (its recording and listeners too, never
  your monitor); then your headphones: **Cue / mix** (the cue to the left,
  the room's sound to the right) and **Phones** level;
- **Use my controller**: press it, click any knob or fader (the click only picks
  it), then move a control of your controller; it stays on for the next one.
  Buttons too: click **Cue**, **Mute** or a strip's crossfader side, or the
  delay's time, then press a pad of your controller: each press toggles it
  (Cue, Mute) or steps it (A → Thru → B, the next delay time). The press that
  teaches the pad doesn't press the button.
- With several controllers plugged in (say an XDJ-XZ and a DDJ-XP2), each
  assignment remembers which controller it came from, so the same knob
  message on both never gets mixed up.
- **My mapping…** lists every console control your controller drives and
  the control that drives it; **Forget** one there (the knobs and buttons
  taught in MIDI mode have no Learn button of their own).
- **Export my mapping…** saves which controls of your controller drive the
  console; the other DJ, or you on another computer, **Import a mapping…**.

The control room can also record in **FLAC** (lossless and smaller) or in
**MP3 320 kb/s** (what mix sites ask for) instead of WAV; the tracks per DJ
follow the same format.

## Signals between DJs

In a club a B2B is a glance and a nod. From two places, once connected, the
**Signals** box under the tempo panel sends one instead: **I'm starting the
next track**, **Drop on the next phrase!**, **Your turn**, **Hold on, not
yet**, **Love it!**. It shows big on every other DJ's screen for a few
seconds, with the sender's name; a drop also counts the beats to the next
phrase, on the phrase counter you both see.

You'll be looking at your DJ software, not at this tab: while it is in
front, a signal also shows in a small window at the top of the screen, over
the other apps, for a few seconds (it never takes the focus). Untick **Show
signals over other apps** to keep them in the tab only. Over a DJ program in
macOS full screen (its own Space) it may not show: keep Serato in a window.

Next to each signal, **Learn a pad**, then press a pad of your controller:
that pad sends the signal from now on (✕ forgets it). Only a pad press
binds, so a fader moved by mistake can't. Your DJ software still gets the
pad too: pick one it doesn't use. The pads are kept in your workspace
(`mix-together-signals.json`).

## Talkback

To talk to the other DJs without a phone: under the sound settings, pick
your microphone in **Talk with** before **Start the sound**, then hold
**Hold to talk** (or a pad: **Learn a pad**, then hold it). Your voice goes
straight to the other DJs' headphones, without waiting a bar like the music,
and never into the official mix, its recording or what listeners hear. When
someone talks, the box says who.

## The shared tracklist

Once connected, the **Tracklist** box (right of the mixer) lists every DJ's
tracks, with the time and who played it, the same on every computer. Each
computer reads its own DJ software's history, Serato's or Traktor's, in the
usual folder under your Music folder, or the one you pick with **Choose the
history folder…**. It only reads it, and only the tracks played since the
session started; nothing is ever written there.

If your DJ software doesn't write its history during the set, or you play
from somewhere else, type the track (`Artist – Title`) and **Add**. At the
end, **Copy the tracklist** (for a post or a description) or **Save the
tracklist** (a text file in your Exports folder). The list stays on screen
after you stop.

Select a row and **Find this track** to look it up on Beatport, Bandcamp,
Discogs or YouTube: it opens that site's search in your browser, with the
artist and title, only when you click.

Listeners see it too: the control room sends the whole tracklist, with
each DJ's name, to everyone who ticked **I listen**.

## A shared controller

Once connected, **Shared controller** shows a controller you drew in the
[Designer](surface-designer.md), the same for every DJ.

1. One of you picks a surface and clicks **Share with the others**: every
   DJ gets the board (a later share replaces it). In the Designer, **This
   surface → Play it with other DJs** comes here with that surface picked;
   with no surface yet, **Open the Designer** takes you there.
2. Each DJ picks, in **Send to:**, the MIDI port their DJ software listens
   to (an IAC bus on a Mac), with a mapping of that surface loaded (Export
   for Serato in the Designer makes one).
3. Click a button or drag a knob or fader on the board, or play the same
   control on your own controller: it lights up for everyone, and each
   computer sends the control's MIDI message to its own DJ software. Press
   Play on deck 1 and deck 1 starts at every DJ's place: **in sync**.

The board wears the skin it has in the Designer
([Dress it like a machine](surface-designer.md#dress-it-like-a-machine)).
When it is one of your own looks, its colours travel with it: the others see
your controller exactly as you do. **Keep the look …** then appears at their
place, to add it to their own looks in one click.

**Play the others' moves here** off: the others' moves only light up on your
board, your DJ software gets your own moves only. A button sends its press
and its release, so a held SHIFT stays held everywhere; knobs and faders
send their position (0 to 127). **Full screen** shows the board alone, Esc
leaves.

![The shared controller: a surface from the Designer shared with the other DJs, ready to play](../../images/layout/mix-together-shared-controller.png)

## What travels

Only this window's own packets, between your two computers: on the port you
chose, clock readings and, with Link, tempo, beat, the number of Link apps
and who leads, the mixer's moves, the signals, the tracklist (titles and artists only), the shared controller's layout and moves; once you start the sound, on the next port (47801 by
default), your master as you chose it; and from the control room, on the
port after (47802), the official mix to the listeners who asked for it. No
tracks, no files. Nothing is sent to anyone else.

## Related

- [MIDI routing and clock](midi-routing-and-clock.md)
- [MIDI latency test](midi-latency.md)
- [Live Monitor](live-monitor.md)
