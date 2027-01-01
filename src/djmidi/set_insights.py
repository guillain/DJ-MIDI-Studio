"""What the tracks of the recorded sets say: styles, a timeline with its gaps, two sets side by side,
every track played across all sets and what usually follows it, alerts after a live, the matching audio
recording, and a one-page report.

Qt-free. Reads each set's ``.tracks.jsonl`` and ``.events.jsonl`` (small files), the DJ's library index
read-only (BPM, key, genre of the files played) and the WAV headers of Serato's recordings; writes nothing.
Times in a timeline are seconds from the first track.
"""

from __future__ import annotations

import itertools
import json
import re
import sqlite3
import wave
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from djmidi import set_analysis as _set_analysis
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate
from djmidi.session_recorder import EVENTS_SUFFIX, TRACKS_SUFFIX, companion
from djmidi.set_analysis import SetAnalysis
from djmidi.set_catalogue import SetEntry
from djmidi.taxonomy import resolve_category

DEFAULT_TRACK_S = 240.0  # when a track's length is unknown
GAP_MIN_S = 30.0  # nothing playing for this long is a gap in the mix
LONG_GAP_S = 120.0  # a gap this long is worth an alert
STYLE_SHARE_MIN = 0.15  # a style that fills this much of the set is suggested as a tag
AUDIO_FOLDER_NAME = "Recording"  # Serato keeps its audio recordings in ~/Music/_Serato_/Recording
_FOLDER_NOISE = re.compile(r"[_\-]+")

_NOT_RECORDED = QT_TRANSLATE_NOOP(
    "SetInsights", "What the DJ software sent was not recorded (the virtual monitor port was not open)."
)
_NO_TRACKS = QT_TRANSLATE_NOOP("SetInsights", "No track was recorded: the DJ software's history could not be read.")
_ONLY_VIRTUAL = QT_TRANSLATE_NOOP("SetInsights", "Only the virtual MIDI buses were open when the recording started.")
_MISSING = QT_TRANSLATE_NOOP("SetInsights", "{device} was plugged in during the previous set and not in this one.")
_LOST = QT_TRANSLATE_NOOP("SetInsights", "{port} disappeared during the set (cable or hub?).")
_GAP = QT_TRANSLATE_NOOP("SetInsights", "{minutes} min with no track playing, at minute {at}.")


@dataclass(frozen=True)
class Play:
    t: float  # the recording's clock
    wall: float | None  # Unix time
    title: str
    artist: str = ""
    path: str = ""
    deck: int | None = None
    duration: float | None = None

    @property
    def key(self) -> str:
        """What tells two plays of the same track apart from the others."""
        return self.path or f"{self.artist}\u0000{self.title}"

    @property
    def label(self) -> str:
        return f"{self.artist} – {self.title}" if self.artist else self.title


@dataclass(frozen=True)
class TrackFacts:
    bpm: float | None = None
    key: str | None = None
    genre: str | None = None


Facts = Callable[[str], TrackFacts | None]


def no_facts(_path: str) -> TrackFacts | None:
    return None


# --- reading a set ------------------------------------------------------------


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def load_plays(recording: Path) -> list[Play]:
    """The tracks played in a recording, in time order: a load replaced on its deck within ``TRIED_S`` was
    tried, not played, and is left out. Empty when the set has no tracks file."""
    plays: list[Play] = []
    try:
        lines = companion(recording, TRACKS_SUFFIX).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        t = _number(row.get("t")) if isinstance(row, dict) else None
        if t is None or not row.get("title"):
            continue
        deck = row.get("deck")
        plays.append(
            Play(
                t=t,
                wall=_number(row.get("wall")),
                title=str(row["title"]),
                artist=str(row.get("artist") or ""),
                path=str(row.get("path") or ""),
                deck=deck if isinstance(deck, int) and not isinstance(deck, bool) else None,
                duration=_number(row.get("duration")),
            )
        )
    plays.sort(key=lambda play: play.t)
    kept = []
    for index, play in enumerate(plays):
        replaced = next(
            (later.t - play.t for later in plays[index + 1 :] if play.deck is not None and later.deck == play.deck), None
        )
        if replaced is None or replaced >= _set_analysis.TRIED_S:
            kept.append(play)
    return kept


