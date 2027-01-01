"""The sample library: short sounds for pads, kept apart from the music tracks (Qt-free).

A sample is a short file played on a pad, usually without stems, as a punch
(one-shot) or a loop over a few beats. They live in their own folders and their
own tables, so they never mix with the tracks (no set statistics, no playlists of
tracks). Everything here is read-only towards the files: the app only reads their
header, and keeps its own notes (type, tags, favourite, how to play) in the index.

`classify` guesses a sample's type and shape from its name and folders, `Sample.pad_sound`
turns one into what a pad plays, `filter_samples` finds samples, and `iter_scan_samples`
indexes a folder a slice at a time (like `scanner.iter_scan_root`).
"""

from __future__ import annotations

import json
import queue
import re
import threading
import unicodedata
from collections.abc import Callable, Generator, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from mutagen import MutagenError

from djmidi.i18n import QT_TRANSLATE_NOOP
from djmidi.library.analysis import to_camelot
from djmidi.library.db import LibraryDB
from djmidi.library.metadata import read_metadata
from djmidi.library.scanner import iter_audio_files
from djmidi.sampler import DEFAULT_VOLUME, LOOP, ONE_SHOT, PadSound
from djmidi.sound_shape import Shape as SoundShape

# The sound families, with the words that name them in file and folder names.
KINDS: dict[str, tuple[str, ...]] = {
    "kick": ("kick", "kicks", "bd", "bassdrum", "bdrum", "grosse", "fussmaschine"),
    "snare": ("snare", "snares", "sd", "rimshot", "rim", "caisse", "schnarre"),
    "clap": ("clap", "claps", "snap", "claque", "claques", "claquement", "klatschen"),
    "hat": ("hat", "hats", "hihat", "hihats", "hh", "ohat", "chat", "openhat", "closedhat", "charley", "charleston"),
    "cymbal": ("cymbal", "crash", "ride", "splash", "cymbale", "cymbales", "becken"),
    "tom": ("tom", "toms"),
    "perc": ("perc", "percussion", "shaker", "conga", "bongo", "tambourine", "tamb", "cowbell", "clave", "block",
             "percu", "percus", "percussions", "tambourin", "maracas", "cloche", "rassel"),
    "bass": ("bass", "sub", "808", "reese", "basse", "basses"),
    "synth": ("synth", "pad", "lead", "chord", "chords", "stab", "pluck", "keys", "piano", "organ", "arp",
              "accord", "accords", "clavier", "claviers", "orgue", "akkord", "akkorde", "orgel", "klavier"),
    "vocal": ("vocal", "vocals", "vox", "voice", "acapella", "acappella", "shout", "chant", "speech", "scratch",
              "voix", "cri", "parole", "paroles", "gesang", "stimme", "gesprochen"),
    "drums": ("drum", "drums", "break", "breaks", "breakbeat", "beat", "beats", "kit", "batterie", "schlagzeug"),
    "ambience": ("ambient", "ambience", "atmos", "atmosphere", "texture", "nature", "field", "soundscape", "birds", "rain",
                 "ambiance", "ambiances", "pluie", "oiseaux", "vent", "atmosphare", "umgebung", "regen"),
    "fx": ("fx", "effect", "effects", "riser", "sweep", "impact", "noise", "siren", "horn", "laser", "downlifter", "uplifter", "whoosh", "foley",
           "effet", "effets", "bruitage", "sirene", "klaxon", "effekt", "effekte", "sirenen"),
}
OTHER = "other"
KIND_ORDER = (*KINDS, OTHER)

# Shown in the Samples tab (the keys above stay English: they are stored, never compared as text).
KIND_LABELS = {
    "kick": QT_TRANSLATE_NOOP("Samples", "Kick"),
    "snare": QT_TRANSLATE_NOOP("Samples", "Snare"),
    "clap": QT_TRANSLATE_NOOP("Samples", "Clap"),
    "hat": QT_TRANSLATE_NOOP("Samples", "Hat"),
    "cymbal": QT_TRANSLATE_NOOP("Samples", "Cymbal"),
    "tom": QT_TRANSLATE_NOOP("Samples", "Tom"),
    "perc": QT_TRANSLATE_NOOP("Samples", "Percussion"),
    "bass": QT_TRANSLATE_NOOP("Samples", "Bass"),
    "synth": QT_TRANSLATE_NOOP("Samples", "Synth"),
    "vocal": QT_TRANSLATE_NOOP("Samples", "Vocal"),
    "drums": QT_TRANSLATE_NOOP("Samples", "Drums"),
    "ambience": QT_TRANSLATE_NOOP("Samples", "Ambience"),
    "fx": QT_TRANSLATE_NOOP("Samples", "Effect"),
    OTHER: QT_TRANSLATE_NOOP("Samples", "Other"),
}

