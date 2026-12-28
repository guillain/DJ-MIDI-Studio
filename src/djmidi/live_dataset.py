"""A live set recording as a dataset: how the machines started, the MIDI Clocks heard, and one
folder holding everything (the recording and its companions, the sync scenes, a written analysis).

Qt-free. Reads only the recording; `create_dataset` writes only inside the folder it is given.
Times are minutes or seconds from the start of the recording.
"""

from __future__ import annotations

import json
import shutil
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate
from djmidi.session_recorder import (
    EVENTS_SUFFIX,
    MANIFEST_SUFFIX,
    TRACKS_SUFFIX,
    companion,
    read_recording,
    read_rows,
)
from djmidi.set_analysis import (
    PART_DJ,
    PART_MACHINES,
    PART_TOGETHER,
    SetAnalysis,
    SetPart,
)
from djmidi.system_usb_log import SYSTEM_LOG_SUFFIX, UsbEvent, matches_port
from djmidi.system_usb_log import read as read_usb_log

PPQN = 24  # MIDI Clock ticks per beat
CLOCK_GAP_S = 2.0  # a clock silent this long has stopped: what follows is a new run
MIN_RUN_TICKS = PPQN * 2  # shorter runs give no tempo
SAME_TEMPO_BPM = 0.5
DATASET_INFO = "dataset.json"
ANALYSIS_FILE = "analysis.md"
DATASET_SYNC_FOLDER = "Sync"
DATASET_FORMAT = "djmidi-live-dataset/1"


@dataclass
class MachineStart:
    """One MIDI input during the recording: when it appeared, when the Power-On window saw it settle,
    what it sent (clock ticks apart) and whether it went away."""

    port: str
    usb_at: float | None = None  # macOS saw its USB device (the recording's system log)
    added_at: float | None = None  # None: already open when the recording started
    ready_at: float | None = None
    first_message_at: float | None = None
    messages: int = 0
    clock_ticks: int = 0
    first_tick_at: float | None = None
    sysex: dict[str, int] = field(default_factory=dict)  # first bytes, as hex → count
    gone_at: list[float] = field(default_factory=list)
    back_at: list[float] = field(default_factory=list)  # appeared again after going away

    @property
    def order_key(self) -> tuple[float, float]:
        """Plugged in first, then (ports of one interface plugged in together) first to speak."""
        heard = min((t for t in (self.first_message_at, self.first_tick_at) if t is not None), default=float("inf"))
        return (round(self.added_at) if self.added_at is not None else heard, heard)  # same second = together


@dataclass(frozen=True)
class DecksApart:
    """A stretch of the set when two controllers drove different decks on the same side (the Live
    Monitor's deck alert, #550), from when it showed to when they agreed again (None: till the end)."""

    start: float
    end: float | None
    alert: str  # as the app showed it then

    def seconds(self, set_end: float | None) -> float | None:
        end = self.end if self.end is not None else set_end
        return None if end is None else max(0.0, end - self.start)


@dataclass(frozen=True)
class ClockRun:
    """A MIDI Clock heard without a pause on one input, and its tempo (ticks counted over the run,
    so the bursts in which a MIDI interface passes them on don't matter)."""

    port: str
    start: float
    end: float
    ticks: int

    @property
    def tempo(self) -> float:
        span = self.end - self.start
        return (self.ticks - 1) / PPQN / span * 60.0 if span > 0 else 0.0


@dataclass
class LiveDataset:
    start_t: float = 0.0
    machines: list[MachineStart] = field(default_factory=list)
    clocks: list[ClockRun] = field(default_factory=list)
    usb: list[tuple[float, UsbEvent]] = field(default_factory=list)  # (seconds from the start, event)
    end: float | None = None  # when the recording stopped (None: unknown, or still recording)
    decks_apart: list[DecksApart] = field(default_factory=list)

    def reference_clock(self) -> ClockRun | None:
        """The clock heard the longest: the one the others are compared to."""
        return max(self.clocks, key=lambda run: run.ticks, default=None)

    def off_tempo(self) -> list[ClockRun]:
        """Clocks neither at the reference's tempo nor at its double or half."""
        reference = self.reference_clock()
        if reference is None:
            return []
        aim = reference.tempo
        return [
            run
            for run in self.clocks
            if min(abs(run.tempo - aim), abs(run.tempo * 2 - aim), abs(run.tempo / 2 - aim)) > SAME_TEMPO_BPM
        ]