def load_events(recording: Path) -> list[dict[str, object]]:
    try:
        lines = companion(recording, EVENTS_SUFFIX).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


# --- the library's facts about the files played ----------------------------------


def library_facts(db_path: str | Path, paths: Iterable[str]) -> dict[str, TrackFacts]:
    """BPM, key and genre of ``paths`` from the library index (tags first, else the analysis estimate),
    opened read-only. Empty when there is no index or it can't be read."""
    wanted = sorted({path for path in paths if path})
    db_path = Path(db_path)
    if not wanted or not db_path.is_file():
        return {}
    found: dict[str, TrackFacts] = {}
    try:
        connection = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error:
        return {}
    try:
        for start in range(0, len(wanted), 400):
            chunk = wanted[start : start + 400]
            marks = ",".join("?" * len(chunk))
            query = (
                "SELECT t.path, m.genre, m.bpm, m.key, a.bpm, a.key FROM tracks t "
                "LEFT JOIN track_metadata m ON m.track_id = t.id "
                "LEFT JOIN analysis_suggestions a ON a.track_id = t.id "
                f"WHERE t.path IN ({marks})"
            )
            for path, genre, bpm, key, est_bpm, est_key in connection.execute(query, chunk):
                found[path] = TrackFacts(
                    bpm=bpm or est_bpm or None, key=(key or est_key or None), genre=(genre or None)
                )
    except sqlite3.Error:
        return found
    finally:
        connection.close()
    return found


def facts_loader(db_path: str | Path | None) -> Callable[[Iterable[Play]], Facts]:
    """What the GUI hands the dialogs: given the plays about to be shown, the facts of their files from the
    library index at ``db_path`` (none when there is no index)."""

    def load(plays: Iterable[Play]) -> Facts:
        if db_path is None:
            return no_facts
        return library_facts(db_path, (play.path for play in plays)).get

    return load


def sets_with_plays(entries: Iterable[SetEntry]) -> list[SetPlays]:
    """The tracks of every set that has any, as the index and the transitions want them."""
    result = []
    for entry in entries:
        plays = load_plays(entry.path)
        if plays:
            result.append(SetPlays(entry.name, entry.started, plays))
    return result


# --- styles ---------------------------------------------------------------------------


def style_of(play: Play, facts: Facts = no_facts) -> str:
    """The style of a track, as a guess to suggest tags from: the library's category when the genre tag or
    the folder matches one exactly (or by an alias; never a fuzzy match), else the genre tag as written,
    else the name of the folder (`…/Tek/Hard_Tek/x.mp3` → "Hard Tek"), "" when none is known."""
    info = facts(play.path) if play.path else None
    genre = " ".join(info.genre.split()) if info is not None and info.genre else ""
    folder = Path(play.path).parent.name if play.path else ""
    if genre or folder:
        match = resolve_category(genre or None, folder_hint=folder or None)
        if match.confidence in ("exact", "alias") and match.category is not None:
            return match.category.name
    return genre or _FOLDER_NOISE.sub(" ", folder).strip()


def _length(play: Play) -> float:
    return play.duration if play.duration and play.duration > 0 else DEFAULT_TRACK_S


def style_shares(plays: Sequence[Play], facts: Facts = no_facts) -> list[tuple[str, float]]:
    """Each style and the share of the set's track time it fills, biggest first (unknown styles left out)."""
    time_by_style: defaultdict[str, float] = defaultdict(float)
    for play in plays:
        style = style_of(play, facts)
        if style:
            time_by_style[style] += _length(play)
    total = sum(time_by_style.values())
    if not total:
        return []
    ranked = sorted(time_by_style.items(), key=lambda item: (-item[1], item[0].casefold()))
    return [(style, seconds / total) for style, seconds in ranked]


def suggested_tags(plays: Sequence[Play], facts: Facts = no_facts, limit: int = 3) -> list[str]:
    return [style for style, share in style_shares(plays, facts)[:limit] if share >= STYLE_SHARE_MIN]


# --- the timeline -------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    start_s: float
    end_s: float
    deck: int | None
    label: str
    bpm: float | None
    style: str


