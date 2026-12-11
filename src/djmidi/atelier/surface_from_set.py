"""A Designer surface made from a recorded live set. Qt-free.

The live set (`session_recorder`, `Logs/live-*.jsonl`) says which controls
the DJ really used and how often (`set_analysis`). The surface built here
places one machine's controls on the grid, most used first: what is
pressed on the top rows, what is turned or slid after. Each control keeps
the exact message recorded and its count of uses; names come from the
analysis (catalog and official MIDI lists), nothing is guessed. No function
is set: the recording says what was touched, not what Serato did with it.
"""

from __future__ import annotations

import re
from pathlib import Path

from djmidi import set_analysis
from djmidi.atelier import surface as model
from djmidi.atelier.describe import controller_for_port
from djmidi.i18n import Translate, untranslated
from djmidi.power_on import machine_of

_SET_NAME = re.compile(r"^live-(\d{4})(\d{2})(\d{2})-\d{6}\.jsonl$")
_KIND_TYPES = {set_analysis.NOTE: model.NOTE, set_analysis.CC: model.CC}


def recorded_sets(logs_dir: str | Path) -> list[Path]:
    """The recorded live sets in `logs_dir`, newest first."""
    return sorted((p for p in Path(logs_dir).glob("live-*.jsonl") if _SET_NAME.match(p.name)), reverse=True)


def set_date(path: str | Path) -> str:
    """"2026-12-02" for live-20261202-204431.jsonl, else the file name."""
    match = _SET_NAME.match(Path(path).name)
    return "-".join(match.groups()) if match else Path(path).stem


def machines(analysis: set_analysis.SetAnalysis) -> list[tuple[str, int]]:
    """Each machine heard in the set with its number of events, busiest first."""
    counts: dict[str, int] = {}
    for port, count in analysis.ports.items():
        counts[machine_of(port)] = counts.get(machine_of(port), 0) + count
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def short_name(label: str) -> str:
    """"EQ LOW · Deck 1" from "MIXER · EQ LOW · Deck 1 · ch 5", "CUE · ch 1" from "DECK · CUE · ch 1"."""
    parts = [part for part in label.split(" · ") if part]
    channel = next((part for part in parts if part.startswith("ch ")), "")
    parts = [part for part in parts if part != channel]
    name = " · ".join(parts[1:]) if len(parts) > 1 else parts[0] if parts else label
    # "Deck 2 Performance Pad 1 (HOT CUE mode)" -> "Deck 2 Pad 1 · HOT CUE": fits a cell
    name = name.replace("Performance Pad", "Pad")
    name = re.sub(r" \((.+?)(?: mode)?\)$", r" · \1", name)
    # without a deck in its name, the channel tells two copies apart (CUE · ch 1, CUE · ch 2)
    return f"{name} · {channel}" if channel and "Deck" not in name else name


def kind_for(event_type: str, label: str) -> str:
    upper = label.upper()
    if event_type == model.NOTE:
        return "pad" if upper.startswith("PAD") else "button"
    if "FADER" in upper:
        return "fader"
    return "encoder" if "JOG" in upper else "knob"


def surface_from_set(
    analysis: set_analysis.SetAnalysis,
    machine: str,
    name: str,
    translate: Translate = untranslated,
) -> model.Surface:
    """`machine`'s controls, most used first, as many as the grid holds."""
    surface = model.Surface(name, controller=controller_for_port(machine) or "")
    seen: set[tuple[str, int, int]] = set()
    for rows in (analysis.buttons, analysis.continuous):
        for key, label, count in rows:
            event_type = _KIND_TYPES.get(key.kind)
            message = (event_type, key.channel, key.number)
            if event_type is None or machine_of(key.port) != machine or message in seen:
                continue
            free = surface.free_cells()
            if not free:
                return surface
            seen.add(message)
            control = surface.add(kind_for(event_type, label), *free[0], translate=translate)
            surface.learn(control, *message)
            control.name = short_name(label)
            control.uses = count
    return surface


def analyse_set(path: str | Path) -> set_analysis.SetAnalysis:
    """Every control of the set counted (no top-N cut)."""
    return set_analysis.analyse(set_analysis.load_set(path), limit=10_000)


__all__ = ["analyse_set", "kind_for", "machines", "recorded_sets", "set_date", "short_name", "surface_from_set"]