def _clock_base(path: Path, first_row_t: float | None) -> tuple[float, float | None]:
    """The recording's start on its own clock, and the offset to Unix time (None: unknown)."""
    try:
        manifest = json.loads(companion(path, MANIFEST_SUFFIX).read_text(encoding="utf-8"))
        offset = float(manifest["wall_offset"])
        return float(manifest["started"]) - offset, offset
    except (OSError, ValueError, KeyError, TypeError):
        return first_row_t or 0.0, None


def _sysex_header(data: object) -> str:
    if not isinstance(data, list):
        return ""
    return " ".join(f"{byte:02X}" for byte in data[:6] if isinstance(byte, int))


def read_dataset(path: str | Path) -> LiveDataset:
    """The machines and clocks of the recording at ``path``."""
    path = Path(path)
    machines: dict[str, MachineStart] = {}
    ticks: dict[str, list[float]] = defaultdict(list)
    first_t: float | None = None

    def machine(port: str) -> MachineStart:
        return machines.setdefault(port, MachineStart(port))

    rows = []
    for row in read_recording(path):
        try:
            t, port = float(row["t"]), str(row.get("port", row.get("p", "")))  # type: ignore[arg-type]
        except (KeyError, TypeError, ValueError):
            continue
        if row.get("dir", "in") != "in" or not port:
            continue
        first_t = t if first_t is None else min(first_t, t)
        rows.append((t, port, row))
    start, wall_offset = _clock_base(path, first_t)
    for t, port, row in rows:
        entry = machine(port)
        if row.get("type") == "clock":
            entry.clock_ticks += 1
            if entry.first_tick_at is None:
                entry.first_tick_at = t - start
            ticks[port].append(t)
            continue
        entry.messages += 1
        if entry.first_message_at is None:
            entry.first_message_at = t - start
        if row.get("type") == "sysex":
            header = _sysex_header(row.get("b", row.get("bytes")))
            entry.sysex[header] = entry.sysex.get(header, 0) + 1
    apart: list[DecksApart] = []
    alert_since: tuple[float, str] | None = None
    for event in read_rows(companion(path, EVENTS_SUFFIX)):
        kind, at = event.get("kind"), event.get("t")
        if not isinstance(at, (int, float)):
            continue
        if kind == "deck_alert":
            text = str(event.get("text") or "").strip()
            if alert_since is not None and text != alert_since[1]:
                apart.append(DecksApart(alert_since[0], at - start, alert_since[1]))
                alert_since = None
            if text and alert_since is None:
                alert_since = (at - start, text)
            continue
        if kind == "port_added" and event.get("port"):
            entry = machine(str(event["port"]))
            if entry.gone_at and at - start >= entry.gone_at[-1]:
                entry.back_at.append(at - start)
            entry.added_at = entry.added_at if entry.added_at is not None else at - start
        elif kind == "port_gone" and event.get("port"):
            machine(str(event["port"])).gone_at.append(at - start)
        elif kind == "machine_ready":
            ports = event.get("ports")
            for port in ports if isinstance(ports, list) else [event.get("machine")]:
                if port:
                    entry = machine(str(port))
                    entry.ready_at = entry.ready_at if entry.ready_at is not None else at - start
    if alert_since is not None:
        apart.append(DecksApart(alert_since[0], None, alert_since[1]))
    result = LiveDataset(
        start_t=start, machines=sorted(machines.values(), key=lambda m: (*m.order_key, m.port)), end=_duration(path),
        decks_apart=apart,
    )
    if wall_offset is not None:
        result.usb = [(event.wall - wall_offset - start, event) for event in read_usb_log(companion(path, SYSTEM_LOG_SUFFIX))]
        for entry in result.machines:
            entry.usb_at = _usb_arrival(entry, result.usb)
    for port, times in ticks.items():
        result.clocks.extend(clock_runs(port, [t - start for t in times]))
    result.clocks.sort(key=lambda run: (run.start, run.port))
    return result


