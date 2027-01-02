# 🎚️ Stems

> Split a track into vocals, drums, bass and melody on your Mac, then play the parts on four decks of a
> standalone player (the XDJ-XZ on its own, for example) and bring each one in or out with its fader.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Stems

## Table of Contents

- [What it does](#what-it-does)
- [Split tracks](#split-tracks)
- [Play the parts on a standalone player](#play-the-parts-on-a-standalone-player)
- [Stems Player: play the parts from the Mac](#stems-player-play-the-parts-from-the-mac)
- [What to expect](#what-to-expect)
- [Safety: what is never touched](#safety-what-is-never-touched)
- [Related](#related)

## What it does

A standalone player such as the XDJ-XZ can't split a track into stems by itself: it plays files from a
USB stick. DJ MIDI Studio splits the track beforehand, on your computer, into four files:

| Part | What it holds |
|---|---|
| **Vocals** | the voices |
| **Drums** | kick, snare, hi-hats, percussion |
| **Bass** | the bass line |
| **Melody** | everything else: synths, keys, guitars, strings |

The splitting is done by [Demucs](https://github.com/adefossez/demucs), an open-source model (MIT
licence), on this computer: nothing is sent anywhere.

## Split tracks

1. In **Music → Tracks**, select one or more tracks.
2. Click **Split into stems…** (in **Selected tracks**).
3. Click **Split N track(s)**. Each track takes a while; its row shows the progress, and you can keep
   working meanwhile. **Stop** finishes the track being split and skips the others.

The first time, the separation model is downloaded once (about 80 MB). A track already split is not
split again, unless the track changed since.

The parts go to the **Stems** folder of your workspace (`~/Documents/DJ MIDI Studio/Stems`), one folder
per track, named `<track> (Vocals).wav`, `<track> (Drums).wav` and so on: a deck's browser shows which
part it is. **Show in Finder** opens that folder.

The stems engine (Demucs and PyTorch) is an optional part: from the source on an Apple Silicon Mac,
`uv sync --extra stems` installs it. A copy of the app without it says so in the window and splits nothing.

## Play the parts on a standalone player

1. Select a split track in the window and click **Copy to a drive…**, then pick your USB stick. The
   four parts are copied with a playlist, as [Copy to a drive](music-library.md) does for a playlist.
2. On the player, load each part on its own deck (four parts, four decks).
3. Start them together, then bring a part in or out with its channel fader: pull the Vocals fader down
   for an instrumental, keep only Drums and Bass for a breakdown.

## Stems Player: play the parts from the Mac

**Tools → Stems Player…** (or **Play in the Stems player** in the Split into stems window) plays a split
track's four parts from the Mac, while your other decks play on the player.

- The parts go to the pad sounds' output (**Preferences → Sound**): the Mac's own output, a sound card, or
  the DJ mixer channel chosen there.
- Click **Vocals**, **Drums**, **Bass** or **Melody** to mute the part or bring it back (it fades in 10 ms,
  no click). The keys **1** to **4** do the same; **Space** plays or pauses.
- **Learn** under a part, then press a button of your controller: that button now toggles the part, for
  every track (the app remembers it). The controller's presses reach the player through the Live Monitor,
  which the player starts.
- **Track** picks another split track; the timeline moves in the track.

## What to expect

- The parts are never perfect: a bit of hi-hat can stay in the vocals, a bass line in the melody.
- The four files have the same length and start at the same moment as the track, so started together
  they play in time.
- All four decks are busy with one track while it plays.

## Safety: what is never touched

- Your tracks are only read; the parts are new files in your workspace.
- Nothing is written to your DJ software's library. The USB copy goes to the `DJ MIDI Studio` folder of
  the drive, as Copy to a drive does.

## Related

- [Music Library](music-library.md)
- [Sample Library](sample-library.md)