ONE_SHOT_SHAPE = "one-shot"
LOOP_SHAPE = "loop"
SHAPES = (ONE_SHOT_SHAPE, LOOP_SHAPE)
SHAPE_LABELS = {
    ONE_SHOT_SHAPE: QT_TRANSLATE_NOOP("Samples", "One-shot"),
    LOOP_SHAPE: QT_TRANSLATE_NOOP("Samples", "Loop"),
}

LOOP_WORDS = frozenset({"loop", "loops", "boucle", "boucles", "schleife", "schleifen"})
LOOP_BEAT_CHOICES = (1, 2, 4, 8, 16)
_LOOP_BEATS_TOLERANCE = 0.08  # a clip within 8 % of a whole number of beats is that long
_MIN_LOOP_SECONDS = 1.5  # a clip with a tempo that is shorter than this is a hit, not a loop

_WORD = re.compile(r"[A-Za-z]+|\d+")
_BPM_IN_NAME = re.compile(r"(?<!\d)(\d{2,3}(?:[.,]\d)?)\s*[-_ ]?bpm", re.IGNORECASE)
_KEY_IN_NAME = re.compile(r"(?<![A-Za-z0-9#])([A-G][#b]?)[-_ ]?(minor|major|min|maj|m)(?![A-Za-z0-9])")


def _tokens(text: str) -> list[str]:
    """Lower-case words of a name: ``Kick_Heavy-01`` -> kick, heavy, 01 (digits kept apart from letters)."""
    folded = unicodedata.normalize("NFKD", text)  # "Sirène" -> "Sirene": accents never split a word
    return [word.lower() for word in _WORD.findall("".join(c for c in folded if not unicodedata.combining(c)))]


def bpm_in_name(name: str) -> float | None:
    """A tempo written in a file name ("Dub Loop 140 bpm.wav"): only when it says bpm."""
    match = _BPM_IN_NAME.search(name)
    if not match:
        return None
    bpm = float(match.group(1).replace(",", "."))
    return bpm if 40 <= bpm <= 250 else None


def key_in_name(name: str) -> str | None:
    """A key written in a file name with its quality ("Pad Cm", "F#min"): a bare note letter is never read as a key."""
    match = _KEY_IN_NAME.search(name)
    if not match:
        return None
    note, quality = match.groups()
    key = f"{note[0].upper()}{note[1:]}{'m' if quality.lower() in ('m', 'min', 'minor') else ''}"
    return key if to_camelot(key) else None


def classify(name: str, folders: Iterable[str] = (), duration: float | None = None, bpm: float | None = None) -> tuple[str, str]:
    """Guess ``(kind, shape)`` from a file name, the folders it sits in and its length.

    The name wins over the folders ("Drums/Kick 01" is a kick; "Kick/Snare 3" a snare). The
    shape is a loop when the name says so, or when the clip has a tempo and lasts long enough."""
    name_words = _tokens(name)
    kind = _kind_of(name_words)
    if kind == OTHER:
        for folder in reversed(list(folders)):
            kind = _kind_of(_tokens(folder))
            if kind != OTHER:
                break
    folder_words = {word for folder in folders for word in _tokens(folder)}
    is_loop = any(word in LOOP_WORDS for word in (*name_words, *folder_words))
    if not is_loop and bpm and duration and duration >= _MIN_LOOP_SECONDS:
        is_loop = True
    return kind, LOOP_SHAPE if is_loop else ONE_SHOT_SHAPE


def _kind_of(words: list[str]) -> str:
    """The kind named by the first word that names one ("Vocal Stab" is a vocal, "Stab Vocal" a synth)."""
    for word in words:
        for kind, names in KINDS.items():
            if word in names:
                return kind
    # run together: "kickdrum", "hihat01"
    joined = "".join(words)
    best = (len(joined) + 1, OTHER)
    for kind, names in KINDS.items():
        for name in names:
            position = joined.find(name) if len(name) >= 4 else -1
            if 0 <= position < best[0]:
                best = (position, kind)
    return best[1]