def _usb_arrival(machine: MachineStart, usb: list[tuple[float, UsbEvent]]) -> float | None:
    """When macOS last saw the machine's USB device arrive before its MIDI port appeared."""
    seen = [at for at, event in usb if event.plugged and matches_port(event, machine.port)]
    if not seen:
        return None
    opened = min((t for t in (machine.added_at, machine.first_message_at) if t is not None), default=None)
    before = [at for at in seen if opened is None or at <= opened + 1.0]
    return before[-1] if before else seen[0]


def clock_runs(port: str, times: Iterable[float]) -> list[ClockRun]:
    """The unbroken runs of clock ticks in ``times`` (seconds, in order)."""
    runs: list[ClockRun] = []
    run_start: float = 0.0
    previous: float | None = None
    count = 0
    for at in times:
        if previous is not None and at - previous > CLOCK_GAP_S:
            if count >= MIN_RUN_TICKS:
                runs.append(ClockRun(port, run_start, previous, count))
            count = 0
        if count == 0:
            run_start = at
        count += 1
        previous = at
    if previous is not None and count >= MIN_RUN_TICKS:
        runs.append(ClockRun(port, run_start, previous, count))
    return runs


def _duration(path: Path) -> float | None:
    """Seconds from the recording's start to its stop, from the manifest (None: unknown, or still recording)."""
    try:
        manifest = json.loads(companion(path, MANIFEST_SUFFIX).read_text(encoding="utf-8"))
        return float(manifest["stopped"]) - float(manifest["started"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _clock(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    minutes, rest = divmod(abs(seconds), 60)
    return f"{'-' if seconds < 0 else ''}{int(minutes)}:{rest:04.1f}"


MACHINES_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "Machines, in the order they appeared")
CLOCKS_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "MIDI Clocks")
NO_CLOCK = QT_TRANSLATE_NOOP("LiveDataset", "No MIDI Clock heard.")
DECKS_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "Controllers on different decks")
DECKS_TOTAL = QT_TRANSLATE_NOOP(
    "LiveDataset", "{count} time(s), {minutes} min in all: two controllers drove different decks on the same side."
)
TILL_THE_END = QT_TRANSLATE_NOOP("LiveDataset", "till the end")
DECKS_HEADERS = (
    QT_TRANSLATE_NOOP("LiveDataset", "From"),
    QT_TRANSLATE_NOOP("LiveDataset", "To"),
    QT_TRANSLATE_NOOP("LiveDataset", "How long"),
    QT_TRANSLATE_NOOP("LiveDataset", "What the app showed"),
)
OFF_TEMPO = QT_TRANSLATE_NOOP("LiveDataset", "⚠ {port} runs at {tempo} BPM, not at the tempo of {reference} ({aim} BPM).")
PORT_LOST = QT_TRANSLATE_NOOP("LiveDataset", "⚠ {port} went away at {at}.")
PORT_LOST_USB = QT_TRANSLATE_NOOP("LiveDataset", "⚠ {port} went away at {at} (macOS: {detail}).")
PORTS_LOST = QT_TRANSLATE_NOOP("LiveDataset", "⚠ {count} MIDI inputs went away together at {at}: {ports}.")
PORTS_LOST_USB = QT_TRANSLATE_NOOP(
    "LiveDataset", "⚠ {count} MIDI inputs went away together at {at} (macOS: {detail}): {ports}."
)
AT_END = QT_TRANSLATE_NOOP("LiveDataset", "{warning} At the end of the set: probably the machines being switched off.")
USB_LOST = QT_TRANSLATE_NOOP("LiveDataset", "⚠ macOS lost the USB device {device} at {at} ({detail}).")
USB_LOST_MANY = QT_TRANSLATE_NOOP("LiveDataset", "⚠ macOS lost {count} USB devices at {at} ({detail}): {devices}.")
WARNINGS_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "To check")
TRACKS_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "Tracks")
TRACKS_TRIED = QT_TRANSLATE_NOOP("LiveDataset", "{count} more loaded and replaced on their deck within 30 s, left out.")
BUTTONS_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "Most pressed buttons")
SEQUENCES_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "Sequences")
SUMMARY = QT_TRANSLATE_NOOP("LiveDataset", "{minutes} min · {events} MIDI event(s) · {presses} button press(es)")
INSTRUMENT_NOTES = QT_TRANSLATE_NOOP("LiveDataset", "Notes played by instruments, not counted as presses: {inputs}")
CLOCKS = QT_TRANSLATE_NOOP(
    "LiveDataset", "MIDI Clock sent by the machines (stops when a machine follows another clock): {clocks}"
)
CLOCK_RUN = QT_TRANSLATE_NOOP("LiveDataset", "{port} at {bpm} BPM from {start} to {end} min")
PARTS = QT_TRANSLATE_NOOP("LiveDataset", "Parts of the set: {parts}")
PART = QT_TRANSLATE_NOOP("LiveDataset", "{start}–{end} min {kind}")
PART_KINDS = {
    # A machine sending notes may only be running its pattern beside the mix (2026-12-27): "running", not "playing".
    PART_TOGETHER: QT_TRANSLATE_NOOP("LiveDataset", "DJ, with machines running"),
    PART_MACHINES: QT_TRANSLATE_NOOP("LiveDataset", "machines running alone"),
    PART_DJ: QT_TRANSLATE_NOOP("LiveDataset", "DJ alone"),
}
SCENE_LINE = QT_TRANSLATE_NOOP("LiveDataset", "Sync scene: {scene}")
MACHINE_HEADERS = (
    QT_TRANSLATE_NOOP("LiveDataset", "Machine"),
    QT_TRANSLATE_NOOP("LiveDataset", "USB"),
    QT_TRANSLATE_NOOP("LiveDataset", "Plugged in"),
    QT_TRANSLATE_NOOP("LiveDataset", "Started"),
    QT_TRANSLATE_NOOP("LiveDataset", "First message"),
    QT_TRANSLATE_NOOP("LiveDataset", "Messages"),
    QT_TRANSLATE_NOOP("LiveDataset", "Clock ticks"),
    QT_TRANSLATE_NOOP("LiveDataset", "SysEx"),
    QT_TRANSLATE_NOOP("LiveDataset", "Unplugged"),
)
USB_TITLE = QT_TRANSLATE_NOOP("LiveDataset", "USB devices seen by macOS")
USB_PLUGGED = QT_TRANSLATE_NOOP("LiveDataset", "plugged in")
USB_UNPLUGGED = QT_TRANSLATE_NOOP("LiveDataset", "unplugged")
USB_HEADERS = (
    QT_TRANSLATE_NOOP("LiveDataset", "At"),
    QT_TRANSLATE_NOOP("LiveDataset", "Event"),
    QT_TRANSLATE_NOOP("LiveDataset", "Device"),
    QT_TRANSLATE_NOOP("LiveDataset", "Vendor:product"),
    QT_TRANSLATE_NOOP("LiveDataset", "Detail"),
)
CLOCK_HEADERS = (
    QT_TRANSLATE_NOOP("LiveDataset", "Machine"),
    QT_TRANSLATE_NOOP("LiveDataset", "From"),
    QT_TRANSLATE_NOOP("LiveDataset", "To"),
    QT_TRANSLATE_NOOP("LiveDataset", "Tempo (BPM)"),
)


