"""Qt-free glue between the library index and the Music Library tab (#132).

Everything the tab needs beyond raw widgets lives here so it stays testable
without a `QApplication`: the consolidated per-track view (cached tags +
Camelot key + taxonomy category), step-wise metadata refresh for a
`QTimer`-driven GUI, persistence of taxonomy edits, and playlist
import/export path handling for Serato/Traktor/Rekordbox.

Standing rule of this initiative: nothing here writes to a DJ software's own
library or playlist files. Imports only read them; exports only ever write a
brand-new file at a path the caller passes.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Generator, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from djmidi import taxonomy
from djmidi.taxonomy import Category

from .analysis import analyse_clip, to_camelot
from .db import LibraryDB, StoredCategory, TrackRecord
from .metadata import TrackMetadata, read_metadata
from .playlist import (
    PATH_DIRECTIONS,
    PlaylistTrack,
    build_playlist_draft,
    build_playlist_path,
    find_compatible_tracks,
)
from .rekordbox_library import parse_export
from .rekordbox_library import parse_playlists as parse_rekordbox_playlists
from .serato_library import parse_crate, write_crate_file
from .traktor_library import NmlExportTrack, encode_nml_dir, write_playlist_nml
from .traktor_library import parse_playlists as parse_traktor_playlists

_LOGGER = logging.getLogger(__name__)

_METADATA_COMMIT_EVERY = 200

# Playlist `source` values recorded in LibraryDB.
SOURCE_MANUAL = "manual"
SOURCE_GENERATED = "generated"
SOURCE_SERATO = "serato"
SOURCE_TRAKTOR = "traktor"
SOURCE_REKORDBOX = "rekordbox"


# --- consolidated view --------------------------------------------------


@dataclass(frozen=True)
class LibraryRow:
    """One track as the Music Library table shows it."""

    track_id: int
    path: str
    missing: bool
    metadata: TrackMetadata | None
    camelot_key: str | None
    category: str | None
    """Canonical `Family%%Name` of an exact/alias taxonomy match only."""
    category_suggestion: str | None = None
    """Canonical name of a *fuzzy* match -- shown, never auto-applied."""
    bpm_suggestion: float | None = None
    """Audio-analysis BPM estimate for a track with no BPM tag (issue #224)."""
    key_suggestion: str | None = None
    note: str | None = None
    """The track's stage note (this app's only, never in the file)."""
    """Audio-analysis key estimate for a track with no key tag (issue #224)."""

    @property
    def has_analysis_suggestion(self) -> bool:
        return self.bpm_suggestion is not None or self.key_suggestion is not None

    @property
    def title(self) -> str | None:
        return self.metadata.title if self.metadata else None

    @property
    def bpm(self) -> float | None:
        return self.metadata.bpm if self.metadata else None

    @property
    def duration(self) -> float | None:
        return self.metadata.duration if self.metadata else None


def folder_hint(track_path: str, root_path: str | None) -> str | None:
    """The track's folder relative to its library root, `/`-joined (e.g.
    ``Tek/PsyTrance/Album``) -- the hand-curated hierarchy
    `taxonomy.resolve_category` weighs over the raw genre tag."""
    # String fast path for the common case (a track inside its root, both
    # absolute and plainly written): Path objects cost ~30 us per track,
    # which adds up to seconds on an 85k-track collection.
    if root_path:
        parent_text = os.path.dirname(track_path)
        root_text = root_path.rstrip("/\\")
        if root_text and parent_text == root_text:
            return None
        if root_text and parent_text.startswith(root_text + os.sep):
            relative = parent_text[len(root_text) + 1 :]
            if all(part not in ("", ".", "..") for part in relative.split(os.sep)):
                return relative.replace(os.sep, "/")
    parent = Path(track_path).parent
    if root_path:
        try:
            relative = parent.relative_to(root_path)
        except ValueError:
            relative = None
        if relative is not None:
            return relative.as_posix() if relative.parts else None
    return parent.name or None


def crate_hints(db: LibraryDB) -> dict[str, str]:
    """Track path -> name of the first imported Serato crate listing it."""
    hints: dict[str, str] = {}
    for playlist in db.list_playlists():
        if playlist.source != SOURCE_SERATO:
            continue
        for path in db.playlist_paths(playlist.id):
            hints.setdefault(path, playlist.name)
    return hints


def consolidate(db: LibraryDB) -> list[LibraryRow]:
    roots = {root.id: root.path for root in db.list_roots()}
    crates = crate_hints(db)
    estimates = db.analysis_suggestions()
    notes = db.track_notes()
    resolved: dict[tuple[str | None, str | None, str | None], taxonomy.CategoryMatch] = {}
    rows: list[LibraryRow] = []
    for record, metadata in db.list_tracks_with_metadata():
        genre = metadata.genre if metadata else None
        hints = (genre, folder_hint(record.path, roots.get(record.root_id)), crates.get(record.path))
        match = _resolve(hints, resolved)
        canonical = match.category.canonical if match.category is not None else None
        confident = match.confidence in ("exact", "alias")
        estimated_bpm, estimated_key = estimates.get(record.id, (None, None))
        rows.append(
            LibraryRow(
                track_id=record.id,
                path=record.path,
                missing=record.missing,
                metadata=metadata,
                camelot_key=to_camelot(metadata.key) if metadata else None,
                category=canonical if confident else None,
                category_suggestion=canonical if match.confidence == "fuzzy" else None,
                # Only offered while the tag is still empty.
                bpm_suggestion=estimated_bpm if metadata is None or metadata.bpm is None else None,
                key_suggestion=estimated_key if metadata is None or not (metadata.key or "").strip() else None,
                note=notes.get(record.id),
            )
        )
    return rows


def _exact_folder_key(folder: str | None) -> str | None:
    """The part of a folder hint an exact/alias match can depend on: the
    first two segments (``Tek/PsyTrance`` of ``Tek/PsyTrance/Album/CD1``),
    which is all `taxonomy` reads of a ``/`` path. None when the folder also
    holds another separator taxonomy splits on, or has a single segment."""
    if folder is None or "%%" in folder or ">" in folder:
        return None
    parts = [part for part in folder.split("/") if part.strip()]
    return "/".join(parts[:2]) if len(parts) > 2 else None


def _resolve(
    hints: tuple[str | None, str | None, str | None],
    cache: dict[tuple[str | None, str | None, str | None], taxonomy.CategoryMatch],
) -> taxonomy.CategoryMatch:
    """`taxonomy.resolve_category` for one track, memoized. Albums make
    nearly every folder unique, so a deep folder is first resolved by its
    first two segments: an exact/alias answer can't differ from the full
    folder's, and only a track left without one is resolved (fuzzily) on its
    whole folder."""
    match = cache.get(hints)
    if match is not None:
        return match
    genre, folder, crate = hints
    short = _exact_folder_key(folder)
    if short is not None:
        short_hints = (genre, short, crate)
        short_match = cache.get(short_hints)
        if short_match is None:
            short_match = taxonomy.resolve_category(genre, folder_hint=short, crate_hint=crate)
            cache[short_hints] = short_match
        if short_match.confidence in ("exact", "alias"):
            cache[hints] = short_match
            return short_match
    match = taxonomy.resolve_category(genre, folder_hint=folder, crate_hint=crate)
    cache[hints] = match
    return match


def iter_refresh_metadata(db: LibraryDB) -> Generator[int, None, int]:
    """Read tags for every present track whose cache is missing or stale,
    yielding the running count; returns the total refreshed.

    A file mutagen can't parse (or that vanished mid-run) caches as empty
    metadata rather than aborting the whole refresh."""
    count = 0
    for record in db.tracks_needing_metadata():
        db.set_cached_metadata(record.id, record.mtime, _safe_read(record))
        count += 1
        if count % _METADATA_COMMIT_EVERY == 0:
            db.commit()
        yield count
    db.commit()
    return count


def read_track_tags(record: TrackRecord) -> TrackMetadata:
    """A track's tags, or empty ones when the file can't be read: safe to call from a background thread."""
    return _safe_read(record)


def _safe_read(record: TrackRecord) -> TrackMetadata:
    try:
        return read_metadata(record.path) or TrackMetadata()
    except Exception:
        _LOGGER.warning("Could not read tags from %s", record.path, exc_info=True)
        return TrackMetadata()


def refresh_track_metadata(db: LibraryDB, track_path: str) -> None:
    """Re-read one track right after this app wrote its tags."""
    record = db.get_track_by_path(track_path)
    if record is None:
        return
    stat = Path(track_path).stat()
    db.upsert_track(record.root_id, track_path, stat.st_size, stat.st_mtime)
    # This app only changed tags, not the audio: the analysis estimate
    # still holds (and comes back if the write is undone).
    db.carry_analysis_suggestion(record.id, record.mtime, stat.st_mtime)
    db.set_cached_metadata(record.id, stat.st_mtime, _safe_read(record))
    db.commit()


# --- background BPM/key analysis (issue #224) ---------------------------

# (path, want_bpm, want_key) -> (bpm, key); `analysis.analyse_clip` in the
# app, a stub in tests (librosa is an optional extra).
Analyser = Callable[[str, bool, bool], tuple[float | None, str | None]]


def _default_analyser(path: str, want_bpm: bool, want_key: bool) -> tuple[float | None, str | None]:
    return analyse_clip(path, want_bpm=want_bpm, want_key=want_key)


@dataclass(frozen=True)
class AnalysisTarget:
    """One track to analyse, and which of its two values are missing."""

    record: TrackRecord
    want_bpm: bool
    want_key: bool


def analysis_targets(db: LibraryDB) -> list[AnalysisTarget]:
    """Present tracks missing a BPM or key, not yet analysed at their mtime."""
    cached = {record.id: metadata for record, metadata in db.list_tracks_with_metadata()}
    targets = []
    for record in db.tracks_needing_analysis():
        metadata = cached.get(record.id) or TrackMetadata()
        targets.append(AnalysisTarget(record, metadata.bpm is None, not (metadata.key or "").strip()))
    return targets


def run_analyser(target: AnalysisTarget, analyser: Analyser | None = None) -> tuple[float | None, str | None]:
    """The audio estimate for one target; a decode failure is logged and
    returns (None, None). Safe to call off the GUI thread: it touches no
    database."""
    try:
        return (analyser or _default_analyser)(target.record.path, target.want_bpm, target.want_key)
    except Exception:
        _LOGGER.warning("Could not analyse %s", target.record.path, exc_info=True)
        return None, None


def record_analysis(db: LibraryDB, target: AnalysisTarget, result: tuple[float | None, str | None]) -> bool:
    """Stores one estimate (only the values that were missing; an empty
    attempt too, so it isn't retried until the file changes) and commits.
    True when something was found."""
    bpm, key = result
    bpm = round(bpm, 2) if target.want_bpm and bpm is not None else None
    key = key if target.want_key else None
    db.set_analysis_suggestion(target.record.id, target.record.mtime, bpm, key)
    db.commit()
    return bpm is not None or key is not None


def record_dj_software_analysis(
    db: LibraryDB, values: dict[str, tuple[float | None, str | None]]
) -> tuple[int, int]:
    """Stores another DJ program's analysis (``path -> (bpm, key)``, e.g.
    `virtualdj_library.read_analysis`) as suggestions for the tracks still
    missing a BPM or key -- the same amber suggestions as the audio analysis,
    written to no file. Returns (tracks filled, tracks still to analyse)."""
    filled = 0
    targets = analysis_targets(db)
    for target in targets:
        bpm, key = values.get(target.record.path, (None, None))
        bpm = bpm if target.want_bpm else None
        key = key if target.want_key else None
        if bpm is not None or key is not None:
            db.set_analysis_suggestion(target.record.id, target.record.mtime, bpm, key)
            filled += 1
    db.commit()
    return filled, len(targets) - filled


def iter_analyse_missing(db: LibraryDB, analyser: Analyser | None = None) -> Generator[int, None, int]:
    """Estimate BPM/key from audio for every present track missing one of
    them, yielding the running count (one track per step); returns how many
    tracks got at least one estimate.

    Results go to the `analysis_suggestions` table only -- never to a file.
    A track that fails to decode records an empty attempt (logged) so the
    next run skips it until the file changes. Committed after every track,
    so a job stopped half-way keeps what it found. (The Music Library tab
    runs the same three steps with the audio part on a worker thread.)"""
    found = 0
    for index, target in enumerate(analysis_targets(db), start=1):
        if record_analysis(db, target, run_analyser(target, analyser)):
            found += 1
        yield index
    return found


def analysis_tag_changes(
    rows: Iterable[LibraryRow],
) -> dict[str, tuple[dict[str, object], dict[str, object]]]:
    """path -> (old tags, new tags) applying each present row's analysis
    suggestions -- the input of the undoable bulk tag write. Only fills
    tags that are still empty."""
    changes: dict[str, tuple[dict[str, object], dict[str, object]]] = {}
    for row in rows:
        if row.missing:
            continue
        new: dict[str, object] = {}
        if row.bpm_suggestion is not None:
            new["bpm"] = row.bpm_suggestion
        if row.key_suggestion is not None:
            new["key"] = row.key_suggestion
        if new:
            metadata = row.metadata or TrackMetadata()
            changes[row.path] = ({name: getattr(metadata, name) for name in new}, new)
    return changes


# --- taxonomy persistence ----------------------------------------------


def _stored(category: Category) -> StoredCategory:
    return StoredCategory(family=category.family, name=category.name, aliases=tuple(sorted(category.aliases)))


def load_taxonomy_overrides(db: LibraryDB) -> None:
    """Replay the user's saved category edits on top of the built-in
    families. Safe to call repeatedly."""
    saved, removed = db.category_overrides()
    for canonical in removed:
        taxonomy.unregister(canonical)
    for stored in saved:
        taxonomy.register(Category(stored.family, stored.name, frozenset(stored.aliases)), replace=True)


def create_category(db: LibraryDB, family: str, name: str, aliases: Iterable[str] = ()) -> Category:
    family, name = family.strip(), name.strip()
    if not family or not name:
        raise ValueError("A category needs both a family and a name")
    category = Category(family, name, frozenset(a.strip() for a in aliases if a.strip()))
    taxonomy.register(category)
    db.save_category(_stored(category))
    return category


def add_category_alias(db: LibraryDB, canonical: str, alias: str) -> Category:
    alias = alias.strip()
    if not alias:
        raise ValueError("An alias can't be empty")
    category = taxonomy.add_alias(canonical, alias)
    db.save_category(_stored(category))
    return category


def remove_category_alias(db: LibraryDB, canonical: str, alias: str) -> Category:
    category = taxonomy.remove_alias(canonical, alias)
    db.save_category(_stored(category))
    return category


@dataclass(frozen=True)
class AliasConflict:
    """An alias that files tracks, through their crate or folder name, under
    a category their own genre tag contradicts (the tag names another
    category exactly or by alias)."""

    canonical: str
    alias: str
    source: str  # "crate" or "folder"
    tracks: int
    genres: tuple[tuple[str, int], ...]  # the categories the tags name, most first


def alias_conflicts(db: LibraryDB, minimum: int = 10) -> list[AliasConflict]:
    """Aliases worth a second look: each one through which at least
    `minimum` tracks land in a category their genre tag disagrees with.
    Read-only; most tracks first."""
    roots = {root.id: root.path for root in db.list_roots()}
    crates = crate_hints(db)
    resolved: dict[tuple[str | None, str | None, str | None], taxonomy.CategoryMatch] = {}
    by_genre: dict[str, taxonomy.CategoryMatch] = {}
    found: dict[tuple[str, str, str], dict[str, int]] = {}
    for record, metadata in db.list_tracks_with_metadata():
        genre = (metadata.genre or "").strip() if metadata else ""
        if not genre:
            continue
        hints = (genre, folder_hint(record.path, roots.get(record.root_id)), crates.get(record.path))
        match = _resolve(hints, resolved)
        alias = taxonomy.matched_alias(match)
        if alias is None or match.source not in ("crate", "folder") or match.category is None:
            continue
        own = by_genre.get(genre)
        if own is None:
            own = by_genre[genre] = taxonomy.resolve_category(genre)
        if own.confidence not in ("exact", "alias") or own.category is None:
            continue
        if own.category.canonical == match.category.canonical:
            continue
        counts = found.setdefault((match.category.canonical, alias, match.source), {})
        counts[own.category.canonical] = counts.get(own.category.canonical, 0) + 1
    conflicts = [
        AliasConflict(
            canonical,
            alias,
            source,
            sum(counts.values()),
            tuple(sorted(counts.items(), key=lambda item: (-item[1], item[0]))),
        )
        for (canonical, alias, source), counts in found.items()
        if sum(counts.values()) >= minimum
    ]
    return sorted(conflicts, key=lambda conflict: (-conflict.tracks, conflict.canonical, conflict.alias))


def rename_category(db: LibraryDB, canonical: str, new_name: str) -> Category:
    """Renames in place, keeping the old name as an alias so tracks already
    tagged/filed under it still resolve."""
    old = taxonomy.get_category(canonical)
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("A category name can't be empty")
    if new_name == old.name:
        return old
    renamed = Category(old.family, new_name, old.aliases | {old.name})
    taxonomy.register(renamed)
    taxonomy.unregister(canonical)
    db.save_category(_stored(renamed))
    db.remove_category(canonical)
    return renamed


def merge_categories(db: LibraryDB, keep: str, absorb: str) -> Category:
    if keep == absorb:
        raise ValueError("Pick two different categories to merge")
    merged = taxonomy.merge_categories(keep, absorb)
    db.save_category(_stored(merged))
    db.remove_category(absorb)
    return merged


def delete_category(db: LibraryDB, canonical: str) -> None:
    taxonomy.get_category(canonical)
    taxonomy.unregister(canonical)
    db.remove_category(canonical)


# --- playlists -----------------------------------------------------------


def to_playlist_tracks(rows: Iterable[LibraryRow]) -> list[PlaylistTrack]:
    return [
        PlaylistTrack(identifier=row.path, category=row.category, bpm=row.bpm, camelot_key=row.camelot_key)
        for row in rows
    ]


def generate_playlist(
    rows: list[LibraryRow],
    seed_path: str | None = None,
    bpm_tolerance_pct: float = 6.0,
    same_category_only: bool = False,
) -> list[str]:
    """Issue #131's simple mode: with a seed, the seed followed by its
    compatible tracks (closest BPM first); without one, `rows` in the
    maintainer's default category -> BPM range -> key order."""
    tracks = to_playlist_tracks(row for row in rows if not row.missing)
    if seed_path is None:
        return [track.identifier for track in build_playlist_draft(tracks)]
    seed = next((track for track in tracks if track.identifier == seed_path), None)
    if seed is None:
        raise ValueError(f"Seed track is not in the candidate list: {seed_path}")
    compatible = find_compatible_tracks(seed, tracks, bpm_tolerance_pct, same_category_only)
    return [seed.identifier, *(track.identifier for track in compatible)]


def generate_playlist_path(
    rows: list[LibraryRow],
    start_path: str | None = None,
    direction: str = "up",
    bpm_tolerance_pct: float = 6.0,
    max_length: int | None = None,
) -> tuple[list[str], list[str]]:
    """Issue #191's path mode: `(path, leftovers)` -- the path in play
    order, then every track that couldn't be placed on it (including, with
    `max_length`, every track cut off past that length)."""
    tracks = to_playlist_tracks(row for row in rows if not row.missing)
    result = build_playlist_path(
        tracks, start_path, tolerance_pct=bpm_tolerance_pct, direction=direction, max_length=max_length
    )
    return [track.identifier for track in result.path], [track.identifier for track in result.leftovers]


# "Auto: mix path" dialog bounds (issue #211). 0 for the length means no limit.
MIX_PATH_TOLERANCE_RANGE = (0.5, 20.0)
MIX_PATH_MAX_LENGTH_LIMIT = 9999
_MIX_PATH_SETTING = "mix_path_options"


@dataclass(frozen=True)
class MixPathOptions:
    """The last "Auto: mix path" choices, remembered in the library index."""

    direction: str = "up"
    bpm_tolerance_pct: float = 6.0
    max_length: int | None = None

    def normalized(self) -> MixPathOptions:
        """Clamped to the dialog's bounds; anything unusable falls back to
        the default, so a stale or hand-edited value never breaks the dialog."""
        default = MixPathOptions()
        direction = self.direction if self.direction in PATH_DIRECTIONS else default.direction
        try:
            low, high = MIX_PATH_TOLERANCE_RANGE
            tolerance = min(max(float(self.bpm_tolerance_pct), low), high)
        except (TypeError, ValueError):
            tolerance = default.bpm_tolerance_pct
        length = self.max_length
        if isinstance(length, bool) or not isinstance(length, int) or length <= 0:
            length = None
        else:
            length = min(length, MIX_PATH_MAX_LENGTH_LIMIT)
        return MixPathOptions(direction, tolerance, length)


def load_mix_path_options(db: LibraryDB) -> MixPathOptions:
    stored = db.get_setting(_MIX_PATH_SETTING)
    if not isinstance(stored, dict):
        return MixPathOptions()
    default = MixPathOptions()
    return MixPathOptions(
        direction=stored.get("direction", default.direction),
        bpm_tolerance_pct=stored.get("bpm_tolerance_pct", default.bpm_tolerance_pct),
        max_length=stored.get("max_length"),
    ).normalized()


def save_mix_path_options(db: LibraryDB, options: MixPathOptions) -> None:
    options = options.normalized()
    db.set_setting(
        _MIX_PATH_SETTING,
        {
            "direction": options.direction,
            "bpm_tolerance_pct": options.bpm_tolerance_pct,
            "max_length": options.max_length,
        },
    )


def volume_root(path: str | os.PathLike[str]) -> Path:
    """The volume a path lives on: ``/Volumes/<name>`` for an external macOS
    drive, else the path's anchor (``/``, or ``C:\\`` on Windows)."""
    path = Path(path)
    parts = path.parts
    if len(parts) >= 3 and parts[0] == "/" and parts[1] == "Volumes":
        return Path("/", "Volumes", parts[2])
    return Path(path.anchor or "/")


def read_serato_crate(crate_path: str | os.PathLike[str]) -> list[str]:
    """A crate's tracks as absolute paths. Serato stores them relative to
    the root of the volume the crate itself lives on."""
    root = volume_root(Path(crate_path).resolve())
    paths = []
    for stored in parse_crate(crate_path):
        candidate = Path(stored)
        paths.append(str(candidate if candidate.is_absolute() else root / PurePosixPath(stored)))
    return paths


def export_serato_crate(crate_path: str | os.PathLike[str], track_paths: Iterable[str]) -> None:
    """Writes a new crate at exactly `crate_path`, storing each track
    relative to that crate's volume root the way Serato does."""
    root = volume_root(Path(crate_path).resolve().parent)
    stored = []
    for track_path in track_paths:
        path = Path(track_path)
        try:
            relative = path.relative_to(root)
        except ValueError:
            relative = path.relative_to(path.anchor) if path.anchor else path
        stored.append(relative.as_posix())
    write_crate_file(crate_path, stored)


def traktor_key_to_path(key: str) -> str:
    """Turns a Traktor playlist `PRIMARYKEY` (``VOLUME/:DIR/:FILE``) into a
    filesystem path. Prefers ``/Volumes/<VOLUME>/...`` when that exists (an
    external drive; on macOS the boot volume is a symlink there too, so
    `realpath` folds it back to ``/...``), else assumes the boot volume."""
    separator = key.find("/:")
    if separator < 0:
        return key
    volume, rest = key[:separator], key[separator:].replace("/:", "/")
    if volume:
        candidate = Path("/Volumes", volume, rest.lstrip("/"))
        if candidate.exists():
            return os.path.realpath(candidate)
    return rest


def read_traktor_playlists(nml_path: str | os.PathLike[str]) -> dict[str, list[str]]:
    return {
        name: [traktor_key_to_path(key) for key in keys] for name, keys in parse_traktor_playlists(nml_path).items()
    }


def boot_volume_name(volumes_dir: str | os.PathLike[str] = "/Volumes") -> str:
    """The name Traktor records as VOLUME for a path on the boot disk: on
    macOS the ``/Volumes`` entry that is a symlink back to ``/`` (real
    collection.nml: ``"Macintosh HD"``). ``""`` when there is none (not macOS)."""
    try:
        entries = sorted(Path(volumes_dir).iterdir())
    except OSError:
        return ""
    for entry in entries:
        if entry.is_symlink() and os.path.realpath(entry) == os.path.realpath("/"):
            return entry.name
    return ""


def traktor_location(track_path: str, volumes_dir: str | os.PathLike[str] = "/Volumes") -> tuple[str, str, str]:
    """``(VOLUME, DIR, FILE)`` as Traktor encodes them -- the inverse of
    `traktor_key_to_path`. ``/Volumes/<name>/...`` is that external volume;
    any other absolute POSIX path is on the boot volume. A Windows drive
    becomes ``"C:"`` (Traktor's Windows convention; not verified on a real
    Windows collection)."""
    path = Path(track_path)
    parts = path.parts
    if len(parts) >= 3 and parts[0] == "/" and parts[1] == "Volumes":
        volume, components = parts[2], parts[3:-1]
    elif path.drive:
        volume, components = path.drive, parts[1:-1]
    else:
        volume, components = boot_volume_name(volumes_dir), parts[1:-1]
    return volume, encode_nml_dir(components), path.name


def export_traktor_playlist(
    nml_path: str | os.PathLike[str],
    playlist_name: str,
    track_paths: Iterable[str],
    db: LibraryDB | None = None,
    volumes_dir: str | os.PathLike[str] = "/Volumes",
) -> None:
    """Writes a new single-playlist .nml at exactly `nml_path` for Traktor's
    Import Playlist. Titles/artists come from the metadata cache when `db`
    has them; Traktor re-reads tags on import either way."""
    tracks = []
    for track_path in track_paths:
        volume, directory, filename = traktor_location(track_path, volumes_dir)
        title = artist = ""
        record = db.get_track_by_path(track_path) if db is not None else None
        cached = db.get_cached_metadata(record.id) if record is not None else None
        if cached is not None:
            title, artist = cached[1].title or "", cached[1].artist or ""
        tracks.append(NmlExportTrack(volume, directory, filename, title, artist))
    write_playlist_nml(nml_path, playlist_name, tracks)


def export_rekordbox_xml(
    xml_path: str | os.PathLike[str],
    playlist_name: str,
    track_paths: Iterable[str],
    db: LibraryDB | None = None,
    product_version: str = "",
) -> None:
    """Writes a new rekordbox XML file at exactly `xml_path` holding one
    playlist (issue #441), for rekordbox's Imported Library. Tags come from
    the metadata cache when `db` has them; rekordbox's own library is never
    written."""
    from djmidi.library.rekordbox_xml import RekordboxXmlTrack, write_playlist_xml

    tracks = []
    for track_path in track_paths:
        record = db.get_track_by_path(track_path) if db is not None else None
        cached = db.get_cached_metadata(record.id) if record is not None else None
        meta = cached[1] if cached is not None else None
        tracks.append(
            RekordboxXmlTrack(
                track_path,
                name=(meta.title or "") if meta else "",
                artist=(meta.artist or "") if meta else "",
                album=(meta.album or "") if meta else "",
                genre=(meta.genre or "") if meta else "",
                bpm=meta.bpm if meta else None,
                tonality=(meta.key or "") if meta else "",
                total_time=meta.duration if meta else None,
            )
        )
    write_playlist_xml(xml_path, playlist_name, tracks, product_version)


def read_rekordbox_xml_playlists(xml_path: str | os.PathLike[str]) -> dict[str, list[str]]:
    """Playlists of a rekordbox XML file (issue #446), read-only."""
    from djmidi.library.rekordbox_xml import read_playlists

    return read_playlists(xml_path)


def read_rekordbox_any(path: str | os.PathLike[str]) -> dict[str, list[str]]:
    """A rekordbox XML file (``.xml``), rekordbox's own library (``master.db``,
    read from a copy) or a device export (``export.pdb``, or the newer
    OneLibrary ``exportLibrary.db``, read from a copy)."""
    if str(path).lower().endswith(".xml"):
        return read_rekordbox_xml_playlists(path)
    from djmidi.library import rekordbox_master

    if rekordbox_master.is_master_db(path):
        return rekordbox_master.read_library(path).playlists
    if rekordbox_master.is_onelibrary(path):
        root = rekordbox_device_root(path)
        playlists = rekordbox_master.read_library(path).playlists
        return {name: [str(root / p.lstrip("/")) for p in paths] for name, paths in playlists.items()}
    return read_rekordbox_playlists(path)


def rekordbox_device_root(export_path: str | os.PathLike[str]) -> Path:
    """The folder holding ``PIONEER/`` for a file in ``PIONEER/rekordbox``:
    device exports store track paths relative to it."""
    root = Path(export_path).parent
    if root.name.lower() == "rekordbox" and root.parent.name.upper() == "PIONEER":
        root = root.parent.parent
    return root


def read_rekordbox_playlists(pdb_path: str | os.PathLike[str]) -> dict[str, list[str]]:
    """Playlists of a Rekordbox device export. Track paths in `export.pdb`
    are relative to the device root, i.e. the folder holding ``PIONEER/``."""
    pdb_path = Path(pdb_path)
    device_root = rekordbox_device_root(pdb_path)
    tracks = {track.id: track for track in parse_export(pdb_path)}
    playlists: dict[str, list[str]] = {}
    for playlist in parse_rekordbox_playlists(pdb_path):
        if playlist.is_folder:
            continue
        paths = []
        for track_id in playlist.track_ids:
            track = tracks.get(track_id)
            if track is not None and track.file_path:
                paths.append(str(device_root / track.file_path.lstrip("/")))
        playlists[playlist.name] = paths
    return playlists