def default_mode(shape: str) -> str:
    """How a sample is played when nothing else is said: a loop loops, a hit is played once."""
    return LOOP if shape == LOOP_SHAPE else ONE_SHOT


def loop_beats_for(duration: float | None, bpm: float | None) -> int | None:
    """How many beats a clip lasts at its tempo (1, 2, 4, 8 or 16) when that is a clean count, else None."""
    if not duration or not bpm or duration <= 0 or bpm <= 0:
        return None
    beats = duration * bpm / 60.0
    best = min(LOOP_BEAT_CHOICES, key=lambda choice: abs(choice - beats))
    return best if abs(best - beats) <= best * _LOOP_BEATS_TOLERANCE else None


def pack_of(path: Path, root: Path) -> str:
    """The pack a sample belongs to: the first folder under its root, else the root's own name."""
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return path.parent.name
    return parts[0] if len(parts) > 1 else root.name


def split_tags(text: str) -> list[str]:
    """Free tags typed as ``reggae, dub  tek`` (commas or spaces), lower-case, no duplicates, in order."""
    seen: list[str] = []
    for word in re.split(r"[,;\s]+", text.lower()):
        word = word.strip("#")
        if word and word not in seen:
            seen.append(word)
    return seen


@dataclass
class Sample:
    id: int
    root_id: int
    path: str
    size: int = 0
    mtime: float = 0.0
    missing: bool = False
    kind: str = OTHER
    shape: str = ONE_SHOT_SHAPE
    bpm: float | None = None
    key: str | None = None
    duration: float | None = None
    pack: str = ""
    tags: str = ""  # space-separated, see `split_tags`
    favourite: bool = False
    mode: str = ""  # "" = the shape's usual one (`default_mode`)
    volume: int = DEFAULT_VOLUME
    start: float = 0.0  # where it begins, in seconds
    end: float | None = None  # where it stops, None = its end
    loop_beats: int | None = None  # a loop's length in beats (the loop is cut to it), None = the whole clip
    locked: bool = False  # the DJ corrected type/shape/tempo/key: a rescan leaves them alone
    sound: SoundShape = field(default_factory=SoundShape)  # its equaliser, filter, pitch, echo… (Shape the sound)

    @property
    def name(self) -> str:
        return Path(self.path).stem

    @property
    def tag_list(self) -> list[str]:
        return split_tags(self.tags)

    @property
    def play_mode(self) -> str:
        return self.mode or default_mode(self.shape)

    @property
    def camelot(self) -> str | None:
        return to_camelot(self.key)

    @property
    def play_end(self) -> float | None:
        """Where it stops: the end the DJ set, else a loop cut to its length in beats at its tempo, else its end."""
        if self.end is not None and self.end > self.start:
            return self.end
        if self.loop_beats and self.bpm:
            return self.start + self.loop_beats * 60.0 / self.bpm
        return None

    def pad_sound(self) -> PadSound:
        """What a pad plays for this sample: its file, its usual mode, its volume and the part to play."""
        return PadSound(self.path, self.play_mode, self.volume, start=self.start, end=self.play_end, shape=self.sound)


@dataclass
class SampleFilter:
    text: str = ""
    kind: str = ""
    shape: str = ""
    pack: str = ""
    tag: str = ""
    key: str = ""  # a Camelot code or a note: matches the same key and its mixing neighbours
    bpm_min: float | None = None
    bpm_max: float | None = None
    favourites: bool = False
    include_missing: bool = False
    _words: list[str] = field(default_factory=list, repr=False, compare=False)