def machine_row(machine: MachineStart) -> list[str]:
    return [
        machine.port,
        _clock(machine.usb_at),
        _clock(machine.added_at),
        _clock(machine.ready_at),
        _clock(machine.first_message_at),
        str(machine.messages),
        str(machine.clock_ticks),
        ", ".join(f"{header} ×{count}" for header, count in machine.sysex.items()),
        ", ".join(_clock(at) for at in machine.gone_at),
    ]


def usb_row(at: float, event: UsbEvent, translate: Translate = lambda text: text) -> list[str]:
    return [
        _clock(at),
        translate(USB_PLUGGED if event.plugged else USB_UNPLUGGED),
        event.name,
        f"{event.vendor}:{event.product}",
        event.detail,
    ]


def decks_row(apart: DecksApart, set_end: float | None, translate: Translate = lambda text: text) -> list[str]:
    seconds = apart.seconds(set_end)
    return [
        _clock(apart.start),
        _clock(apart.end) if apart.end is not None else translate(TILL_THE_END),
        _clock(seconds) if seconds is not None else "",
        apart.alert.replace("\n", " "),
    ]


def decks_total_line(dataset: LiveDataset, translate: Translate = lambda text: text) -> str:
    seconds = sum(apart.seconds(dataset.end) or 0.0 for apart in dataset.decks_apart)
    return translate(DECKS_TOTAL).format(count=len(dataset.decks_apart), minutes=f"{seconds / 60:.1f}")