@dataclass(frozen=True)
class Gap:
    start_s: float
    end_s: float

    @property
    def length_s(self) -> float:
        return self.end_s - self.start_s


@dataclass(frozen=True)
class Timeline:
    segments: list[Segment] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    length_s: float = 0.0


def timeline(plays: Sequence[Play], facts: Facts = no_facts) -> Timeline:
    """Each track from its load to its end (its length, or the next load on its deck, whichever comes
    first) and the stretches where nothing played for ``GAP_MIN_S`` or more."""
    if not plays:
        return Timeline()
    start = plays[0].t
    segments = []
    for index, play in enumerate(plays):
        end = play.t + _length(play)
        for later in plays[index + 1 :]:
            if play.deck is not None and later.deck == play.deck:
                end = min(end, later.t)
                break
        info = facts(play.path) if play.path else None
        segments.append(
            Segment(play.t - start, end - start, play.deck, play.label, info.bpm if info else None, style_of(play, facts))
        )
    gaps = []
    covered = max(segments[0].end_s, 0.0)
    for segment in segments[1:]:
        if segment.start_s - covered >= GAP_MIN_S:
            gaps.append(Gap(covered, segment.start_s))
        covered = max(covered, segment.end_s)
    return Timeline(segments, gaps, covered)


# --- two sets side by side -------------------------------------------------------------


@dataclass(frozen=True)
class SetSummary:
    name: str
    tracks: int
    minutes_per_track: float | None
    mean_bpm: float | None
    styles: list[tuple[str, float]]
    gaps: int
    duration_s: float | None


def summarise(name: str, plays: Sequence[Play], facts: Facts = no_facts, duration_s: float | None = None) -> SetSummary:
    line = timeline(plays, facts)
    bpms = [segment.bpm for segment in line.segments if segment.bpm]
    span = plays[-1].t - plays[0].t if len(plays) > 1 else None
    return SetSummary(
        name=name,
        tracks=len(plays),
        minutes_per_track=span / (len(plays) - 1) / 60 if span else None,
        mean_bpm=sum(bpms) / len(bpms) if bpms else None,
        styles=style_shares(plays, facts),
        gaps=len(line.gaps),
        duration_s=duration_s,
    )


@dataclass(frozen=True)
class Comparison:
    a: SetSummary
    b: SetSummary
    common: list[tuple[str, int, int]]  # label, plays in a, plays in b
    only_a: int
    only_b: int


def compare(
    a: tuple[str, Sequence[Play], float | None],
    b: tuple[str, Sequence[Play], float | None],
    facts: Facts = no_facts,
) -> Comparison:
    count_a, count_b = Counter(play.key for play in a[1]), Counter(play.key for play in b[1])
    label = {play.key: play.label for play in (*a[1], *b[1])}
    common = sorted(
        ((label[key], count_a[key], count_b[key]) for key in count_a.keys() & count_b.keys()),
        key=lambda row: (-(row[1] + row[2]), row[0]),
    )
    return Comparison(
        summarise(a[0], a[1], facts, a[2]),
        summarise(b[0], b[1], facts, b[2]),
        common,
        len(count_a.keys() - count_b.keys()),
        len(count_b.keys() - count_a.keys()),
    )


# --- every track, across the sets ---------------------------------------------------------


@dataclass(frozen=True)
class SetPlays:
    name: str
    started: datetime | None
    plays: Sequence[Play]


@dataclass(frozen=True)
class TrackStat:
    key: str
    label: str
    path: str
    plays: int
    sets: int
    first: datetime | None
    last: datetime | None


def track_index(sets: Iterable[SetPlays]) -> list[TrackStat]:
    """Every track played, with how often, in how many sets and when last; most played first."""
    plays: Counter[str] = Counter()
    in_sets: dict[str, set[str]] = defaultdict(set)
    label: dict[str, str] = {}
    path: dict[str, str] = {}
    first: dict[str, datetime] = {}
    last: dict[str, datetime] = {}
    for one in sets:
        for play in one.plays:
            plays[play.key] += 1
            in_sets[play.key].add(one.name)
            label.setdefault(play.key, play.label)
            path.setdefault(play.key, play.path)
            if one.started is not None:
                first[play.key] = min(first.get(play.key, one.started), one.started)
                last[play.key] = max(last.get(play.key, one.started), one.started)
    stats = [
        TrackStat(key, label[key], path[key], count, len(in_sets[key]), first.get(key), last.get(key))
        for key, count in plays.items()
    ]
    return sorted(stats, key=lambda stat: (-stat.plays, stat.label.casefold()))