def filter_samples(samples: Iterable[Sample], criteria: SampleFilter) -> list[Sample]:
    """The samples that match every given criterion (empty ones are ignored)."""
    words = [word for word in _tokens(criteria.text)]
    wanted_key = to_camelot(criteria.key) if criteria.key else None
    tag = criteria.tag.lower().strip("#")
    found = []
    for sample in samples:
        if sample.missing and not criteria.include_missing:
            continue
        if criteria.kind and sample.kind != criteria.kind:
            continue
        if criteria.shape and sample.shape != criteria.shape:
            continue
        if criteria.pack and sample.pack != criteria.pack:
            continue
        if criteria.favourites and not sample.favourite:
            continue
        if tag and tag not in sample.tag_list:
            continue
        if criteria.bpm_min is not None and (sample.bpm is None or sample.bpm < criteria.bpm_min):
            continue
        if criteria.bpm_max is not None and (sample.bpm is None or sample.bpm > criteria.bpm_max):
            continue
        if wanted_key and not _keys_mix(sample.camelot, wanted_key):
            continue
        if words:
            haystack = " ".join([*_tokens(sample.name), *_tokens(sample.pack), *sample.tag_list, sample.kind])
            if not all(word in haystack for word in words):
                continue
        found.append(sample)
    return found


def _keys_mix(sample_key: str | None, wanted: str) -> bool:
    """The same Camelot key, the relative major/minor, or a step either way round the wheel."""
    if not sample_key:
        return False
    number, letter = int(sample_key[:-1]), sample_key[-1]
    want_number, want_letter = int(wanted[:-1]), wanted[-1]
    if letter == want_letter:
        return (number - want_number) % 12 in (0, 1, 11)
    return number == want_number


def packs_of(samples: Iterable[Sample]) -> list[str]:
    return sorted({sample.pack for sample in samples if sample.pack}, key=str.lower)


def tags_of(samples: Iterable[Sample]) -> list[str]:
    return sorted({tag for sample in samples for tag in sample.tag_list})


_COLUMNS = (
    "id, root_id, path, size, mtime, missing, kind, shape, bpm, key, duration, pack, tags, favourite, "
    "mode, volume, start_s, end_s, loop_beats, locked, sound"
)
# What the DJ may change on a sample (`SampleStore.update`); the rest is read from the file.
EDITABLE = frozenset(
    {"kind", "shape", "bpm", "key", "tags", "favourite", "mode", "volume", "start_s", "end_s", "loop_beats", "pack", "sound"}
)
_FACTS_THE_DJ_CORRECTS = ("kind", "shape", "bpm", "key", "loop_beats")  # a loop length the DJ chose is kept too


def _sample_from_row(row: tuple) -> Sample:
    return Sample(
        id=row[0], root_id=row[1], path=row[2], size=row[3], mtime=row[4], missing=bool(row[5]),
        kind=row[6], shape=row[7], bpm=row[8], key=row[9], duration=row[10], pack=row[11] or "",
        tags=row[12] or "", favourite=bool(row[13]), mode=row[14] or "", volume=row[15],
        start=row[16] or 0.0, end=row[17], loop_beats=row[18], locked=bool(row[19]), sound=_shape_of(row[20]),
    )


def _shape_of(text: object) -> SoundShape:
    if not isinstance(text, str) or not text:
        return SoundShape()
    try:
        return SoundShape.from_dict(json.loads(text))
    except ValueError:
        return SoundShape()


def shape_text(shape: SoundShape) -> str:
    """How a sample's sound shape is kept in the library ("" = plain)."""
    return "" if shape.plain else json.dumps(shape.to_dict(), sort_keys=True)


@dataclass
class SampleRoot:
    id: int
    path: str


