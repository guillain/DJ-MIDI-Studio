"""Check what Export for Serato writes, in Serato itself, one function at a time.

The checks the maintainer ran by hand on 2026-12-04 (Serato DJ Pro 5.1/5.2, IAC
bus), made a guided sequence (Tests → Check a Serato Export): a small test
preset built by `serato_export` from a Designer surface, put in Serato's MIDI
folder only when the DJ clicks for it, then each function sent on the virtual
bus after a countdown, and the DJ says whether Serato did it.

What a virtual bus cannot check, learned that night: a SHIFT layer (Serato
never turned ``modifier_1`` on from the IAC bus; it works from a real
controller) and MIDI Learn of a knob (Serato learns notes from the bus, not
control changes, though it plays them once mapped). Those stay hardware checks.

Qt-free: the dialog (`gui/serato_check_dialog.py`) times and sends.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from djmidi.atelier import serato_export
from djmidi.atelier import surface as model
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

CHANNEL = 16  # far from the controllers' channels and the learn notes (channels 1-2)
COUNTDOWN_S = 8  # time to look at Serato before the message leaves
NOTE_LENGTH_MS = 150
SWEEP_STEP_MS = 35
PRESET_NAME = "djmidi-check.xml"
PRESET_LABEL = "djmidi-check"  # as Serato lists it in Setup → MIDI
SURFACE_NAME = "DJ MIDI Studio check"

YES, NO = "works", "fails"


@dataclass(frozen=True)
class Check:
    key: str
    name: str  # English, context "SeratoCheck"
    prepare: str  # what to set up in Serato first
    expect: str  # what Serato should do
    kind: str  # model.NOTE or model.CC
    number: int
    function: model.Function
    deck: int = 1

    def message(self) -> tuple[str, int, int]:
        return self.kind, CHANNEL, self.number


CHECKS: tuple[Check, ...] = (
    Check(
        "hot_cue_1",
        QT_TRANSLATE_NOOP("SeratoCheck", "Hot cue 1 · deck 1"),
        QT_TRANSLATE_NOOP(
            "SeratoCheck",
            "Load a track on deck 1, set hot cue 1, stop playback and move the playhead away from it.",
        ),
        QT_TRANSLATE_NOOP("SeratoCheck", "Deck 1 jumps to hot cue 1."),
        model.NOTE, 0, model.Function("cue_point", 0),
    ),
    Check(
        "hot_cue_3",
        QT_TRANSLATE_NOOP("SeratoCheck", "Hot cue 3 · deck 1"),
        QT_TRANSLATE_NOOP("SeratoCheck", "Set hot cue 3 on deck 1, somewhere else than the playhead."),
        QT_TRANSLATE_NOOP("SeratoCheck", "Deck 1 jumps to hot cue 3."),
        model.NOTE, 1, model.Function("cue_point", 2),
    ),
    Check(
        "play",
        QT_TRANSLATE_NOOP("SeratoCheck", "Play/Pause · deck 1"),
        QT_TRANSLATE_NOOP("SeratoCheck", "Keep a track on deck 1, stopped."),
        QT_TRANSLATE_NOOP("SeratoCheck", "Deck 1 starts playing (sent again, it pauses)."),
        model.NOTE, 2, model.Function("play"),
    ),
    Check(
        "sync",
        QT_TRANSLATE_NOOP("SeratoCheck", "Sync · deck 1"),
        QT_TRANSLATE_NOOP(
            "SeratoCheck", "Play a track on deck 2 with another BPM than deck 1's track (Sync off on both)."
        ),
        QT_TRANSLATE_NOOP("SeratoCheck", "Deck 1 takes deck 2's BPM and its SYNC lights."),
        model.NOTE, 3, model.Function("sync"),
    ),
    Check(
        "fx_knob",
        QT_TRANSLATE_NOOP("SeratoCheck", "FX 1 first knob"),
        QT_TRANSLATE_NOOP(
            "SeratoCheck", "Show the FX panel, put an effect in the first slot of FX 1 and turn it on."
        ),
        QT_TRANSLATE_NOOP("SeratoCheck", "The first knob of FX 1 turns all the way up and back down, twice."),
        model.CC, 20, model.Function("effect_level_1_slot_parameter_1"),
    ),
)


def label(text: str, translate: Translate = untranslated) -> str:
    return translate(text)


def test_surface() -> model.Surface:
    """The Designer surface the test preset is exported from."""
    surface = model.Surface(SURFACE_NAME)
    for index, check in enumerate(CHECKS):
        control = surface.add("knob" if check.kind == model.CC else "pad", index % model.COLUMNS, index // model.COLUMNS)
        surface.learn(control, check.kind, CHANNEL, check.number)
        control.name = check.name
        control.set_function("normal", check.deck, check.function)
    return surface


def preset_xml() -> str:
    result = serato_export.export(test_surface())
    assert not result.skipped, result.skipped  # every check has a real template
    return result.xml()


def serato_midi_folder(home: str | os.PathLike[str] | None = None) -> Path:
    """Where Serato DJ Pro lists its MIDI presets (macOS and Windows alike, under the user's Music)."""
    return Path(home if home is not None else Path.home()) / "Music" / "_Serato_" / "MIDI" / "Xml"


def install_preset(folder: str | os.PathLike[str]) -> Path:
    """Writes the test preset as `PRESET_NAME` in Serato's MIDI folder (only that file, ours)."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    path = folder / PRESET_NAME
    path.write_text(preset_xml(), encoding="utf-8")
    return path


def sweep_values() -> list[int]:
    """A knob turned all the way up and back down, twice."""
    once = list(range(0, 128, 2)) + [127] + list(range(126, -1, -2))
    return once + once


def results_name(now: datetime) -> str:
    return f"serato-check-{now:%Y%m%d-%H%M%S}.json"


def save_results(path: str | os.PathLike[str], answers: dict[str, str], started: datetime) -> Path:
    path = Path(path)
    data = {
        "format": "djmidi-serato-check/1",
        "started": started.isoformat(timespec="seconds"),
        "channel": CHANNEL,
        "checks": {check.key: answers.get(check.key, "not checked") for check in CHECKS},
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


__all__ = [
    "CHANNEL",
    "CHECKS",
    "COUNTDOWN_S",
    "NO",
    "NOTE_LENGTH_MS",
    "PRESET_LABEL",
    "PRESET_NAME",
    "SWEEP_STEP_MS",
    "YES",
    "Check",
    "install_preset",
    "preset_xml",
    "results_name",
    "save_results",
    "serato_midi_folder",
    "sweep_values",
    "test_surface",
]
