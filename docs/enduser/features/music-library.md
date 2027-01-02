# 🎵 Music Library

> Get a messy collection mix-ready: scan your folders, fix tags in bulk,
> see every key on the Camelot wheel, sort tracks into genre categories, and
> build harmonic playlists you can export to Serato and Traktor.

📍 [Docs](../../README.md) › [End user](../README.md) › [Features](README.md) › Music Library

## Table of Contents

- [What it does](#what-it-does)
- [Scan your music](#scan-your-music)
- [Relink moved tracks](#relink-moved-tracks)
- [Browse, sort and filter](#browse-sort-and-filter)
- [Listen to a track](#listen-to-a-track)
- [Edit tags](#edit-tags)
- [Cover art](#cover-art)
- [Write tags to many tracks at once](#write-tags-to-many-tracks-at-once)
- [Rename files from their tags](#rename-files-from-their-tags)
- [Estimate missing BPM and keys](#estimate-missing-bpm-and-keys)
- [Find duplicate tracks](#find-duplicate-tracks)
- [Check library health](#check-library-health)
- [Change history](#change-history)
- [Library statistics](#library-statistics)
- [Genre categories](#genre-categories)
- [Playlists](#playlists)
- [Smart playlists](#smart-playlists)
- [Prepare a set](#prepare-a-set)
  - [Mix styles](#mix-styles)
- [Import and export with DJ software](#import-and-export-with-dj-software)
- [Copy a playlist to a drive](#copy-a-playlist-to-a-drive)
- [Repair Serato and Traktor playlists](#repair-serato-and-traktor-playlists)
- [Compare with a Serato crate, Traktor or rekordbox playlist](#compare-with-a-serato-crate-traktor-or-rekordbox-playlist)
- [Play history](#play-history)
- [Safety: what is never touched](#safety-what-is-never-touched)
- [Related](#related)

## What it does

The `Music` tab manages your own tracks, independently of any MIDI
mapping. It is built for large collections (tens of thousands of files)
and stays responsive while it works.

![Music Library: track table and Track panel](../../images/layout/music-library.png)

## Scan your music

1. `Add folder…` and pick one or more music folders.
2. Click `Scan & read tags`. A progress bar runs; the tags are read in the background, so the
   window stays usable even on a slow drive.

Until the first tracks are in, the tab shows only what works: `Add folder…`
and the **History** panel (it reads your DJ software's history). The
filters, the player and the Track, Playlists and Set panels appear with the
tracks.

Later scans only re-read files that changed. A file that disappears, for
example on an unplugged drive, is greyed out as *missing* instead of being
forgotten. MP3, WAV, AIFF, FLAC, M4A, OGG and AAC files are indexed.

The index lives beside the preferences file as `library.sqlite3`; it
records file paths, sizes, dates and a cache of the tags, never the audio.

## Relink moved tracks

When you move or rename folders, the old paths show up as *missing* and the
files appear again under their new paths. `Relink missing…` finds where each
missing track went and lists it with its proposed new path:

- Rows with exactly one file of the **same name and size** are ticked
  already.
- Several possible files, a file with the same name but another size, or a
  differently named file whose title and artist tags match are listed but
  left unticked. Pick the right file in the `Relink to` list and tick it.
- `(not scanned yet)` means the file sits in one of your music folders but
  hasn't been scanned; relinking indexes it.

Click `Relink checked…` and confirm. Playlists that listed the old path now
use the new one, the cached tags follow, and the stale entry disappears.
Only this app's index changes: no audio file and no Serato, Traktor or
Rekordbox library is touched. Relinking can't be undone, so check the list
before confirming.

![Relink missing tracks: two moved files, ticked](../../images/layout/music-library-relink.png)

## Browse, sort and filter

- Click a column header to sort (BPM sorts numerically).
- Type in the search box to search titles, artists, genres, BPM, keys and
  comments.
- Narrow the list with the filters under it. They combine, and the
  `N / M tracks` counter shows how many tracks are left:

| Filter | Shows |
| --- | --- |
| Category | One category, or `Uncategorized` |
| Genre | Tracks with that genre tag (the list holds every genre in your library) |
| Key | Tracks with that key tag, as written in the file |
| Camelot | Tracks in that Camelot key; tick `+ compatible` to add the keys that mix harmonically with it (±1 on the wheel and the relative major/minor) |
| BPM `min` – `max` | Tracks within that range, both ends included; leave a side at `min` / `max` for no limit. Tracks without a BPM are hidden while a BPM limit is set |

`Reset filters` clears the search box and every filter. Filters stay as they
are after a rescan or a tag edit.

![Filters: 170–180 BPM, compatible with 8A](../../images/layout/music-library-filters.png)

The **Camelot** column translates any key notation into the Camelot wheel
used for harmonic mixing: `Am`, `F#m`, Open Key `7m` and `8A` are all
understood. Each key shows as a coloured badge: every number of the wheel
has its own colour, neighbouring numbers (the keys that mix) have
neighbouring colours, and the minor keys (A) are deeper than the major
ones (B) — so a harmonic run reads at a glance.

## Listen to a track

The preview bar under the table plays the selected track, so you can check
a category or a key by ear without opening your DJ software:

- `▶ Play` / `❚❚ Pause` and `■ Stop` (stop rewinds to the start).
- A waveform above the controls shows the track's structure at a glance
  (intro, drop, outro); click or drag it to seek, same as the slider
  below it. It only appears with the optional `analysis` extra installed
  (`uv sync --extra analysis`) — the same one BPM/key estimation uses —
  and is computed once per track, in the background, then remembered.
- Drag the slider to move through the track; the label shows position and
  length.
- While a track plays, selecting another one switches to it straight away —
  handy for auditioning a list with the arrow keys.
- Tick **Start at 30%** to skip the intro.
- **Vol** sets the preview volume; it is remembered for next time.
- With the track list focused, **Space** plays or pauses and **←** / **→**
  jump back or forward 10 seconds.
- Tick **Auto-advance** (off by default, remembered) to play the next track
  in the list when one ends; missing files are skipped.

![Preview bar playing a track](../../images/layout/music-library-preview.png)

Playback stops when you leave the tab or close the app. If your system
can't play audio through Qt, the bar stays greyed out with a tooltip
explaining why; files are only read, never changed.

The bar at the bottom shows what it previews: the cover, the title and
artist, the BPM and the Camelot badge, above the waveform.

## Edit tags

Select a track; the **Track** panel shows its title, artist, album, genre,
BPM, key, comment, rating and energy. Edit any field and click `Write tags`
(or press Enter). Only the changed fields are written to the file.

`Undo` / `Redo` write the previous values back. `Revert` discards edits you
haven't written yet. `Clean noise frames…` lists leftover junk tags (old
ID3v1 comment copies, old player preferences, ReplayGain values…) and
removes them only after you confirm.

## Cover art

The **Track** panel shows the selected track's embedded cover (the front
cover, or any other embedded picture when there is no front cover).

- `Set cover…` embeds a JPEG or PNG image (up to 16 MB) as the track's front
  cover, replacing the previous front cover.
- `Remove cover` removes the front cover.

![Track panel with an embedded front cover, and the Set cover / Remove cover buttons](../../images/layout/music-library-cover.png)

Both are undoable with `Undo` / `Redo`. Only the front-cover picture changes:
other embedded pictures (back cover, artist photo…), every tag and the
Serato/Traktor data stay exactly as they were. Works with MP3, AIFF, FLAC,
OGG and M4A files.

## Write tags to many tracks at once

To give a whole album the same genre, or fix an artist name everywhere:

1. Select the tracks in the table (Shift-click for a range, Cmd/Ctrl-click
   to add tracks).
2. Optionally type the new values in the Track panel.
3. Click `Write tags to selection…`.
4. Tick the tag(s) to write. Each field starts with the Track panel's value,
   and the fields you just edited are already ticked. Unticked tags are left
   as they are in every file; a ticked empty field clears that tag.
5. Click `Write to N track(s)`.

Tracks that already have the value are skipped, the whole batch is a single
`Undo` step, and a file that can't be written is reported at the end
without stopping the others.

A long batch shows a progress window (`Writing tags… 312/850`), and so does
its `Undo`. `Cancel` stops after the current file: the files already written
keep their new tags, and `Undo` restores exactly those. The window stays
open until the table has been refreshed, so the app is ready as soon as it
closes.

![Write tags to selection](../../images/layout/music-library-bulk-tags.png)

## Rename files from their tags

To give badly named files (`Track 01.mp3`, `a8f3c2.mp3`) a readable name:

1. Select the tracks in the table and click `Rename files…`.
2. Type a template, for example `{artist} - {title}`. Fields: `{artist}`,
   `{title}`, `{album}`, `{genre}`, `{bpm}`, `{key}`, `{camelot}` and
   `{filename}` (the current name without its extension). The last template
   you used is remembered.
3. Check the preview: every selected file with its new name and a status.
   - `Rename`: the file will be renamed.
   - `Unchanged`: it already has that name.
   - `Skipped`: a field of the template isn't tagged (e.g. no album).
   - `Conflict`: the new name is already taken -- by a file on disk, a
     track in the library, or another selected track. That file is left as
     it is.
   - `Refused`: the file is missing, outside your music folders, or inside a
     DJ software folder (`_Serato_`, `PIONEER`, `_Traktor`, …).
4. Click `Rename N file(s)`.

![Rename files: the preview for a template using the Camelot key, BPM, artist and title](../../images/layout/music-library-rename.png)

Files are renamed inside their own folder and keep their extension.
Characters a file name can't hold (`/ \ : * ? " < > |`) become `_`. The
whole batch is one `Undo` step, which renames the files back. Playlists of
this app follow the new names.

> ⚠ Serato, Traktor and Rekordbox remember each track by its full path, so
> renamed files show as missing there until you relink them. Their libraries
> are not modified. With `Save an old → new path CSV for relinking` ticked
> (the default), the app asks where to save a CSV of every renamed file's
> old and new path once the renames are done.

## Organize into category folders

For a collection that grew over years without any real folder structure,
`Organize into folders…` moves selected tracks into
`<their own library root>/Family/Name`, following the confirmed category
the table already shows — the filename itself never changes (combine
with `Rename files…` for both at once). Only tracks with a **confirmed**
category move; a fuzzy suggestion is never acted on — confirm it first.

1. Select the tracks and click `Organize into folders…`.
2. Check the preview (files that will move are listed first): a status,
   the file name, its current folder and its target folder
   — `Move`, `Unchanged`, `Skipped` (no confirmed category yet), `Conflict`
   (something's already at the target) or `Refused` (outside the file's
   own library root or inside a DJ software folder); hover a status for its
   reason.
3. Click `Move N file(s)`.

The whole batch is one `Undo` step, which moves the files right back.
Like renaming, Serato, Traktor and Rekordbox will show moved files as
missing until you relink them.

## Estimate missing BPM and keys

Tracks with no BPM or key tag can't be filtered by tempo or matched on the
Camelot wheel. `Analyse BPM/key` listens to them and suggests the values:

1. Scan your folders first, so the tags are known.
2. Click `Analyse BPM/key`. Only tracks missing a BPM or a key are analysed
   (a minute from the middle of each track, listened to in the background,
   so you can keep browsing, filtering and previewing meanwhile), and
   the button turns into `Stop analysis` until it's done. Stopping keeps
   what was found so far.
3. Estimates appear in amber with a `?` in the BPM, Key and Camelot
   columns, and on the Track panel's `Analysis` line. They are **not** in
   your files yet.
4. Select the tracks whose estimates you trust and click
   `Apply analysis suggestions…`. The list is shown before anything is
   written; only empty BPM/key tags are filled, never one you already set.
   The whole batch is one `Undo` step.

**Already analysed in VirtualDJ?** The button first takes the BPM and keys
VirtualDJ found (its `database.xml`, only read, never changed) for the
tracks missing them: instant, and from the whole track. Only the tracks
VirtualDJ never analysed are listened to. They show in amber like any other
estimate, and nothing is written until you apply them.

Key estimates are right most of the time, but heavy bass can fool them:
listen before applying them to a set you care about. A track is analysed
once; it is looked at again only if the file changes outside this app.

The button is greyed out, with the reason in its tooltip, when the optional
audio-analysis component isn't installed (from a source checkout:
`uv sync --extra analysis`) and VirtualDJ isn't on this computer either.

## Find duplicate tracks

Click `Find duplicates…` (next to `Scan & read tags`, after a scan). The
search runs in the background with a progress bar, then a **Duplicate
tracks** window lists two kinds of duplicate groups, plus a third section of
suggestions:

| Group | Meaning |
| --- | --- |
| Exact copies | Byte-identical files. Only files of exactly the same size are read and compared, so this stays quick on a large collection |
| Same artist + title | Tags that match once case, accents, punctuation, `feat.` credits and an `(Original Mix)` suffix are ignored. Other versions — `(Extended Mix)`, `(Radio Edit)`, remixes, `(Live)` — stay separate. These are candidates, not proof: compare them before acting |
| Other versions of the same song | Suggestions, not duplicates: the same artist and the same title once a trailing version marker is ignored — `(Radio Edit)`, `(Extended Mix)`, `(Original Mix)`, `[Remastered 2011]`, `- Club Mix`, `(X Remix)`, `(VIP)`… Shown only when at least two *different* versions exist; each file shows its own title. `(Part 2)` and other non-version text are never stripped |

Each file shows its path, format and size; expand a group to see each
file's bitrate and, in the **Suggestion** column, which copy to keep (★)
and why. The app reads each copy's header and tags (never the audio, never
writing) and prefers, in this order:

1. audio quality: a lossless file, else the higher bitrate, else the higher
   sample rate;
2. the copy holding Serato or Traktor data (cue points, loops, analysis);
3. a copy inside your library folders rather than elsewhere (Downloads…);
4. the copy with more tags filled.

A copy holding Serato or Traktor data that the suggested one lacks is
flagged ⚠: discarding it would lose those cue points. `Tick all but the
suggested copies` ticks every other copy of every group, never a flagged
one, so you can check the ticks before moving anything.

Before discarding, `Merge onto the kept copy…` gathers what the other
copies know. Select a group (the suggested copy is kept) or the file to
keep, and click it:

- **Tags**: one row per tag another copy has a different value for. An
  empty tag of the kept copy takes the value most copies share, ticked; a
  tag the kept copy already has stays as it is unless you tick it and pick
  another value. Only the ticked tags are written, as one step you can
  undo (and revert later from the change history). Serato and Traktor data
  in the file are never touched.
- **Playlists**: this app's playlists and the set preparation list the
  kept copy instead of the others, each track once. Serato, Traktor and
  rekordbox playlists are not changed.

Nothing is discarded by a merge: move the other copies to the Trash
afterwards if you want.

Your DJ software's own playlists are only changed when you ask, one
program at a time: select the group or the file to keep and click `DJ
software playlists…`, then pick **Serato DJ Pro crates** (your
`_Serato_/Subcrates` folder) or **Traktor Pro playlists** (your
`collection.nml`):

- Refused while that program is running: quit it first, or it would write
  its own playlists back when it quits.
- A preview lists every crate or playlist file that changes and how many
  entries, each with a tick box (untick a file to leave it as it is); a
  crate listing the kept copy already keeps it once.
- If writing stops part way (a full disk), you're told how many files were
  changed before it stopped; those are listed in the change history and
  every original is in the backup folder.
- Only the playlist entries change: every other part of a crate, and
  Traktor's collection, cue points and analysis, stay exactly as they
  were. In Traktor, an entry is only repointed when the kept copy is in
  Traktor's collection (import it in Traktor first otherwise).
- Every file is copied to the workspace's `Snapshots` folder first
  (`serato-playlists-<date>` / `traktor-playlists-<date>`), and the change
  is listed in the change history: to undo it, put the backed-up file
  back. Select a file and click `Reveal in Finder` (or double-click
it) to see it in your file manager.

Other versions are listed for you to review only: they have no tick box,
so they can never be moved to the Trash from this window, and another
version never counts as the "kept copy" of a discarded duplicate.

To clean up, tick the copies you don't want and click `Move ticked to
Trash…`:

- At least one copy of every group must stay: if you tick every file of a
  group, nothing is moved and the window tells you which group to fix.
- A confirmation window lists **every** file to discard, the copy kept in its
  place and its folder (hover a row for the full paths); resize it to see
  more. Nothing moves unless you click `Move to Trash` (`Cancel` is the default).
- Files go to the system **Trash** — never deleted outright — so you can put
  them back from there. They show as missing in the library afterwards.
- This app's playlists that list a discarded copy follow the kept copy
  right away. When a Serato crate or a Traktor playlist lists one too, the
  repair window below opens for those entries.

Track lengths are not compared yet.

![Duplicate tracks: an exact copy and two same artist + title groups](../../images/layout/music-library-duplicates.png)

## Check library health

Click `Health report…` (next to `Find duplicates…`, after a scan). Every
scanned file is opened once — only its header and tags, no audio is played
or decoded — with a progress bar, then a **Library health report** window
lists one row per problem:

| Issue | Meaning |
| --- | --- |
| Unreadable / corrupt | The file can't be parsed (damaged or truncated, or not really audio) or can't be opened. Nothing else is checked for it |
| Zero length | An empty (0-byte) file, or one whose stream lasts 0 seconds |
| Empty title / Empty artist | The tag is missing or blank |
| Missing artwork | No cover picture embedded in the file |
| Low bitrate | 128 kbps or less. Formats that don't report a bitrate are never flagged |

A file can appear on several rows, one per problem. Narrow the list with
the issue check boxes (each shows its count) and the filter box, which
matches the path and the detail. Click a column header to sort.

- `Show in library` (or a double-click) selects the track in the library
  table — clearing its filters if they hide it — so you can fix its tags in
  the Track panel.
- `Reveal in Finder` shows the file in your file manager.
- `Export CSV…` saves the rows currently shown (`path`, `issue`, `detail`)
  as a CSV file that opens in any spreadsheet app.

The report never changes a file. Run it again after fixing things to see
the updated list.

## Change history

Undo only lasts until you quit. So that nothing this app does to your files
is ever lost track of, every write is also logged in the library index and
kept across restarts: tag edits, `Write tags to selection…`, applied
analysis suggestions, covers set or removed, `Rename files…`, their undos,
and duplicates moved to the Trash.

Click `Change history…` to list them, newest first (when, what kind, a
summary, how many files, and whether it was reverted). Select an entry to
see every file with its before → after values.

![Change history: a tag edit, a cover set and a rename, with the renamed files listed](../../images/layout/music-library-change-history.png)

`Revert…` undoes the selected entry, after a confirmation:

- **Tags**: the old values are written back through the same careful path
  as any tag edit — but only to files still holding what this app wrote. A
  tag you changed since (in Serato, say) is left alone, and the window lists
  it with the reason.
- **Cover art**: the previous front cover is put back (or the added one
  removed) — but only while the file still holds the cover this app wrote.
  A cover you replaced since is left alone and listed.
- **Rename**: each file moves back to its old name, unless another file has
  taken it; the library and this app's playlists follow. Serato, Traktor
  and Rekordbox still need relinking, as after the rename itself.
- **Moved to Trash**: each copy is moved back to where it was, unless
  another file has taken its place, and shows as present again in the
  library. Playlists that were pointed at the kept copy stay that way.

A revert is logged too, so a tag, cover or rename revert can itself be
reverted. The last
1000 changes are kept.

## Library statistics

Click `Statistics…` (next to `Health report…`, after a scan) to see your
collection as bar charts, one tab each:

| Tab | What it counts |
| --- | --- |
| Categories | Tracks per confirmed genre category; `Uncategorized` for the rest (an amber suggestion doesn't count until you confirm it) |
| Genres | Tracks per genre tag. Spellings that only differ by case or spaces (`Psy Trance`, `psy  trance`) count together |
| BPM | A histogram in 5 BPM steps, with the number of tracks without a BPM |
| Keys | The 24 Camelot keys in wheel order (1A, 1B … 12B), with the number of tracks without a key |
| BPM x Key | A heatmap: BPM bins across, Camelot keys down, the stronger the colour, the more tracks share that tempo and key, so the easier they mix. Only tracks with both a usable BPM and a recognised key are counted; hover a cell for its exact number |
| Added per month | Files per month of their modification date — the closest thing to a "date added" the files carry. A tag edit makes a file count as recent |
| Most played | The 25 most-played tracks and how many were never played, once you've loaded your DJ history in the [History panel](#play-history) |

![Library statistics: tracks per category](../../images/layout/music-library-statistics.png)

The statistics follow the table's filters: filter on a category, a BPM
range or a search first to chart just that part of the library (the line at
the top of the window says how many tracks are counted). Missing files are left out.
Hover a bar for its exact count; double-click a track in `Most played` to
select it in the table.

The window is a snapshot — reopen it after a scan, a filter change or
loading history. It never changes a file.

## Genre categories

Tracks are sorted into two-level categories, `Family / Name` (for example
`Tek / PsyTrance`), using your folder names and Serato crate names first,
then the genre tag, since a genre tag alone is often wrong.

- A category shown in amber as `? Tek / PsyTrance` is only a
  **suggestion** from a near-match spelling. Select the track and click
  `Confirm suggested category` to make that spelling a permanent alias.
  `Confirm all suggestions (N)` does it for every track shown in the table
  (narrow them with the filters first if you want), after listing each
  genre → category pair. Suggestions are never applied on their own. You
  don't have to look for them: a line at the top of the Music folders box says
  how many genres have a suggestion, with **Review suggestions…** (the same list).
- The **Categories** panel shows track counts and lets you create, rename,
  merge and delete categories and aliases (`DnB`, `D&B` and `Drum and Bass`
  can all mean `Drum & Bass`).
- **Wrong aliases are noticed.** When an alias files tracks, through their
  crate or folder name, under a category their own genre tag contradicts
  (for example a crate `Tek` made an alias of a drum & bass category, so
  psytrance and hardtek tracks land there), a line at the top of the
  `Music` tab says so, with `Review aliases…`: every such alias with how many
  tracks it files and what their tags say. Ticked aliases are removed;
  unticked ones are kept and not offered again. `Remove alias…` in the
  Categories panel removes any alias by hand. Only this app's categories
  change: no file and no crate is touched.

![Music Library: Categories panel](../../images/layout/music-library-categories.png)

## Playlists

The **Playlists** panel:

| Button | Result |
| --- | --- |
| `New from selection` | A playlist of the selected rows |
| `Auto: sort visible` | Every visible row, grouped by category, then BPM range, then key |
| `Auto: match current` | The selected track followed by every visible track within ±6 % BPM and a harmonically compatible Camelot key |
| `Auto: mix path…` | The visible tracks chained into a set you can actually mix: each track is within the BPM tolerance (±6 % by default) and a compatible Camelot key of the one before, and the BPM rises, falls or stays steady. Starts from the selected track (else the slowest, or the fastest when falling); tracks that can't be chained — or come after the maximum length — go to a second `… (leftovers)` playlist |
| `Rename…` / `Delete` | Manage the selected playlist |

`Auto: mix path…` opens a small dialog first:

| Option | Meaning |
| --- | --- |
| BPM direction | Rising, falling, or steady (smallest moves, either way) |
| BPM tolerance | The largest BPM gap allowed between two consecutive tracks, from ±0.5 % to ±20 % (default ±6 %) |
| Maximum length | Stop the path after this many tracks (`No limit` by default); the rest go to the leftovers |

It only uses the tracks the current filter shows (the dialog says how
many) — clear the filters first to build from the whole library. Your last
choices are remembered with the library index, so the next path starts from
the same settings.

A rising or falling path never steps back, so it skips tracks to keep the
BPM moving one way — filter the table to one category first for the longest
paths, and check the leftovers playlist for what didn't fit.

![Music Library: Playlists panel](../../images/layout/music-library-playlists.png)

## Smart playlists

A smart playlist is a saved set of rules rather than a fixed list — for
example *category Tek, BPM 170–180, key compatible with 8A, not played for
90 days*. Its tracks are worked out again from your **whole library** (the
table's filters don't apply) every time a scan finishes, every time you load
your DJ history, and whenever you click `Refresh smart playlists`.

| Button | Result |
| --- | --- |
| `New smart playlist…` | Opens the rules dialog, then creates the playlist with the tracks that match now |
| `Edit smart rules…` | Changes the name or rules of the selected smart playlist and refreshes it |
| `Refresh smart playlists` | Re-evaluates every smart playlist against the current library and play history |
| `Export all smart…` | Re-evaluates every smart playlist, then writes each one, named after it, as a Serato crate and/or a Traktor playlist into one folder you choose — remembered, so after each scan it's one click again. Files a previous export wrote there are replaced; nothing else in the folder is touched |

Every rule left at *Any*/*Off* is ignored; the others must all match:

| Rule | Matches |
| --- | --- |
| Category | A whole family (`Tek (whole family)`) or one category (`Tek / PsyTrance`). Only confirmed categories count, never an amber suggestion |
| Genre | Genre tag contains this text (any case) |
| Text | Title, artist, album or file path contains this text |
| BPM | Within the range, both ends included; a track with no BPM never matches |
| Camelot key | That key — or, with `or compatible`, any key that mixes with it (±1 on the wheel, or its relative major/minor) |
| Not played for | Never played, or last played longer ago than this many days |
| Order | Category → BPM range → key (like `Auto: sort visible`), slowest BPM first, or file path |
| Maximum length | Keep only the first tracks in that order |

![Smart playlist rules: Tek family, 170–180 BPM, 8A or compatible, at most 40 tracks](../../images/layout/music-library-smart-playlist.png)

`Not played for` uses the play history last loaded in the
[History panel](#play-history); the counts are remembered with the library
index, so they still apply after a restart. Until you load a history, every
track counts as never played (the dialog reminds you). A play recorded
without a time can't be proven old, so that track doesn't match.

Missing files never match. In the playlist list, a smart playlist shows
`· smart`, and its tooltip spells out its rules. It exports and compares like
any other playlist — the exported file holds the tracks of the last refresh.

## Prepare a set

The **Set** panel is a draft you order by hand, for when you want to choose
every track yourself and only need the app to check the mixes:

- Drag rows from the table into the list (or select them and click `Add
  selection`). Drop them where they should play; each track appears once.
- Drag tracks inside the list (or use `Move up` / `Move down`) to reorder.
  `Remove`, `Clear` and `Load playlist` (the one selected in the Playlists
  panel) edit the whole draft.
- The curve above the list shows the BPM (blue, left scale) and the energy
  (orange, 1–10, read from the `Energy` tag, e.g. Mixed In Key's) across the
  set.
- The summary line under the list also totals the set's running time, read
  from each file's own audio stream (no tag needed) — `+` means at least
  one track's length isn't known yet, so it's a minimum, not the exact
  total. The same running time, counted from wherever you are, is what
  [Stage Mode](stage-mode.md) shows as time left.

Each transition is checked with the same rules as the automatic playlists:

| Look | Meaning |
| --- | --- |
| Red segment on the curve, `⚠` and red text in the list | The BPM jumps past your tolerance (`BPM tolerance ±`, 6 % by default) and isn't half or double time either, or the keys clash on the Camelot wheel. Hover the track for the reason |
| Dashed grey segment | A BPM or key is missing, so it can't be checked |
| Blue segment | Compatible |

Nothing is reordered unless you ask: `Propose an order…` shows, beside
your order, one where as many mixes as possible stay compatible (BPM
within the tolerance, Camelot keys that match), with the clash count of
each. Pick the direction (smallest BPM moves, rising or falling BPM) and
whether your first track stays first; without it, every track is tried as
the opener and the longest chain wins. Tracks that can't be chained (no BPM
or key, or too far from the rest) go last in their current order. The
window also says plainly when the proposal is no better than yours.
`Use this order` applies it; `Back to my order` puts yours back.

Don't want to hand-pick every track? `Build a set from the library…`
builds one from scratch out of your whole indexed collection instead of
reordering the draft: pick a target duration (or `No limit`) and a
direction, click `Generate` to preview the chain and its running time, and
`Use this set` replaces the draft with it. **Filters** choose which tracks it
may use: tick one or more `Styles` (the track's category, else its genre tag;
none ticked = every style), type words in `Contains` (every word must be in
the comment, genre, title, artist, album or file name) or in `Leave out` (any
of these words leaves the track out), and keep a BPM range with `BPM from`
… `to` (`Any` = no limit; a track without a BPM is left out once a limit is
set). `Half or double time counts too` also keeps a track at half or double a
BPM of the range: a dub at 72 in a set from 140 to 150. The count under them
says how many tracks match, and the filters and duration are remembered for
the next set. It stops as soon as the target
duration is reached (a running total from each track's own audio length,
`+` when some aren't known yet) or when no more tracks chain. It starts
from the best-connected tracks (the ones with the most BPM- and
key-compatible neighbours) when the slowest one leads nowhere, so a lone
outlier in your collection can't cut the set down to one track. This
replaces the whole draft, so there's no `Back to my order` afterwards —
cancel the dialog instead if you don't like the preview.

### Mix styles

Love blending reggae, ragga or dub with psytrance, drum & bass, tribe or
hardcore? `Mix styles…` builds a set that alternates blocks of two groups
of styles from your whole library. It is in the **Set** panel, and in
**Playlists → Create**:

1. Tick the styles to **Start with** (reggae, ragga, dub… are ticked for
   you) and the ones to **Alternate with** (tek, psy, drum & bass, hardcore…).
   Each line shows how many tracks have a BPM and their BPM range. A style
   is the track's [genre category](#genre-categories), else its genre tag.
   When your crates or aliases lump styles together (a psytrance track
   filed under a broad crate), switch `Styles from` to **Genre tags**: each
   file's own genre, with spellings such as *Drum & Bass* and *Drum and
   Bass* counted as one. Copies of a track (same artist and title) are
   played once, and DJ mixes, intros and samples (over 20 min or under 1
   min) are left out.
2. Set the weights (each is remembered for the next time):
   - **Tracks per block**: how many tracks of the **first side** and of the
     **other side** (`same` = as many as the first side) — `3` and `1` plays
     mostly dub with a short tek burst.
   - **Target duration** (or `No limit`).
   - **Tempo**: `Steady` (wherever the mixes take it), `Climbs through the
     set`, `Falls through the set` or `Climbs, then comes back down` (a peak
     two thirds in), with a **Strength**: `Loose` keeps smooth mixes and
     keys first, `Strict` follows the curve even over keys.
   - **Tracks played in the last** `30 days` (from your Serato, Traktor or
     rekordbox history, read at startup): `like any other`, `less often`,
     `only when nothing else mixes in` or `never`. The summary says how
     many of them the mix still uses.
3. `Build the mix` previews the set: style, track, BPM, key, and how each
   track comes in (**Mix in**); each side has its colour and a block's
   first track is in bold. Not quite it? `Another version` builds a
   different mix from other tracks, under the same rules (tempo, half/double
   time at a switch, keys preferred); `Build the mix` gives the best one
   again. One track you don't want? Select it and click `Another track here`
   (or double-click it): a list of the tracks of its style that mix from
   the track before and into the one after, best first, with BPM, key, how
   each comes in and *played lately* when it applies. Pick one: only that
   row changes. `Use this set` replaces the draft with it.

With a tempo curve, the mix opens with the slowest tracks of the first side
(the fastest for `Falls`) and aims, track after track, at the tempo due at
that point of the set, between that side's slow and fast ends; half or
double time count as the same tempo, so dub at 70 and psytrance at 140 sit at
one level.

Your ticks and every setting are remembered for the next
time (as long as one ticked style of each side is still in your library).

Inside a block, each mix stays within your `BPM tolerance ±`. At a switch,
the BPMs may also meet by **half or double time**: dub at 72 BPM goes into
psytrance at 144, ragga at 87 into drum & bass at 174. Keys are preferred,
never required: a matching key wins over a closer BPM, and **Mix in** says
when the keys clash or are unknown. A block runs longer when the other side
is out of reach for now, and shorter when its own side runs out.

Tick `One style per block, in turn` (under **Alternate with**) to play the
other side's styles one at a time, with a block of the first side between
them: dub → psytrance → dub → drum & bass → dub → tribe… in the list's order.
A style out of reach for now is skipped until a later turn.

The set list checks half and double time too: a 72 → 144 mix is compatible
(blue), marked `2×` (or `½×` the other way), and its tooltip says
*Half/double-time mix*.

The draft is remembered with the library index until you change it.

Each track can carry a **stage note** (Track panel, `Stage note` field,
saved when you leave the field): a reminder for the set, shown in
[Stage Mode](stage-mode.md) when that track is playing or next. Notes stay
in this app's index (they follow a relinked file) and are never written
into the audio file. `Save as playlist…` stores it as an app playlist
(shown with the source `set` in the Playlists panel); `Export as Serato crate…`, `Export as Traktor playlist…` and `Export as rekordbox XML…` write
a new file where you choose, exactly like the Playlists panel's exports.

## Import and export with DJ software

| Software | Import (read-only) | Export |
| --- | --- | --- |
| Serato | **Import** → `Serato crate…` (`_Serato_/Subcrates/*.crate`) | **Export** → `Serato crate…` writes a new `.crate` where you choose; copy it into `_Serato_/Subcrates` yourself |
| Traktor | **Import** → `Traktor NML…` (playlists of `collection.nml`) | **Export** → `Traktor playlist…` writes a new `.nml`; in Traktor, right-click `Playlists` → `Import Playlist` |
| Rekordbox | **Import** → `rekordbox export…`: rekordbox's own library `master.db` (the dialog opens in its folder when rekordbox is on this computer), a USB `PIONEER/rekordbox/export.pdb` or its newer OneLibrary `exportLibrary.db`, or a rekordbox XML file (*File → Export Collection in xml format* in rekordbox; playlists in folders are named `Folder / Playlist`) | **Export** → `rekordbox XML…` writes a new `.xml`; in rekordbox, pick it under *File → Preferences → Bridge → Imported Library*, then import the playlist from the Bridge view |

Imported Serato crate names also help categorize tracks.

The rekordbox XML follows Pioneer's published "XML file format for
playlists sharing": each track's file location, plus the title, artist,
album, genre, BPM, key and duration the app knows. Beat grids and cues
are left for rekordbox to analyse. rekordbox's own library is never
written. rekordbox refuses two playlists with the same name in the same
folder, so rename one first if needed. This export hasn't been tried in a
running rekordbox yet.

rekordbox's own library (`master.db`, rekordbox 6 and 7) is encrypted. The
app copies it to a temporary folder, reads the copy with the open-source
[pyrekordbox](https://github.com/dylanljones/pyrekordbox) and deletes the
copy: your `master.db` is never opened or changed, even while rekordbox
runs. A OneLibrary export on a USB stick (`exportLibrary.db`, the format of
the CDJ-3000X, OPUS-QUAD, OMNIS-DUO and XDJ-AZ) is read the same way, from a
copy. Smart playlists hold rules, not tracks, and are skipped. If a newer
rekordbox can't be read, export your playlists as rekordbox XML instead.

## Copy a playlist to a drive

`Playlists` → **Export** → `To a drive, with the music…` takes a playlist to
a USB stick or a removable disk for another computer: pick the drive, check
the list, click `Copy`.

- The music files are **copied**, never moved: your collection stays as it
  is. They go into `DJ MIDI Studio/<playlist>/` on the drive.
- Names are made safe for any drive (FAT32, exFAT): characters such as
  `: ? "` become `_`; two tracks with the same name become `name (2).mp3`.
- A file already on the drive with the same size is skipped: stop a copy
  and start it again to finish it. A file of 4 GB or more can't go on a
  FAT32 drive and is listed, not copied; missing files are listed too.
- The space needed is checked first. Each file is copied to a `.part` file,
  then renamed, so a half-copied file never looks complete.
- A Traktor playlist of the copies (`<playlist>.nml`) is written next to
  them: on the other computer, Traktor's **Import Playlist** finds the
  tracks on the drive.
- On an external drive, a Serato crate of the copies is written where Serato
  keeps a drive's crates (`_Serato_/Subcrates/<playlist>.crate`): plug the
  drive in on the other computer and the crate shows in Serato. Never on your
  computer's own disk (that is your Serato library), and never over a crate
  of yours: one with the same name gets `(2)`.
- A rekordbox playlist of the copies (`<playlist>.xml`, the XML file Pioneer
  documents for sharing playlists) sits next to the Traktor one: in rekordbox,
  point **Imported Library** (Bridge) at that file and import the playlist. The
  format only holds full paths, so rekordbox finds the copies when the drive is
  plugged in under the same name (a Mac: `/Volumes/<drive name>`). rekordbox's
  own USB export (its database) isn't written.
- A plain M3U playlist of the copies (`<playlist>.m3u`, UTF-8) sits next to
  them too, each track named relative to that folder: VirtualDJ, a media
  player or any software that opens M3U finds the music wherever the drive is
  mounted.

## Repair Serato and Traktor playlists

`Playlists` → **Your DJ software** → `Repair Serato and Traktor playlists…`
finds every entry of your Serato crates (`Music/_Serato_/Subcrates`) and
your Traktor playlists (the newest `collection.nml`) whose file is gone, and
the file that replaces it, surest first:

1. **replaced in this app**: a duplicate you moved to the Trash (its kept
   copy) or a file this app renamed or moved, from the change history;
2. **same file name**: exactly one file of that name in your library, not
   tagged as another song than the missing one;
3. **same title and artist**: exactly one file with the tags the library
   still remembers for the missing one.

Two candidates, or none, and the entry stays as it is: nothing is guessed.
The file found must still be on disk (rescan the library if a moved folder
still shows as present), and two different missing tracks never get the
same file by name or tags (two albums' `01 Intro.mp3`).

If Serato or Traktor is running, you are told first: quit it, then repair.
A window then lists each fix (software, playlist, missing file, file found,
how) before anything is written, each with a tick box: untick a find that
looks wrong and that entry stays as it is, including the entries that will be left
alone (a file Traktor's collection doesn't know) and the entries removed
because the crate would list the same track twice. The files are changed
the same careful way as for duplicates: every file backed up in the
workspace's `Snapshots` folder first, only playlist entries changed, a
Traktor entry repointed only to a track in Traktor's collection. The
Change history lists each repair with the backup of every file.

## Compare with a Serato crate, Traktor or rekordbox playlist

Select one of the app's playlists, then:

| Button | Compares it with |
| --- | --- |
| `Compare with crate…` | A Serato crate you pick (`_Serato_/Subcrates/*.crate`) |
| `Compare with Traktor…` | One playlist of a Traktor `.nml` you pick (`collection.nml`, or a single-playlist `.nml`); when the file holds several, you choose which — a playlist with the same name is preselected |
| `Compare with rekordbox…` | One playlist of a rekordbox XML file or a USB `export.pdb`, chosen the same way |

A window lists the differences in three tabs:

| Tab | Shows |
| --- | --- |
| `Only in app` | Tracks of the app playlist the other side doesn't list, with their position in the app playlist |
| `Only in …` | Tracks the crate or Traktor playlist lists but the app playlist doesn't, with their position there |
| `Order differences` | Tracks both sides list but in a different order, as `#app position → #other position` |

Order differences only list the tracks that are out of place compared with
the others: moving one track flags that one track, and a track missing on
one side never makes the rest look reordered.

Tracks are matched by their file path, so a track that was moved on disk, or
is listed through a different drive name, shows up on both sides. A track
listed twice is matched copy by copy.

Comparing is read-only: neither the app playlist nor the Serato or Traktor
file is changed. To bring the other side in line, use **Export** → `Serato crate…` or **Export** → `Traktor playlist…`.

## Play history

The **History** panel shows what you actually played, read from your DJ
software's own history:

| Button | Result |
| --- | --- |
| `Load DJ history` | Reads Serato (DJ Pro 4 and later: its library database `~/Library/Application Support/Serato/Library/master.sqlite`, read from a copy; older versions: `~/Music/_Serato_/History`), Traktor (`~/Music/_Traktor/History`) and rekordbox's own history (`master.db`, read from a copy), else the player history of an export in `~/Music/PIONEER`, when they exist |
| `Load from folder…` | Reads another Serato `History`/`Sessions` folder, Traktor `History` folder, rekordbox's library folder (the one holding `master.db`) or rekordbox export (a USB stick prepared by rekordbox: choose the stick, its `PIONEER` folder or `PIONEER/rekordbox`) |
| `Select never played` | Selects, in the table, every visible track no session played — ready for `New from selection` |

Each session is listed newest first with its date and track count; open it
to see each track's start time and deck. Double-click a track to select it
in the table. Grey rows were only loaded and not marked as played (Serato's
*played* checkbox off, or a Traktor track only pre-listened in the
headphones), or point at a file outside your indexed folders — for example
a session recorded on another computer. Only played rows count: a track
that was only ever loaded still counts as never played.

**Tracks you play from elsewhere.** A few seconds after the app starts, it
reads your DJ history in the background (read-only). When played tracks live
in folders the library doesn't scan (for example `~/Music/Reggae` beside
`~/Music/Electro`), a line at the top of the `Music` tab says how many and
from which folders, with `Add folders…`: tick the folders to add (those
beside a music folder are ticked for you, others such as a samples folder are
not), then `Add and scan`. Folders left unticked aren't offered again. Then
`Mix styles…` and set preparation can use those tracks too. No file is
touched.

rekordbox sessions (`HISTORY 001`, …) are the ones a CDJ/XDJ player recorded on
the USB stick (in `export.pdb`, else in a OneLibrary `exportLibrary.db`). rekordbox stores no play time or deck there, so those columns stay
empty and such sessions are listed after the dated ones. Sessions from
rekordbox's own library (`master.db`) carry the time each track joined the
history.

The summary line gives the totals: sessions, plays, distinct tracks, and
how many of your indexed tracks were never played. History files are only
ever read; the per-track play counts are kept in the library index for
[smart playlists](#smart-playlists)' `Not played for` rule.

### Gig journal

Below the history, the **Gig journal** is a place to write your own
notes — not tied to any track, just a free-text line or paragraph per gig
("great crowd, long intro ran too long", "fix the opener next time").
`Add journal entry` saves it, newest first in the list; double-click an
entry to edit it (the button becomes `Save changes`); `Delete entry`
removes the selected one(s). It's entirely this app's own log — never
written into Serato, Traktor, or any audio file.

## Safety: what is never touched

- Tag writes change only the fields you edit. Serato and Traktor data stored
  inside your audio files (cue points, beat grids, analysis) is preserved.
- Serato, Traktor and Rekordbox library and history files are only ever read
  (imports and comparisons alike), except the playlist entries you confirm
  in `DJ software playlists…` and `Repair Serato and Traktor playlists…`
  (backed up first, refused while the software runs). Exports always create
  a new file at the location you choose.
- Undo writes the old values back through the same careful path.
- `Set cover…` / `Remove cover` change only the front-cover picture.
- `Find duplicates…` only reads files. Copies you tick go to the Trash after
  a confirmation, never deleted outright, and one copy of each group always
  stays.
- `Health report…` only reads files.
- Every write to your files is logged in `Change history…`, which can
  revert it after a restart.
- `Rename files…` renames only files inside your music folders, never inside
  a DJ software folder, never over an existing file, and only after a preview.
- `Statistics…` only reads this app's index and the history you loaded.

## Related

- [Sample Library](sample-library.md): the `Samples` page of the same tab, for pad sounds
- [Stems](stems.md): **Split into stems…** on the selected tracks, for four decks of a standalone player
- [Supported files](../user-guide.md#supported-files)
- [Mapping editor](mapping-editor.md)
