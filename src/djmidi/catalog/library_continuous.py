"""Knobs, faders and encoders of the controllers that have no hand-checked
list in :mod:`djmidi.continuous_controls`, read from the same mappings the
profile library comes from (:mod:`djmidi.catalog.library`):

- rekordbox's own ``*.midi.csv`` (AlphaTheta's): rows of type
  ``KnobSlider`` / ``KnobSliderHiRes`` / ``Slider`` (absolute) and
  ``Rotary`` / ``RotaryAsKnob`` (relative), named by rekordbox's control
  column; rows of a layer (``Sync+Shift``, ``Browse+FX1-1``) are left out;
- the Mixxx project's ``*.midi.xml``: Control Change bindings to a Mixxx
  control that only a knob, fader or encoder drives (volume, pregain, rate,
  crossfader, EQ and filter parameters, the library's select knobs...),
  named after it. Script bindings (jogs, and anything a script decides) and
  the LSB half of 14-bit pairs are left out.

``scripts/generate_continuous_controls.py`` writes them to
``controllers/library/continuous.json``; :func:`rows_for` reads it. Only
what a file says is kept: a name, a channel, a CC and the kind of control
the file binds it as. Qt-free.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from functools import cache
from pathlib import Path

from djmidi.catalog.library import LIBRARY_DIR, device_name

CONTINUOUS_FILE = LIBRARY_DIR / "continuous.json"
SCHEMA = 1

# (channel, cc, section, name, kind)
Row = tuple[int, int, str, str, str]

_REKORDBOX_KINDS = {
    "KnobSlider": "",
    "KnobSliderHiRes": "",
    "Slider": "fader",
    "Rotary": "encoder",
    "RotaryAsKnob": "encoder",
}
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _kind_from_name(name: str) -> str:
    upper = name.upper().replace(" ", "")
    if "CROSSFADER" in upper:
        return "crossfader"
    if "FADER" in upper or "SLIDER" in upper:
        return "fader"
    return "knob"


def _readable(name: str) -> str:
    return " ".join(_CAMEL.sub(" ", name).split())


def rekordbox_rows(text: str) -> tuple[str, list[Row]]:
    """(device name, rows) of one rekordbox mapping CSV text."""
    from djmidi.software.rekordbox import parse_string, profile_name

    config = parse_string(text)
    name = device_name(config.extra_attrs.get("device", "").strip())
    rows: list[Row] = []
    for control in config.controls:
        if control.event_type != "Control Change":
            continue
        for userio in control.userios:
            if userio.event != "click":
                continue
            for mapping in userio.mappings:
                kind = _REKORDBOX_KINDS.get(mapping.extra_attrs.get("type", ""))
                label = mapping.extra_attrs.get("control_name", "")
                if kind is None or not label or "+" in label:  # +Shift, Browse+FX1-1: a layer, not a control
                    continue
                section, row_name = profile_name(mapping.extra_attrs.get("section", ""), label)
                row_name = _readable(row_name)
                if mapping.deck_id:
                    row_name = f"{row_name} · Deck {mapping.deck_id}"
                rows.append(
                    (int(control.channel), int(control.control), section or "OTHER", row_name,
                     kind or _kind_from_name(row_name))
                )  # fmt: skip
    return name, _unique(rows)


# --- Mixxx --------------------------------------------------------------------------

_DECK = re.compile(r"\[Channel(\d+)\]")
_EFFECT_UNIT = re.compile(r"EffectUnit(\d+)")
_SELECT_KEYS = frozenset({"selecttrackknob", "movevertical", "scrollvertical", "movehorizontal"})
_EQ_PARAMETER = {"parameter1": "EQ LOW", "parameter2": "EQ MID", "parameter3": "EQ HIGH"}
# Mixxx controls only a knob or a fader drives: key -> (name, kind).
_MIXXX_KEYS = {
    "pregain": ("GAIN", "knob"),
    "rate": ("TEMPO", "fader"),
    "crossfader": ("CROSSFADER", "crossfader"),
    "filterhigh": ("EQ HIGH", "knob"),
    "filtermid": ("EQ MID", "knob"),
    "filterlow": ("EQ LOW", "knob"),
    "headmix": ("CUE MIX", "knob"),
    "headvolume": ("HEADPHONES VOLUME", "knob"),
    "headgain": ("HEADPHONES GAIN", "knob"),
    "balance": ("BALANCE", "knob"),
    "mix": ("FX DRY/WET", "knob"),
    "meta": ("FX LEVEL", "knob"),
    "lfodepth": ("FLANGER DEPTH", "knob"),
    "lfodelay": ("FLANGER DELAY", "knob"),
    "lfoperiod": ("FLANGER PERIOD", "knob"),
}


def _mixxx_row(group: str, key: str) -> tuple[str, str, str] | None:
    """(section, name, kind) of a plain Mixxx CC binding, or None for a
    control a button could drive as well."""
    low = key.casefold()
    deck = _DECK.search(group)
    unit = _EFFECT_UNIT.search(group)
    suffix = f" · Deck {deck.group(1)}" if deck else (f" · FX {unit.group(1)}" if unit else "")
    if low in _SELECT_KEYS:
        return "BROWSE", "BROWSE (rotate)" if low != "movehorizontal" else "BROWSE (rotate sideways)", "encoder"
    if low == "volume":
        if group.startswith("[Channel"):
            return "MIXER", f"VOLUME{suffix}", "fader"
        if group.startswith(("[Master]", "[Mixer]")):
            return "MIXER", "MASTER", "knob"
        return None
    if low == "gain" and group.startswith(("[Master]", "[Mixer]")):
        return "MIXER", "MASTER", "knob"
    if low in _EQ_PARAMETER and group.startswith("[EqualizerRack"):
        return "MIXER", _EQ_PARAMETER[low] + suffix, "knob"
    if low == "super1":
        if group.startswith("[QuickEffectRack"):
            return "MIXER", f"FILTER{suffix}", "knob"
        return "EFFECT", f"FX SUPER{suffix}", "knob"
    if low == "playposition" and deck:
        return "DECK", f"NEEDLE SEARCH{suffix}", "strip"
    if low in _MIXXX_KEYS:
        name, kind = _MIXXX_KEYS[low]
        section = "DECK" if low == "rate" else ("EFFECT" if low in ("mix", "meta") or low.startswith("lfo") else "MIXER")
        return section, name + suffix, kind
    return None


def mixxx_rows(text: str) -> tuple[str, list[Row]]:
    """(device name, rows) of one Mixxx mapping XML text."""
    root = ET.fromstring(text)
    name = (root.findtext("./info/name") or "").strip()
    rows: list[Row] = []
    for control in root.iter("control"):
        try:
            status = int((control.findtext("status") or "").strip(), 16)
            number = int((control.findtext("midino") or "").strip(), 16)
        except ValueError:
            continue
        if status >> 4 != 0xB:
            continue
        options = control.find("options")
        flags = {child.tag.casefold() for child in options} if options is not None else set()
        if flags & {"script-binding", "fourteen-bit-lsb"}:
            continue
        found = _mixxx_row((control.findtext("group") or "").strip(), (control.findtext("key") or "").strip())
        if found is None:
            continue
        section, row_name, kind = found
        if flags & {"selectknob", "relative", "diff"}:
            kind = "encoder"
        rows.append(((status & 0x0F) + 1, number, section, row_name, kind))
    return name, _unique(rows)


def _unique(rows: Iterable[Row]) -> list[Row]:
    """First row per address, then per (channel, name): a second address of
    one name (its SHIFT layer, another mode) is dropped."""
    by_address: dict[tuple[int, int], Row] = {}
    names: set[tuple[int, str]] = set()
    for row in rows:
        if (row[0], row[1]) in by_address or (row[0], row[3]) in names:
            continue
        by_address[(row[0], row[1])] = row
        names.add((row[0], row[3]))
    return list(by_address.values())


def _key(name: str) -> str:
    return " ".join(name.casefold().split())


def build(
    controllers: Iterable[str],
    rekordbox_texts: Iterable[str] = (),
    mixxx_texts: Iterable[str] = (),
) -> dict:
    """The ``continuous.json`` document for `controllers` (names as the
    library and the catalog spell them): rekordbox first, then Mixxx, a
    device matched by name with or without its vendor; devices with no
    continuous row are left out."""
    wanted = {_key(name): name for name in controllers}
    found: dict[str, dict] = {}

    def keep(device: str, rows: list[Row], source: str) -> None:
        target = wanted.get(_key(device))
        if target is None and " " in device:
            target = wanted.get(_key(device.split(" ", 1)[1]))
        if target is None or target in found or not rows:
            return
        found[target] = {"source": source, "rows": [list(row) for row in rows]}

    for text in rekordbox_texts:
        keep(*rekordbox_rows(text), "rekordbox")
    for text in mixxx_texts:
        try:
            keep(*mixxx_rows(text), "mixxx")
        except ET.ParseError:
            continue
    return {"schema": SCHEMA, "controllers": {name: found[name] for name in sorted(found, key=str.casefold)}}


@cache
def _document(path: Path = CONTINUOUS_FILE) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("controllers", {})
    except (OSError, ValueError):
        return {}


def rows_for(controller: str | None) -> list[Row]:
    """The generated rows of `controller`, or [] (none, or no file)."""
    entry = _document().get(controller or "")
    if not entry:
        return []
    return [(int(c), int(n), str(s), str(name), str(k)) for c, n, s, name, k in entry.get("rows", [])]


def source_of(controller: str | None) -> str | None:
    """Where `controller`'s generated rows come from ("rekordbox" / "mixxx")."""
    entry = _document().get(controller or "")
    return entry.get("source") if entry else None