def transitions(sets: Iterable[SetPlays]) -> Counter[tuple[str, str]]:
    """How often one track was followed by another, from the tracks of every set in play order."""
    pairs: Counter[tuple[str, str]] = Counter()
    for one in sets:
        keys = [play.key for play in one.plays]
        for before, after in itertools.pairwise(keys):
            if before != after:
                pairs[(before, after)] += 1
    return pairs


def followed_by(
    key: str, pairs: Counter[tuple[str, str]], labels: dict[str, str], limit: int = 8
) -> list[tuple[str, int]]:
    """What came after ``key`` in the past sets, most often first: where to go from this track."""
    rows = [(labels.get(after, after), count) for (before, after), count in pairs.items() if before == key]
    return sorted(rows, key=lambda row: (-row[1], row[0].casefold()))[:limit]


FITS_TOLERANCE_PCT = 6.0  # the BPM gap a mix may bridge, as the set preparation's style blend uses


@dataclass(frozen=True)
class Fit:
    """A track of the past sets that would mix after the selected one."""

    key: str
    label: str
    bpm: float
    camelot: str | None
    ratio: float  # 1.0 same tempo, 2.0 double, 0.5 half
    key_ok: bool | None  # None when a key is unknown


def also_fits(
    key: str,
    stats: Sequence[TrackStat],
    facts: Facts,
    exclude: Iterable[str] = (),
    limit: int = 8,
    tolerance_pct: float = FITS_TOLERANCE_PCT,
) -> list[Fit]:
    """The tracks of the past sets that fit after ``key`` by BPM (same, double or half tempo, within
    ``tolerance_pct``, the set preparation's by default) and by key (never a key clash; unknown keys after the matching ones), closest first.
    ``exclude`` (what already followed it) is left out. Empty when the track's BPM is unknown."""
    from djmidi.library.analysis import to_camelot
    from djmidi.library.style_blend import SWITCH_RATIOS, BlendTrack, link, link_cost

    def blend_track(stat: TrackStat) -> BlendTrack | None:
        known = facts(stat.path) if stat.path else None
        if known is None or not known.bpm or known.bpm <= 0:
            return None
        return BlendTrack(stat.key, float(known.bpm), "", to_camelot(known.key))

    by_key = {stat.key: stat for stat in stats}
    seed = by_key.get(key)
    before = blend_track(seed) if seed is not None else None
    if before is None:
        return []
    skipped = {key, *exclude}
    found: list[tuple[float, Fit]] = []
    for stat in stats:
        if stat.key in skipped:
            continue
        after = blend_track(stat)
        if after is None:
            continue
        joined = link(before, after, tolerance_pct, SWITCH_RATIOS)
        if joined is None or joined.key_ok is False:
            continue
        fit = Fit(stat.key, stat.label, after.bpm, after.camelot_key, joined.ratio, joined.key_ok)
        found.append((link_cost(joined, tolerance_pct), fit))
    found.sort(key=lambda pair: (pair[0], pair[1].label.casefold()))
    return [fit for _, fit in found[:limit]]


@dataclass(frozen=True)
class ControlUse:
    """One control and how often it was used in two sets (presses, or moves for a knob or fader)."""

    name: str
    here: int
    there: int


