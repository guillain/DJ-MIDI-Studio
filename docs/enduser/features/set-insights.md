# 📈 Set insights

> What the tracks of your recorded sets say: the styles, a timeline with its
> gaps and tempos, two sets side by side, every track you ever played, what to
> check after a live, and a one-page report.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Set insights

## Table of Contents

- [What it does](#what-it-does)
- [Open the insights of a set](#open-the-insights-of-a-set)
- [Overview: styles, what to check, the audio file](#overview-styles-what-to-check-the-audio-file)
- [Timeline](#timeline)
- [Tracks and Compare](#tracks-and-compare)
- [Export the report](#export-the-report)
- [Suggest tags](#suggest-tags)
- [My tracks](#my-tracks)
- [Good to know](#good-to-know)

## What it does

A recorded set keeps the tracks you played (the DJ software's history, read
while you play) next to the MIDI. **Set insights** turns them into something
you can read: what style you played, when the mix had holes, how two sets
differ. Nothing is written except the report you choose to export.

Each track's BPM, key and genre come from your
[music library](music-library.md) when it knows the file (scan your folders
there first). Without it, the timeline has no tempo line and the style comes
from the folder the file is in.

## Open the insights of a set

[My sets](set-catalogue.md): select a set, then **Insights…**.

## Overview: styles, what to check, the audio file

![Set insights: the overview of a two-hour set](../../images/layout/set-insights.png)

- **Styles**: the share of the set's playing time for each style. A style is
  the category your library's taxonomy gives the file's genre tag or its
  folder when they match exactly (or by an alias); otherwise the genre tag as
  written, otherwise the name of the folder. It is a guess to suggest tags
  from, not a verdict.
- **To check**, the things worth a look right after a live:
  - what your DJ software sent to the controllers was not recorded;
  - no track was recorded;
  - only the virtual MIDI buses were open when the recording started;
  - a device plugged in during the previous set is not in this one;
  - a device disappeared during the set (cable or hub);
  - more than 2 minutes with no track playing.
- **Audio recording**: the DJ software's own recording (Serato's
  `Music/_Serato_/Recording` folder) that overlaps the set in time, and the
  minute of the set where it starts. Only the file header is read.

## Timeline

One lane per deck, one colour per style, each track drawn from its load to its
end (its length, or the next track loaded on that deck). The stretches where
nothing played for 30 seconds or more are shaded and listed below; the blue
line is the tempo of the tracks your library knows. Point at a track to see
its name, minutes, tempo and style.

## Tracks and Compare

- **Tracks**: every track with its minute, deck, BPM, key and style. A track
  loaded and replaced within 30 seconds on the same deck is not counted: you
  tried it, you didn't play it.
- **Compare**: pick another set (the closest in time first). Length, tracks,
  time per track, average tempo, gaps and main styles side by side, then the
  tracks both sets share. **Compare the controls used** reads both
  recordings in full (a few seconds each, the window stays usable) and lists
  each control of your DJ controllers with how often it was used in each set,
  most used first, and how many were used in only one of them. Instruments and
  MIDI interfaces are left out: their notes are music, not presses.

## Export the report

**Export the report…** writes the set on one page, as a Markdown file you
choose (by default in `Exports`): when, how long, what was plugged in, the
styles, every track with its minute, deck, tempo and style, the gaps, what to
check, the audio file and your note.

## Suggest tags

In [My sets](set-catalogue.md), **Suggest tags** adds the styles that fill at
least 15 % of the set (three at most) to the tags box. Nothing is saved until
you press **Save notes**.

## My tracks

In [My sets](set-catalogue.md), **My tracks…** lists every track played across
your sets: how many times, in how many sets, first and last played.

- Tick **Only the tracks played once** to see what you never played again.
- Select a track to see what you played after it in your past sets, most often
  first: a starting point for the next one.
- Below, **Would also fit after it (BPM and key)** lists the other tracks of
  your sets that would mix after the selected one: BPM within the gap set in
  **Set preparation** ([Music library](music-library.md)) (6 % by default, changeable above the
  list for this window; same, double or half time) and a key that doesn't clash, closest first. Tracks
  whose key is unknown come after the matching ones. BPM and key come from your
  [Music library](music-library.md), so a track appears only once its folder is
  scanned there. What already followed the track is left out of this list.

## Good to know

- Only sets with a tracklist show tracks. A set recorded when the history
  could not be read has none; the Overview says so.
- Everything is read from the small files next to the recording, so a long
  set opens at once.
- Your library index is opened read-only.

## Related

- [My sets](set-catalogue.md): the list of your recorded sets.
- [Live Monitor](live-monitor.md): record and analyse a set.
- [Music Library](music-library.md): where BPM, key and genre come from.