class SampleStore:
    """The samples of a `LibraryDB`: folders, files and what the DJ noted about each."""

    def __init__(self, db: LibraryDB) -> None:
        self._db = db
        self._conn = db.connection

    def add_root(self, path: str | Path) -> SampleRoot:
        text = str(path)
        self._conn.execute("INSERT OR IGNORE INTO sample_roots (path) VALUES (?)", (text,))
        self._conn.commit()
        row = self._conn.execute("SELECT id FROM sample_roots WHERE path = ?", (text,)).fetchone()
        return SampleRoot(id=row[0], path=text)

    def list_roots(self) -> list[SampleRoot]:
        rows = self._conn.execute("SELECT id, path FROM sample_roots ORDER BY path").fetchall()
        return [SampleRoot(id=r[0], path=r[1]) for r in rows]

    def remove_root(self, root_id: int) -> None:
        """Forget a folder and its samples' notes (the files are never touched)."""
        self._conn.execute("DELETE FROM samples WHERE root_id = ?", (root_id,))
        self._conn.execute("DELETE FROM sample_roots WHERE id = ?", (root_id,))
        self._conn.commit()

    def upsert(
        self, root_id: int, path: str, size: int, mtime: float, facts: dict[str, object], existing: Sample | None = None
    ) -> None:
        """Add a file or refresh a changed one. A sample the DJ corrected keeps its type, shape, tempo and key."""
        if existing is not None and existing.locked:
            facts = {key: value for key, value in facts.items() if key not in _FACTS_THE_DJ_CORRECTS}
        if existing is None:
            self._conn.execute(
                "INSERT INTO samples (root_id, path, size, mtime, missing, kind, shape, bpm, key, duration, pack, loop_beats) "
                "VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)",
                (root_id, path, size, mtime, facts["kind"], facts["shape"], facts["bpm"], facts["key"],
                 facts["duration"], facts["pack"], facts["loop_beats"]),
            )
            return
        columns = ", ".join(f"{name} = ?" for name in facts)
        self._conn.execute(
            f"UPDATE samples SET size = ?, mtime = ?, missing = 0, {columns} WHERE id = ?",
            (size, mtime, *facts.values(), existing.id),
        )

    def mark_missing_except(self, root_id: int, seen_paths: Iterable[str]) -> int:
        """Flag the files of a folder that are gone; the row, and what the DJ noted, stays."""
        seen = set(seen_paths)
        rows = self._conn.execute("SELECT id, path FROM samples WHERE root_id = ? AND missing = 0", (root_id,)).fetchall()
        gone = [row[0] for row in rows if row[1] not in seen]
        for sample_id in gone:
            self._conn.execute("UPDATE samples SET missing = 1 WHERE id = ?", (sample_id,))
        self._conn.commit()
        return len(gone)

    def list(self, root_id: int | None = None) -> list[Sample]:
        query = f"SELECT {_COLUMNS} FROM samples"
        params: tuple = ()
        if root_id is not None:
            query += " WHERE root_id = ?"
            params = (root_id,)
        rows = self._conn.execute(query + " ORDER BY pack COLLATE NOCASE, path COLLATE NOCASE", params).fetchall()
        return [_sample_from_row(row) for row in rows]

    def get(self, sample_id: int) -> Sample | None:
        row = self._conn.execute(f"SELECT {_COLUMNS} FROM samples WHERE id = ?", (sample_id,)).fetchone()
        return _sample_from_row(row) if row else None

    def get_by_path(self, path: str | Path) -> Sample | None:
        row = self._conn.execute(f"SELECT {_COLUMNS} FROM samples WHERE path = ?", (str(path),)).fetchone()
        return _sample_from_row(row) if row else None

    def update(self, sample_id: int, **changes: object) -> None:
        """Change what the DJ noted (`EDITABLE`). Correcting a type, shape, tempo or key locks it against a rescan."""
        unknown = set(changes) - EDITABLE
        if unknown:
            raise ValueError(f"not an editable sample field: {sorted(unknown)}")
        if not changes:
            return
        values = dict(changes)
        if "tags" in values:
            values["tags"] = " ".join(split_tags(str(values["tags"])))
        if "favourite" in values:
            values["favourite"] = int(bool(values["favourite"]))
        if isinstance(values.get("sound"), SoundShape):
            values["sound"] = shape_text(values["sound"])
        assignments = ", ".join(f"{name} = ?" for name in values)
        lock = ", locked = 1" if any(name in _FACTS_THE_DJ_CORRECTS for name in values) else ""
        self._conn.execute(f"UPDATE samples SET {assignments}{lock} WHERE id = ?", (*values.values(), sample_id))
        self._conn.commit()


@dataclass
class SampleScanResult:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    missing: int = 0


def iter_scan_samples(root_path: str | Path, db: LibraryDB) -> Generator[int, None, SampleScanResult]:
    """Index every audio file under a samples folder, a file at a time (yields the running count).

    Reads only each new or changed file's header (length, and a tempo or key tag if it has one);
    what the DJ set (tags, favourite, how it plays, a corrected type) is never overwritten."""
    root_path = Path(root_path)
    store = SampleStore(db)
    root = store.add_root(root_path)
    result = SampleScanResult()
    seen: list[str] = []
    for count, file_path in enumerate(iter_audio_files(root_path), start=1):
        path = str(file_path)
        seen.append(path)
        stat = file_path.stat()
        existing = store.get_by_path(path)
        if existing and not existing.missing and existing.size == stat.st_size and existing.mtime == stat.st_mtime:
            result.unchanged += 1
            yield count
            continue
        result.added += 0 if existing else 1
        result.updated += 1 if existing else 0
        store.upsert(root.id, path, stat.st_size, stat.st_mtime, _read_facts(file_path, root_path), existing)
        yield count
    db.commit()
    result.missing = store.mark_missing_except(root.id, seen)
    return result