def clock_row(run: ClockRun) -> list[str]:
    return [run.port, _clock(run.start), _clock(run.end), f"{run.tempo:.1f}"]


def off_tempo_lines(dataset: LiveDataset, translate: Translate = lambda text: text) -> list[str]:
    reference = dataset.reference_clock()
    return [
        translate(OFF_TEMPO).format(
            port=run.port, tempo=f"{run.tempo:.1f}", reference=reference.port, aim=f"{reference.tempo:.1f}"
        )
        for run in dataset.off_tempo()
    ] if reference is not None else []


USB_CASCADE_S = 2.0  # USB devices lost together (a hub and what hangs on it) make one line
USB_MATCH_S = 2.0  # a USB device lost this close to a MIDI port going away is that port's machine
BACK_S = 1.0  # a port back this fast was macOS refreshing its MIDI list (IAC buses too), not a machine lost
PORTS_TOGETHER_S = 2.0  # MIDI inputs lost this close together make one line
END_OF_SET_S = 60.0  # what goes away this close to the stop is the DJ switching off, most likely


def lost_lines(dataset: LiveDataset, translate: Translate = lambda text: text) -> list[str]:
    """Machines whose MIDI port went away during the recording and USB devices macOS lost, in time order
    (with the reason macOS gave, when its log was kept)."""
    found: list[tuple[float, str]] = []
    explained: set[int] = set()
    losses: list[tuple[float, str, str]] = []  # (at, port, what macOS said)
    for machine in dataset.machines:
        for at in machine.gone_at:
            if any(0 <= back - at <= BACK_S for back in machine.back_at):
                continue  # back at once: nothing was lost
            match = next(
                (
                    index
                    for index, (usb_at, event) in enumerate(dataset.usb)
                    if not event.plugged and matches_port(event, machine.port) and abs(usb_at - at) <= USB_MATCH_S
                ),
                None,
            )
            if match is not None:
                explained.add(match)
            losses.append((at, machine.port, dataset.usb[match][1].detail if match is not None else ""))
    losses.sort()
    group: list[tuple[float, str, str]] = []

    def close_group() -> None:
        if not group:
            return
        at = group[0][0]
        detail = next((item[2] for item in group if item[2]), "")
        if len(group) == 1:
            text = translate(PORT_LOST_USB if detail else PORT_LOST).format(port=group[0][1], at=_clock(at), detail=detail)
        else:
            ports = ", ".join(dict.fromkeys(item[1] for item in group))
            text = translate(PORTS_LOST_USB if detail else PORTS_LOST).format(
                count=len(group), at=_clock(at), detail=detail, ports=ports
            )
        found.append((at, text))
        group.clear()

    for loss in losses:
        if group and loss[0] - group[-1][0] > PORTS_TOGETHER_S:
            close_group()
        group.append(loss)
    close_group()
    cascade: list[UsbEvent] = []
    cascade_at = 0.0

    def close_cascade() -> None:
        if not cascade:
            return
        names = list(dict.fromkeys(event.name for event in cascade))
        detail = cascade[0].detail or "—"
        if len(names) == 1:
            found.append((cascade_at, translate(USB_LOST).format(device=names[0], at=_clock(cascade_at), detail=detail)))
        else:
            found.append((cascade_at, translate(USB_LOST_MANY).format(
                count=len(names), at=_clock(cascade_at), detail=detail, devices=", ".join(names)
            )))
        cascade.clear()

    for index, (at, event) in enumerate(dataset.usb):
        if event.plugged or index in explained or at < 0:
            continue  # before the recording: the DJ was still setting up
        if any(matches_port(event, machine.port) and machine.gone_at for machine in dataset.machines):
            continue  # its machine's line already says it went away
        if cascade and at - cascade_at > USB_CASCADE_S:
            close_cascade()
        if not cascade:
            cascade_at = at
        cascade.append(event)
    close_cascade()
    if dataset.end is not None:
        found = [
            (at, translate(AT_END).format(warning=text) if dataset.end - at <= END_OF_SET_S else text)
            for at, text in found
        ]
    return [text for _, text in sorted(found, key=lambda item: item[0])]


