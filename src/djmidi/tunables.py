"""Expert settings: the app's internal timings and thresholds, changeable by advanced users (Qt-free).

The maintainer, 2027-01-01: "les réglages internes doivent pouvoir être changés par les utilisateurs avancés".
Each `Tunable` names a module constant the code reads when it needs it (never copied into a default argument, a
dataclass default or a `from … import`: `tests/test_tunables.py` checks it). `apply(values)` sets every one:
the DJ's value when there is one (clamped to its range), its default otherwise. Preferences keep only the values
that differ from the default (`PluginPreferences.tunables`), so a later default change still reaches everyone
else. A few are read when a window or a meter is made: `next_launch` says so, and the Expert tab too.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from dataclasses import dataclass

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

CLOCK = QT_TRANSLATE_NOOP("Tunables", "Clock and tempo")
CONTROLLERS = QT_TRANSLATE_NOOP("Tunables", "Controllers and machines")
SOFTWARE = QT_TRANSLATE_NOOP("Tunables", "DJ software")
TESTS = QT_TRANSLATE_NOOP("Tunables", "Tests and checks")
SETS = QT_TRANSLATE_NOOP("Tunables", "Recorded sets")


@dataclass(frozen=True)
class Tunable:
    module: str  # under djmidi
    name: str  # the module constant
    group: str
    label: str
    help: str
    unit: str  # "s", "ms", "BPM", "beat", "/s"
    low: float
    high: float
    decimals: int = 1
    next_launch: bool = False

    @property
    def key(self) -> str:
        return f"{self.module}.{self.name}"


TUNABLES: tuple[Tunable, ...] = (
    Tunable("tempo_source", "TAP_RESET_S", CLOCK,
            QT_TRANSLATE_NOOP("Tunables", "Pause that starts a new run of taps"),
            QT_TRANSLATE_NOOP("Tunables", "Tap the tempo, stop this long, and the next tap is a new 1."),
            "s", 0.5, 10.0),
    Tunable("ableton_link", "PHASE_TOLERANCE_BEATS", CLOCK,
            QT_TRANSLATE_NOOP("Tunables", "Drift left alone"),
            QT_TRANSLATE_NOOP("Tunables", "The MIDI Clock is moved back onto Link's beat only past this drift."),
            "beat", 0.005, 0.25, 3),
    Tunable("ableton_link", "JUMP_BEATS", CLOCK,
            QT_TRANSLATE_NOOP("Tunables", "Drift taken as a jump"),
            QT_TRANSLATE_NOOP("Tunables", "Past this, Link jumped (a cue, a new session): the clock follows at once."),
            "beat", 0.25, 4.0, 2),
    Tunable("power_on", "QUIET_S", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Silence that ends a machine's start"),
            QT_TRANSLATE_NOOP("Tunables", "Powering on in order: this long without a message and the next one can go on."),
            "s", 1.0, 20.0),
    Tunable("power_on", "SILENT_START_S", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Wait for a machine that starts silently"),
            QT_TRANSLATE_NOOP("Tunables", "A machine that sends nothing when it starts is taken as ready after this."),
            "s", 5.0, 60.0),
    Tunable("power_on", "TOGETHER_S", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Ports appearing together"),
            QT_TRANSLATE_NOOP("Tunables", "Ports appearing this close are one machine (a MIDI interface's inputs)."),
            "s", 0.2, 5.0),
    Tunable("live_overview", "ACTIVE_S", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "A controller is playing for"),
            QT_TRANSLATE_NOOP("Tunables", "The Live Dashboard shows a controller as playing this long after its last message."),
            "s", 1.0, 30.0),
    Tunable("noisy_ports", "WINDOW_S", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Time before an input counts as noisy"),
            QT_TRANSLATE_NOOP("Tunables", "An input must keep sending that fast for this long to be reported."),
            "s", 5.0, 300.0, 0, next_launch=True),
    Tunable("noisy_ports", "THRESHOLD", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Messages that make an input noisy"),
            QT_TRANSLATE_NOOP("Tunables", "On average over that time: a DJ's hands rarely hold this rate."),
            "/s", 5.0, 500.0, 0, next_launch=True),
    Tunable("pad_sounds", "FLASH_MS", CONTROLLERS,
            QT_TRANSLATE_NOOP("Tunables", "Pad flash without a sound"),
            QT_TRANSLATE_NOOP("Tunables", "A pad lit “once” with no sound shows its pressed colour this long."),
            "ms", 50.0, 2000.0, 0),
    Tunable("software_start", "FIRST_RESEND_S", SOFTWARE,
            QT_TRANSLATE_NOOP("Tunables", "Scene sent again after Serato starts"),
            QT_TRANSLATE_NOOP("Tunables", "Serato sets up its controllers when it starts: the scene goes again this long after."),
            "s", 3.0, 120.0, 0),
    Tunable("software_start", "SECOND_RESEND_S", SOFTWARE,
            QT_TRANSLATE_NOOP("Tunables", "Scene sent once more after Serato starts"),
            QT_TRANSLATE_NOOP("Tunables", "A second time, once Serato has surely finished its own setup."),
            "s", 5.0, 300.0, 0),
    Tunable("software_start", "CHECK_EVERY_S", SOFTWARE,
            QT_TRANSLATE_NOOP("Tunables", "Look for Serato starting every"),
            QT_TRANSLATE_NOOP("Tunables", "How often the app reads the list of running programs."),
            "s", 2.0, 60.0, 0, next_launch=True),
    Tunable("serato_learn", "COUNTDOWN_S", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Serato MIDI Learn countdown"),
            QT_TRANSLATE_NOOP("Tunables", "Time to click the function in Serato before the note leaves."),
            "s", 2.0, 30.0, 0),
    Tunable("serato_check", "COUNTDOWN_S", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Serato export check countdown"),
            QT_TRANSLATE_NOOP("Tunables", "Time to look at Serato before each check's message leaves."),
            "s", 2.0, 30.0, 0),
    Tunable("midi_learn", "LEARN_TIMEOUT_MS", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Time to press a control when learning"),
            QT_TRANSLATE_NOOP("Tunables", "Macros and routes: learning gives up after this."),
            "ms", 2000.0, 60000.0, 0),
    Tunable("pad_latency", "GREAT_MS", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Pad sound latency: great under"),
            QT_TRANSLATE_NOOP("Tunables", "From the press to the sound."),
            "ms", 5.0, 100.0, 0),
    Tunable("pad_latency", "OK_MS", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Pad sound latency: playable under"),
            QT_TRANSLATE_NOOP("Tunables", "Slower than this is reported as too slow to play."),
            "ms", 10.0, 200.0, 0),
    Tunable("sync_check", "TEMPO_OK_BPM", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Clock check: same tempo within"),
            QT_TRANSLATE_NOOP("Tunables", "A clock this close in tempo follows the reference."),
            "BPM", 0.01, 2.0, 2),
    Tunable("sync_check", "OFFSET_OK_MS", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Clock check: together within"),
            QT_TRANSLATE_NOOP("Tunables", "Beats this close sound together to the ear."),
            "ms", 1.0, 50.0),
    Tunable("sync_check", "OFFSET_CHECK_MS", TESTS,
            QT_TRANSLATE_NOOP("Tunables", "Clock check: to check past"),
            QT_TRANSLATE_NOOP("Tunables", "Beats further apart than this are reported as off."),
            "ms", 2.0, 100.0),
    Tunable("set_analysis", "TRIED_S", SETS,
            QT_TRANSLATE_NOOP("Tunables", "A track replaced sooner was only tried"),
            QT_TRANSLATE_NOOP("Tunables", "Loaded by mistake or while browsing: left out of the tracks played."),
            "s", 5.0, 300.0, 0),
    Tunable("set_analysis", "SEQUENCE_GAP_S", SETS,
            QT_TRANSLATE_NOOP("Tunables", "Presses that make a sequence"),
            QT_TRANSLATE_NOOP("Tunables", "Two different buttons pressed this close follow each other."),
            "s", 0.2, 10.0),
    Tunable("set_insights", "GAP_MIN_S", SETS,
            QT_TRANSLATE_NOOP("Tunables", "Silence that is a gap in the mix"),
            QT_TRANSLATE_NOOP("Tunables", "Nothing playing for this long is shown as a gap."),
            "s", 5.0, 600.0, 0),
    Tunable("set_insights", "LONG_GAP_S", SETS,
            QT_TRANSLATE_NOOP("Tunables", "Gap worth an alert"),
            QT_TRANSLATE_NOOP("Tunables", "A gap this long is flagged in the set's insights."),
            "s", 30.0, 1800.0, 0),
    Tunable("set_insights", "DEFAULT_TRACK_S", SETS,
            QT_TRANSLATE_NOOP("Tunables", "Length of a track of unknown length"),
            QT_TRANSLATE_NOOP("Tunables", "Used to place a track in time when its file says nothing."),
            "s", 60.0, 900.0, 0),
)

_BY_KEY = {tunable.key: tunable for tunable in TUNABLES}


def _module(tunable: Tunable):
    return importlib.import_module(f"djmidi.{tunable.module}")


def _current(tunable: Tunable) -> float:
    return getattr(_module(tunable), tunable.name)


DEFAULTS: dict[str, float] = {tunable.key: _current(tunable) for tunable in TUNABLES}


def clamp(key: str, value: object) -> float | None:
    """`value` for `key`, in its range and of the default's type; None for an unknown key or a non-number."""
    tunable = _BY_KEY.get(key)
    if tunable is None:
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    number = min(max(number, tunable.low), tunable.high)
    return round(number) if isinstance(DEFAULTS[key], int) else round(number, tunable.decimals)


def apply(values: Mapping[str, object]) -> dict[str, float]:
    """Set every tunable: the value in `values` (clamped) or its default. Returns what differs from the defaults."""
    changed: dict[str, float] = {}
    for tunable in TUNABLES:
        value = clamp(tunable.key, values.get(tunable.key)) if tunable.key in values else None
        final = DEFAULTS[tunable.key] if value is None else value
        setattr(_module(tunable), tunable.name, final)
        if final != DEFAULTS[tunable.key]:
            changed[tunable.key] = final
    return changed


def only_changed(values: Mapping[str, object]) -> dict[str, float]:
    """The values worth keeping in the preferences: known, in range, not the default."""
    kept = {}
    for key, value in values.items():
        number = clamp(key, value)
        if number is not None and number != DEFAULTS[key]:
            kept[key] = number
    return kept


def current(key: str) -> float:
    return _current(_BY_KEY[key])


def describe(tunable: Tunable, translate: Translate = untranslated) -> tuple[str, str]:
    """(label, help) in the DJ's language."""
    return translate(tunable.label), translate(tunable.help)


__all__ = ["DEFAULTS", "TUNABLES", "Tunable", "apply", "clamp", "current", "describe", "only_changed"]
