# 🗂️ My sets

> Every live set you recorded, in one list: find it, give it a title, tags
> and a note, open its analysis.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › My sets

## Table of Contents

- [What it does](#what-it-does)
- [Open the list](#open-the-list)
- [Find a set](#find-a-set)
- [Write about a set](#write-about-a-set)
- [Go further](#go-further)
- [Analyse a set](#analyse-a-set)
- [Good to know](#good-to-know)

## What it does

[Record a live set](live-monitor.md#record-a-whole-live-set) keeps one
recording per session in the `Logs` folder of your workspace, with a few
small files beside it. After a few weeks that is a long list of file names.
**My sets** reads them for you: the date, the length, the tracks played, what
was plugged in, and the title, tags and note you gave each set.

## Open the list

**Tests → My Sets…**

The list shows the newest set first. The line above it counts the sets, the
hours played and the tracks. Pick a set to see its details under the list.

## Find a set

- Type in the search box: a title, a tag, a word of a note, a controller or a
  scene name. Accents and capitals don't matter.
- Pick a tag in the tag list to see only the sets with it.
- A recording under 10 minutes is taken for a **test** (a controller check, a
  port that was only being tried) and hidden. Tick **Show the short test
  recordings too** to see them, or tick **This is a real set, not a test** on
  one to keep it in the list.

## Write about a set

Select a set, fill in **Title**, **Tags** (separated by commas: `dub, tek,
home`) and a note, then **Save notes**. The tags you already used are offered
in the tag list.

Your notes are kept in `Datasets/catalogue.json`. The recordings are never
changed.

## Go further

- **Insights…** opens [Set insights](set-insights.md): styles, timeline,
  tracks, what to check after a live, the audio recording, a comparison with
  another set and a one-page report.
- **Suggest tags** adds the styles that fill the set to the tags box.
- **My tracks…** lists every track played across your sets and what usually
  follows each one.

## Analyse a set

**Analyse this set** opens the [set analysis](live-monitor.md#analyse-a-recorded-set).
There, **Save as a dataset** copies the set with your sync scenes into
`Datasets`; a ✓ in the **Dataset** column says it was done.
**Open the folder** shows the recording in your file manager.

## Good to know

- Only the small `.manifest.json` of each set is read to build the list, so it
  opens quickly even with big recordings.
- A set recorded without its manifest (the app closed in the middle of it)
  shows `—` for the length and the tracks; it can still be analysed.
- The line under the list says whether what your DJ software sent to the
  controllers was recorded too. If not, see
  [Record a whole live set](live-monitor.md#record-a-whole-live-set).

## Related

- [Set insights](set-insights.md): styles, timeline, tracks, report.
- [Live Monitor](live-monitor.md): record and analyse a set.
- [Music Library](music-library.md): the tracks themselves, tags and playlists.