def parts_line(parts: list[SetPart], translate: Translate = lambda text: text) -> str:
    """When the DJ controllers and the other machines played, in one line ("" for a set of one kind)."""
    if not parts:
        return ""
    return translate(PARTS).format(parts=" · ".join(
        translate(PART).format(start=f"{part.start / 60:.0f}", end=f"{part.end / 60:.0f}", kind=translate(PART_KINDS[part.kind]))
        for part in parts
    ))


def warning_lines(dataset: LiveDataset, translate: Translate = lambda text: text) -> list[str]:
    """Everything worth a look after the set: machines lost on the way, then clocks off the tempo."""
    return lost_lines(dataset, translate) + off_tempo_lines(dataset, translate)


def _md_table(headers: Iterable[str], rows: Iterable[list[str]]) -> list[str]:
    headers = list(headers)
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell.replace("|", "/") for cell in row) + " |" for row in rows]
    return lines


def report(
    name: str,
    dataset: LiveDataset,
    analysis: SetAnalysis | None = None,
    scene: str | None = None,
    translate: Translate = lambda text: text,
    limit: int = 15,
) -> str:
    """The written analysis of the set (Markdown)."""
    lines = [f"# {name}", ""]
    if analysis is not None:
        lines.append(translate(SUMMARY).format(
            minutes=f"{analysis.duration_s / 60:.0f}", events=analysis.events, presses=analysis.presses
        ))
        if analysis.parts:
            lines.append("")
            lines.append(parts_line(analysis.parts, translate))
        if analysis.clocks:
            lines.append("")
            lines.append(clocks_line(analysis.clocks, translate))
        if analysis.instruments:
            lines.append("")
            lines.append(translate(INSTRUMENT_NOTES).format(
                inputs=", ".join(f"{port} ({count})" for port, count in analysis.instruments.most_common())
            ))
    if scene:
        lines.append("")
        lines.append(translate(SCENE_LINE).format(scene=scene))
    lost = lost_lines(dataset, translate)
    if lost:
        lines += ["", f"## {translate(WARNINGS_TITLE)}", ""] + [f"- {line}" for line in lost]
    lines += ["", f"## {translate(MACHINES_TITLE)}", ""]
    lines += _md_table(map(translate, MACHINE_HEADERS), (machine_row(m) for m in dataset.machines))
    if dataset.usb:
        lines += ["", f"## {translate(USB_TITLE)}", ""]
        lines += _md_table(map(translate, USB_HEADERS), (usb_row(at, event, translate) for at, event in dataset.usb))
    lines += ["", f"## {translate(CLOCKS_TITLE)}", ""]
    if dataset.clocks:
        lines += _md_table(map(translate, CLOCK_HEADERS), (clock_row(run) for run in dataset.clocks))
        warnings = off_tempo_lines(dataset, translate)
        if warnings:
            lines += [""] + warnings
    else:
        lines.append(translate(NO_CLOCK))
    if dataset.decks_apart:
        lines += ["", f"## {translate(DECKS_TITLE)}", "", decks_total_line(dataset, translate), ""]
        lines += _md_table(
            map(translate, DECKS_HEADERS), (decks_row(apart, dataset.end, translate) for apart in dataset.decks_apart)
        )
    if analysis is not None and analysis.tracks:
        lines += ["", f"## {translate(TRACKS_TITLE)}", ""]
        if analysis.tracks_tried:
            lines += [translate(TRACKS_TRIED).format(count=analysis.tracks_tried), ""]
        for play, presses in analysis.tracks:
            title = f"{play.title} — {play.artist}" if play.artist else play.title
            deck = f" (deck {play.deck})" if play.deck is not None else ""
            lines.append(f"- {_clock(play.t - analysis.start_t)} {title}{deck} · {presses}")
    if analysis is not None and analysis.buttons:
        lines += ["", f"## {translate(BUTTONS_TITLE)}", ""]
        lines += [f"- {name_} ({key.port}) × {count}" for key, name_, count in analysis.buttons[:limit]]
    if analysis is not None and analysis.sequences:
        lines += ["", f"## {translate(SEQUENCES_TITLE)}", ""]
        lines += [f"- {first} → {then} × {count}" for first, then, count in analysis.sequences[:limit]]
    return "\n".join(lines) + "\n"


