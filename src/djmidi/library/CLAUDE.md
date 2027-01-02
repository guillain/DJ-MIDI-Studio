# Music library — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

Rules: **read-only towards the collection and other DJ software** except explicit, user-triggered writes, each
surgical and logged. Qt-free modules; the tab is a thin view over `library/workspace.py`.

- `db.py` `LibraryDB` (SQLite index beside preferences; `DJMIDI_LIBRARY_DB` overrides; opened lazily on first
  show): tracks (path/size/mtime/missing), `track_metadata` cache (re-read when mtime changes), playlists,
  settings, analysis suggestions, notes, play stats, change log, waveform cache. Schema upgrades in place.
- `scanner.py` (incremental, flags missing instead of deleting), `metadata.py` (mutagen; `MANAGED_FIELDS`
  allowlist; frame-level writes only — Serato `GEOB`/`serato_*` and Traktor `PRIV` frames stay byte-identical;
  `clean_noise_frames`), `cover_art.py` (front cover only), `analysis.py` (Camelot mapping; librosa estimates
  behind the optional `analysis` extra, gap-filling only, user-confirmed), `waveform.py`.
- Formats: `serato_library.py` (crates only, never `database V2`), `traktor_library.py` (`collection.nml`
  streamed with `iterparse`; standalone single-playlist `.nml` export), `rekordbox_library.py` (`export.pdb`,
  hand-written from the crate-digger spec), `rekordbox_master.py` (rekordbox's own `master.db` and USB OneLibrary `exportLibrary.db`, paths relative to the stick: copied to a temp folder,
  opened by the optional `rekordbox` extra = pyrekordbox/SQLCipher, plain SQL; playlists for Import/Compare, history;
  never the DJ's file; tests use a plain SQLite file with the real table names), `history.py` (Serato/Traktor play history, read-only; Serato DJ Pro 4+ writes it to `~/Library/Application Support/Serato/Library/master.sqlite`, not `History/Sessions`: `serato_master.py` reads a copy of it and its `-wal`), `rekordbox_xml.py` (a playlist as
  Pioneer's published rekordbox XML import format, #441; new file only, untested in a running rekordbox;
  `read_playlists` reads one back, read-only, for Import / Compare, #446).
  `virtualdj_library.py` (VirtualDJ's `database.xml`, read-only, #456: `Bpm` is seconds per beat, checked on a real
  database; `read_analysis` → `workspace.record_dj_software_analysis` fills BPM/key suggestions before the audio analysis).
- Features: `playlist.py` (harmonic/BPM compatibility, simple draft order, receding-horizon mix path),
  `taxonomy/` (genre families, aliases, fuzzy suggestions never auto-applied), `smart_playlist.py`,
  `set_prep.py` (hand-ordered set, transitions — half/double time counts as compatible, `tempo_ratio` — order proposal, generate from library with `SetFilter` / `filter_tracks` / `style_counts` (style = category name else genre; words in comment and tags; BPM range, `half_double`; the dialog remembers its filters under `generate_set/` in the real app's QSettings), stage notes),
  `style_blend.py` (Mix styles: alternating blocks of two style groups, 1× inside a block, 1×/2×/½× at a switch, keys preferred not required; `_Group` BPM windows keep it under ~1 s on 20k tracks; dialog `gui/style_blend_dialog.py`, style = category else genre tag),
  `relink.py`, `duplicates.py` + `discard.py` (Trash only, via injectable trash function; never a hard delete),
  `dj_playlists.py` (repoint Serato crates / Traktor playlists after a preview, refused while the software
  runs, backed up in Snapshots) + `dj_playlist_repair.py` (finds dangling crate/playlist entries and their one
  replacement: change history, unique file name, unique title+artist; `DJMIDI_DJ_HOME` keeps tests off the
  real home),
  `drive_export.py` (#454: copy a playlist's files to a drive, never moving them, FAT-safe names, resume,
  space check, then a Traktor `.nml` of the copies and, on an external drive only, a Serato crate in
  `<drive>/_Serato_/Subcrates/` (Serato support pages; tracks relative to the drive root; never over another crate,
  `(2)`); rekordbox's drive layout not written),
  `health.py`, `stats.py`, `rename.py` / `organize.py` (inside library roots, never in protected DJ folders),
  `change_log.py` (every file write logged and revertible), `playlist_compare.py`, `gig_journal.py`.
- Performance at ~85k tracks matters: the table model sorts itself, the proxy only filters, no-op filter changes
  are skipped (`tests/test_library_perf_budget.py` counts operations, not seconds). Long work runs in `QTimer`
  slices or a worker thread; the SQLite connection stays on the GUI thread.
- `stems.py` (Split into stems: Demucs `htdemucs`, optional `stems` extra, Apple Silicon only because PyTorch has no
  Intel Mac wheels for 3.14 — `[tool.uv] override-dependencies` drops demucs' Intel pins; four WAVs + `stems.json` in
  workspace `Stems/<track> <hash>/`, written via a `.part` folder; `existing` re-splits a changed track) →
  `gui/stems_dialog.py` (worker thread, queue polled; Copy to a drive reuses `export_paths_to_drive`).
- Stems player (B): Qt-free `djmidi/stems_player.py` (`StemMixer`: int16 parts at 48 kHz, 10 ms gain ramps, `Trigger`
  learned per part, `is_press`) → `gui/stems_player_dialog.py` (own output on the pad sounds' device, 50 ms queue;
  triggers in QSettings `stems_player/triggers`) ← `MainWindow.open_stems_player` (Tools menu, library signal,
  `live_monitor_view.eventReceived`).