def compare_controls(
    a: SetAnalysis, b: SetAnalysis, limit: int = 60, controller_of: Callable[[str], str | None] | None = None
) -> list[ControlUse]:
    """The DJ controllers' controls used in either set (from two full analyses, `set_analysis.analyse` with a
    high limit), named ``controller · control``, most used in both first. Inputs no controller profile knows
    (instruments playing, a MIDI interface) are left out: their notes are music, not presses."""
    if controller_of is None:
        from djmidi.set_analysis import controller_of

    def counts(analysis: SetAnalysis) -> Counter[str]:
        used: Counter[str] = Counter()
        for key, name, count in (*analysis.buttons, *analysis.continuous):
            controller = controller_of(key.port)
            if controller is not None:
                used[f"{controller} · {name}"] += count
        return used

    here, there = counts(a), counts(b)
    rows = [ControlUse(name, here[name], there[name]) for name in here.keys() | there.keys()]
    rows.sort(key=lambda row: (-(row.here + row.there), row.name.casefold()))
    return rows[:limit]


# --- alerts after a live --------------------------------------------------------------------


def alerts(
    entry: SetEntry,
    previous: SetEntry | None = None,
    events: Sequence[dict[str, object]] = (),
    plays: Sequence[Play] = (),
    facts: Facts = no_facts,
    translate: Translate = lambda text: text,
) -> list[str]:
    """What to check after a live: the same things the maintainer found by hand on 2026-12-20."""
    lines = []
    if not entry.output_recorded:
        lines.append(translate(_NOT_RECORDED))
    if entry.tracks == 0 or (entry.tracks is None and not plays and entry.is_set and entry.duration_s):
        lines.append(translate(_NO_TRACKS))
    if entry.inputs and not entry.devices:
        lines.append(translate(_ONLY_VIRTUAL))
    if previous is not None:
        seen = {device.casefold() for device in entry.devices}
        for device in previous.devices:
            if device.casefold() not in seen and entry.devices:
                lines.append(translate(_MISSING).format(device=device))
    for row in events:
        if row.get("kind") == "port_gone":
            lines.append(translate(_LOST).format(port=row.get("port")))
    for gap in timeline(plays, facts).gaps:
        if gap.length_s >= LONG_GAP_S:
            lines.append(
                translate(_GAP).format(minutes=round(gap.length_s / 60), at=round(gap.start_s / 60))
            )
    return lines


# --- the audio recording of the set ------------------------------------------------------------


@dataclass(frozen=True)
class AudioMatch:
    path: Path
    duration_s: float
    offset_s: float  # where the audio starts, from the recording's start (negative: before it)


def _wav_seconds(path: Path) -> float | None:
    try:
        with wave.open(str(path)) as handle:
            return handle.getnframes() / handle.getframerate()
    except (OSError, EOFError, wave.Error, ZeroDivisionError):
        return None


def audio_for(entry: SetEntry, folders: Iterable[Path]) -> list[AudioMatch]:
    """The WAV recordings (Serato's Recording folder) that overlap the set in time, the audio's start
    taken as its file's modification time minus its length. Only the file headers are read."""
    if entry.started is None:
        return []
    set_start = entry.started.timestamp()
    set_end = set_start + (entry.duration_s or 0.0)
    found = []
    for folder in folders:
        try:
            files = sorted(folder.glob("*.wav"))
        except OSError:
            continue
        for file in files:
            seconds = _wav_seconds(file)
            if not seconds:
                continue
            try:
                end = file.stat().st_mtime
            except OSError:
                continue
            start = end - seconds
            overlap = min(end, set_end) - max(start, set_start)
            if overlap > 0.5 * min(seconds, set_end - set_start or seconds):
                found.append(AudioMatch(file, seconds, start - set_start))
    return sorted(found, key=lambda match: match.offset_s)


# --- the one-page report -----------------------------------------------------------------------