def create_dataset(
    path: str | Path,
    root: str | Path,
    analysis_text: str,
    sync_folder: str | Path | None = None,
    scene: str | None = None,
    now: datetime | None = None,
) -> Path:
    """Copies the recording at ``path`` with its companions, the sync scene files of ``sync_folder``
    and the written analysis into ``root/<recording name>/`` (made again if it exists); returns it."""
    path = Path(path)
    folder = Path(root) / path.name.removesuffix(".jsonl")
    folder.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in (path, *(companion(path, suffix) for suffix in (MANIFEST_SUFFIX, EVENTS_SUFFIX, TRACKS_SUFFIX, SYSTEM_LOG_SUFFIX))):
        if source.is_file():
            shutil.copy2(source, folder / source.name)
            copied.append(source.name)
    if sync_folder is not None and Path(sync_folder).is_dir():
        target = folder / DATASET_SYNC_FOLDER
        target.mkdir(exist_ok=True)
        for scene_file in sorted(Path(sync_folder).glob("*.json")):
            shutil.copy2(scene_file, target / scene_file.name)
            copied.append(f"{DATASET_SYNC_FOLDER}/{scene_file.name}")
    (folder / ANALYSIS_FILE).write_text(analysis_text, encoding="utf-8")
    info = {
        "format": DATASET_FORMAT,
        "recording": path.name,
        "scene": scene,
        "created": (now or datetime.now().astimezone()).isoformat(timespec="seconds"),
        "files": [*copied, ANALYSIS_FILE],
    }
    (folder / DATASET_INFO).write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder


__all__ = [
    "ANALYSIS_FILE",
    "CLOCK_HEADERS",
    "DATASET_INFO",
    "MACHINE_HEADERS",
    "USB_HEADERS",
    "ClockRun",
    "LiveDataset",
    "MachineStart",
    "clock_row",
    "clock_runs",
    "create_dataset",
    "machine_row",
    "off_tempo_lines",
    "read_dataset",
    "report",
    "usb_row",
]


def clocks_line(clocks: list[tuple[str, float, float, int]], translate: Translate = lambda text: text) -> str:
    """Each machine's own clock: its tempo and when it sent it."""
    runs = "; ".join(
        translate(CLOCK_RUN).format(
            port=port, bpm=bpm, start=f"{start / 60:.0f}", end=f"{(start + duration) / 60:.0f}"
        )
        for port, start, duration, bpm in clocks
    )
    return translate(CLOCKS).format(clocks=runs)
