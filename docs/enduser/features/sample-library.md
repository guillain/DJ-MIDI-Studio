# 🥁 Sample Library

> Keep the short sounds you play on pads apart from your tracks: find them by
> type, tag or key, correct what the app guessed, listen, then drag them onto a pad.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Sample Library

## Table of Contents

- [What it does](#what-it-does)
- [Add your samples](#add-your-samples)
- [How a sample is sorted](#how-a-sample-is-sorted)
- [Find a sample](#find-a-sample)
- [Set how a sample plays](#set-how-a-sample-plays)
- [Play only part of a sample](#play-only-part-of-a-sample)
- [Listen](#listen)
- [Use a sample on a pad](#use-a-sample-on-a-pad)
- [Safety: what is never touched](#safety-what-is-never-touched)
- [Related](#related)

## What it does

Samples are not tracks: they are short, usually played without stems, as a punch
(once) or as a loop over a few beats. They get their own page in the `Music`
tab, `Samples`, next to `Tracks`, with their own folders, filters and settings, so
they never mix with your tracks (no set statistics, no track playlists).

![Samples: folders, filters, the table and the selected sample](../../images/layout/samples.png)

## Add your samples

1. Open `Music` › `Samples`.
2. `Add folder…` and pick a folder: a pack, or the folder that holds all your packs.
   It is scanned straight away, the files read in the background: a bar shows how far it is
   (*Scanning Pack… 40 / 100 files*) and the window stays usable, even on a slow drive or
   with iCloud files not downloaded yet. `Stop` keeps what is read; `Scan` reads the rest.
3. `Scan` later reads the folders again: new files are added, changed ones refreshed.
   A file that disappears is greyed out as *missing* instead of being forgotten, with
   everything you noted on it.

`Remove folder` forgets a folder and your notes on its samples. The files stay where they are.
MP3, WAV, AIFF, FLAC, M4A, OGG and AAC files are indexed. Each sub-folder of a folder is a **pack**.

## How a sample is sorted

The app reads each file's header (its length, and a tempo or key tag if there is one)
and guesses, from the file name and its folders:

- the **type**: kick, snare, clap, hat, cymbal, tom, percussion, drums, bass, synth, vocal,
  ambience, effect, or other. The first word of the name that names a type wins
  (`Vocal Stab` is a vocal), then the folders (`Snares/Take 3`). Common French and German names are
  understood too (`Caisse claire`, `Basse`, `Gesang`, `Boucle`, `Schleife`), accents or not;
- the **shape**: a **loop** when the name or folder says loop, or when the sample has a tempo
  and lasts more than a second and a half; otherwise a **one-shot**;
- a **tempo** and a **key** written in the name with their unit: `Dub Loop 140 bpm`, `Pad Cm`.
  A bare letter is never read as a key;
- the loop's **length in beats** (1, 2, 4, 8 or 16) when it is a clean count at its tempo.

Every guess can be corrected in **Selected sample**. A type, shape, tempo or key you
corrected is kept when you scan again; the rest follows the file.

## Find a sample

Above the table: a search box and filters for the **type**, the **shape**, the **pack**, a **tag**,
**Favourites**, and **Goes with key…** (type `Am` or `8A`: you get that key, its relative and
its two neighbours on the Camelot wheel). Click a column title to sort.

In **Selected sample**, tick **Favourite** and type your own **Tags** (`reggae, dub, tek`).
They are kept by this app only.

## Set how a sample plays

- **Plays as**: *As its shape* (a loop loops, a hit plays once), *One-shot (punch)*,
  *Loop* or *Hold (while pressed)*.
- **Volume**: its level on a pad.

These are the settings a pad takes when you drop the sample on it.

## Play only part of a sample

Under the settings, the waveform shows the sample with two handles. Drag them to keep only the part you want,
for a punch on a short beat or a clean slice of a long sound; or type `Starts at` and `Ends at` in seconds
(`End of file` means to its end). The file is never cut: only what the pad plays changes.

`Loop length` cuts a loop to 1, 2, 4, 8 or 16 beats at its tempo, so it repeats without a gap or a stutter. It needs a
BPM (read from the name or typed in `BPM`), and it is guessed when the loop lasts a clean number of beats. Choosing a
length replaces a typed end, and dragging a handle replaces a length: one or the other decides where it stops. A
loop pad loops over this part only.

## Listen

`Play` plays the selected sample on the output you chose for the pads (Preferences › Sound),
the way a pad would play it; `Stop` stops it. Double-click a row to play it too.

`Shape the sound…` opens the same window as in the Designer (equaliser, filter, pitch, backwards, echo, reverb; hold
`Listen` to hear it): the sample keeps that shape in your library, its name shows what changed (*Kick 01 · EQ*),
and every pad it goes on plays it that way. Your file is never changed.

## Use a sample on a pad

In the [Designer](surface-designer.md), select a pad (or several) and click `Choose a sample…`: a list of your
library opens with a search box, a type filter and `Play` to listen first; `Use on the pad` (or a double-click)
puts the sample on every selected pad. With an empty library, `Open Samples` takes you to the page that adds a
folder. To fill a whole matrix, select it and click `Put samples on its pads…`: pick several samples
(Shift or Ctrl-click, Ctrl-A for all) and they go one per pad along the rows, in the order shown, each as you set it. You can also drag a row from the table onto a pad. The pad takes the sample as
you set it up here: **Plays as**, **Volume** and the part that plays. Several rows dropped on a matrix go one
per pad, each with its own settings. A pad keeps its own copy of those settings. When you change them later in the library, the pad's
sound panel in the Designer shows `Update from the library`: one click brings the new mode, volume, trim and
sound shape over (the pad's own output pair stays; a pad shaped in the Designer keeps its shape while the sample has
none).

## Safety: what is never touched

- Your sample files are only read: the app never writes, renames or moves one.
- Tags, favourites, types and play settings live in this app's own index
  (`library.sqlite3` beside the preferences), never inside an audio file.

## Related

- [Music Library](music-library.md)
- [Designer](surface-designer.md)