_R_WHEN = QT_TRANSLATE_NOOP("SetReport", "{date} · {length} · {tracks} track(s)")
_R_GEAR = QT_TRANSLATE_NOOP("SetReport", "Plugged in: {devices}")
_R_STYLES = QT_TRANSLATE_NOOP("SetReport", "Styles")
_R_TRACKS = QT_TRANSLATE_NOOP("SetReport", "Tracks")
_R_ALERTS = QT_TRANSLATE_NOOP("SetReport", "To check")
_R_GAPS = QT_TRANSLATE_NOOP("SetReport", "Gaps in the mix")
_R_AUDIO = QT_TRANSLATE_NOOP("SetReport", "Audio recording")
_R_NOTE = QT_TRANSLATE_NOOP("SetReport", "Note")
_R_HEADERS = (
    QT_TRANSLATE_NOOP("SetReport", "Minute"),
    QT_TRANSLATE_NOOP("SetReport", "Deck"),
    QT_TRANSLATE_NOOP("SetReport", "Track"),
    QT_TRANSLATE_NOOP("SetReport", "BPM"),
    QT_TRANSLATE_NOOP("SetReport", "Style"),
)
_R_GAP_LINE = QT_TRANSLATE_NOOP("SetReport", "{minutes} min at minute {at}")
_R_AUDIO_LINE = QT_TRANSLATE_NOOP("SetReport", "{file}, starts at minute {at} of the recording")


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def report_markdown(
    entry: SetEntry,
    plays: Sequence[Play],
    facts: Facts = no_facts,
    alert_lines: Sequence[str] = (),
    audio: Sequence[AudioMatch] = (),
    translate: Translate = lambda text: text,
) -> str:
    """The set on one page, in Markdown: when, how long, what was plugged in, the styles, every track with
    its minute, deck and tempo, the gaps, what to check, the audio file, and the DJ's note."""
    line = timeline(plays, facts)
    minutes = round((entry.duration_s or line.length_s) / 60)
    out = [f"# {entry.title}", ""]
    out.append(
        translate(_R_WHEN).format(
            date=entry.started.strftime("%Y-%m-%d %H:%M") if entry.started else "—",
            length=f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min",
            tracks=len(plays),
        )
    )
    if entry.note.tags:
        out.append("")
        out.append(" · ".join(f"`{tag}`" for tag in entry.note.tags))
    if entry.devices:
        out += ["", translate(_R_GEAR).format(devices=", ".join(entry.devices))]
    if entry.note.note:
        out += ["", f"## {translate(_R_NOTE)}", "", entry.note.note]
    shares = style_shares(plays, facts)
    if shares:
        out += ["", f"## {translate(_R_STYLES)}", ""]
        out += [f"- {style}: {round(share * 100)} %" for style, share in shares[:6]]
    if plays:
        out += ["", f"## {translate(_R_TRACKS)}", ""]
        out.append("| " + " | ".join(translate(header) for header in _R_HEADERS) + " |")
        out.append("| " + " | ".join("---" for _ in _R_HEADERS) + " |")
        for segment in line.segments:
            out.append(
                "| "
                + " | ".join(
                    [
                        str(round(segment.start_s / 60)),
                        str(segment.deck) if segment.deck is not None else "—",
                        _md_cell(segment.label),
                        f"{segment.bpm:.0f}" if segment.bpm else "—",
                        _md_cell(segment.style) or "—",
                    ]
                )
                + " |"
            )
    if line.gaps:
        out += ["", f"## {translate(_R_GAPS)}", ""]
        out += [
            "- " + translate(_R_GAP_LINE).format(minutes=round(gap.length_s / 60) or "<1", at=round(gap.start_s / 60))
            for gap in line.gaps
        ]
    if alert_lines:
        out += ["", f"## {translate(_R_ALERTS)}", ""]
        out += [f"- {text}" for text in alert_lines]
    if audio:
        out += ["", f"## {translate(_R_AUDIO)}", ""]
        out += [
            "- " + translate(_R_AUDIO_LINE).format(file=match.path.name, at=round(match.offset_s / 60))
            for match in audio
        ]
    return "\n".join(out) + "\n"


__all__ = [
    "AUDIO_FOLDER_NAME",
    "FITS_TOLERANCE_PCT",
    "AudioMatch",
    "Comparison",
    "ControlUse",
    "Fit",
    "Gap",
    "Play",
    "Segment",
    "SetPlays",
    "SetSummary",
    "Timeline",
    "TrackFacts",
    "TrackStat",
    "alerts",
    "also_fits",
    "audio_for",
    "compare",
    "compare_controls",
    "facts_loader",
    "followed_by",
    "library_facts",
    "load_events",
    "load_plays",
    "no_facts",
    "report_markdown",
    "sets_with_plays",
    "style_of",
    "style_shares",
    "suggested_tags",
    "summarise",
    "timeline",
    "track_index",
    "transitions",
]