def add_file(db: LibraryDB, path: str | Path) -> Sample | None:
    """One file into the library at once (a loop just saved): its folder becomes a samples folder when it
    isn't under one, the file is read like in a scan. The sample, None when the file is gone."""
    file_path = Path(path)
    if not file_path.is_file():
        return None
    store = SampleStore(db)
    roots = [r for r in store.list_roots() if file_path.is_relative_to(r.path)]
    root = max(roots, key=lambda r: len(r.path)) if roots else store.add_root(file_path.parent)
    stat = file_path.stat()
    existing = store.get_by_path(str(file_path))
    store.upsert(root.id, str(file_path), stat.st_size, stat.st_mtime, _read_facts(file_path, Path(root.path)), existing)
    db.commit()
    return store.get_by_path(str(file_path))


def _read_facts(path: Path, root: Path) -> dict[str, object]:
    try:
        meta = read_metadata(path)
    except (MutagenError, OSError):  # an unreadable or truncated file is still a sample, just without facts
        meta = None
    duration = meta.duration if meta else None
    bpm = (meta.bpm if meta and meta.bpm else None) or bpm_in_name(path.stem)
    key = (meta.key if meta and meta.key and to_camelot(meta.key) else None) or key_in_name(path.stem)
    try:
        folders = path.relative_to(root).parts[:-1]
    except ValueError:
        folders = ()
    kind, shape = classify(path.stem, [root.name, *folders], duration, bpm)
    return {
        "kind": kind,
        "shape": shape,
        "bpm": bpm,
        "key": key,
        "duration": duration,
        "pack": pack_of(path, root),
        "loop_beats": loop_beats_for(duration, bpm) if shape == LOOP_SHAPE else None,
    }


@dataclass(frozen=True)
class ReadSample:
    """One audio file the reader went through: `facts` is None when it hasn't changed since the last scan."""

    path: str
    size: int
    mtime: float
    facts: dict[str, object] | None


class SampleFolderReader:
    """Reads a samples folder on a background thread, so a slow disk (an external drive, iCloud files not
    downloaded yet) never freezes the window. It only touches files, never the database: the window takes
    each `ReadSample` from `results` and stores it. `total` is None while the files are still being counted
    (`found` so far), then the number of audio files."""

    def __init__(self, root_path: str | Path, known: dict[str, tuple[int, float]]) -> None:
        self.root_path = Path(root_path)
        self._known = dict(known)  # path -> (size, mtime) of the samples already indexed and present
        self.results: queue.SimpleQueue[ReadSample] = queue.SimpleQueue()
        self.found = 0
        self.total: int | None = None
        self.error: Exception | None = None
        self._stop = threading.Event()
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sample-scan", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    @property
    def done(self) -> bool:
        return self._done.is_set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._done.wait(timeout)

    def _run(self) -> None:
        try:
            files: list[Path] = []
            for file_path in iter_audio_files(self.root_path):
                if self._stop.is_set():
                    return
                files.append(file_path)
                self.found = len(files)
            self.total = len(files)
            for file_path in files:
                if self._stop.is_set():
                    return
                try:
                    stat = file_path.stat()
                except OSError:  # gone since it was counted
                    continue
                unchanged = self._known.get(str(file_path)) == (stat.st_size, stat.st_mtime)
                facts = None if unchanged else _read_facts(file_path, self.root_path)
                self.results.put(ReadSample(str(file_path), stat.st_size, stat.st_mtime, facts))
        except Exception as error:  # noqa: BLE001 - reported by the window, never a crash on the scan thread
            self.error = error
        finally:
            self._done.set()


def scan_samples(
    root_path: str | Path, db: LibraryDB, progress_callback: Callable[[int], None] | None = None
) -> SampleScanResult:
    steps = iter_scan_samples(root_path, db)
    while True:
        try:
            count = next(steps)
        except StopIteration as done:
            return done.value
        if progress_callback is not None:
            progress_callback(count)
