"""A controller surface drawn by the DJ: pads, buttons, knobs, encoders,
faders, jog wheels, crossfaders and touch strips placed on one or more grids
("matrices", `Panel`: any size, placed anywhere on the board), each control
taking one or more cells, with a function per layer and deck. Qt-free.

The Designer tab (`gui/surface_designer.py`) edits one :class:`Surface`. A
control placed on the grid gets the next free MIDI message of its kind (a
Note for what you press, a Control Change for what you turn or slide); the
DJ can change it or learn it from the real controller. Two controls sending
the same message on the same channel are a conflict: the DJ software could
not tell them apart.

Functions are Serato tags the app already knows from real files
(`function_names.FUNCTION_NAMES`, which includes the public Serato-saved
tags), with their slot: nothing here invents a tag or what a slot means. A
pad's colour lights the real pad only through the LED data recorded for
`Surface.controller` (the Studio's colour chart): no palette is ever assumed.

Stored next to the controller profiles as ``<slug>.surface.json``
(a sidecar file, skipped by the profile loader).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated
from djmidi.sampler import HOLD, MODES, PadSound

FORMAT = "djmidi-surface/1"  # files without "panels" (one grid) still read
SUFFIX = ".surface.json"
COLUMNS = 8
ROWS = 5
LAYERS = ("normal", "shift")
DECKS = (1, 2, 3, 4)
NOTE = "Note On"
CC = "Control Change"
# A fader sending Pitch Bend (14-bit, no number: kept as 0), as the CMD Studio 4a's pitch faders (issue #442).
PITCH_BEND = "Pitch Bend"
FIRST_NUMBER = {NOTE: 36, CC: 16, PITCH_BEND: 0}  # where automatic numbering starts

# kind -> (English name marked for translation, message type)
KINDS: dict[str, tuple[str, str]] = {
    "pad": (QT_TRANSLATE_NOOP("Surface", "Pad"), NOTE),
    "button": (QT_TRANSLATE_NOOP("Surface", "Button"), NOTE),
    "knob": (QT_TRANSLATE_NOOP("Surface", "Knob"), CC),
    "encoder": (QT_TRANSLATE_NOOP("Surface", "Encoder"), CC),
    "fader": (QT_TRANSLATE_NOOP("Surface", "Fader"), CC),
    "jog": (QT_TRANSLATE_NOOP("Surface", "Jog wheel"), CC),
    "crossfader": (QT_TRANSLATE_NOOP("Surface", "Crossfader"), CC),
    "strip": (QT_TRANSLATE_NOOP("Surface", "Touch strip"), CC),
    "switch": (QT_TRANSLATE_NOOP("Surface", "Switch"), CC),  # a selector with set positions (A / THRU / B)
}
# cells a new control of that kind takes (columns, rows); 1 x 1 otherwise
SPANS: dict[str, tuple[int, int]] = {"jog": (2, 2), "crossfader": (2, 1), "fader": (1, 2), "strip": (1, 2)}
MAX_SIZE = 16  # columns or rows of a matrix
MAIN = "main"  # the id of a surface's first matrix
LIT_KINDS = ("pad", "button")  # the ones with a light


def sampler_grids(surface: Surface) -> list[Panel]:
    """The matrices that can be played as a step sampler: at least 2×2 controls with a light (pads, or the
    buttons of a grid like the CMD LC-1's), the biggest first (one already a sampler before all)."""

    def lit(panel: Panel) -> int:
        return sum(1 for c in surface.controls if c.panel == panel.id and c.kind in LIT_KINDS)

    grids = [p for p in surface.panels if p.columns >= 2 and p.rows >= 2 and lit(p) >= 4]
    return sorted(grids, key=lambda p: (p.sampler is None, -lit(p)))
TURNED_KINDS = ("knob", "fader", "encoder")  # the ones that can turn the pads' sounds (an encoder: relative steps)
VOLUME = "volume"
FILTER = "filter"
LOW, MID, HIGH = "low", "mid", "high"  # one band of the sounds' equaliser (sampler.EQ_BANDS)
ECHO = "echo"  # how much of the sounds goes into the live echo (sampler.EchoBus)
KNOB_JOBS = {
    VOLUME: QT_TRANSLATE_NOOP("Surface", "Volume"),
    FILTER: QT_TRANSLATE_NOOP("Surface", "Filter"),
    LOW: QT_TRANSLATE_NOOP("Surface", "Lows (EQ)"),
    MID: QT_TRANSLATE_NOOP("Surface", "Mids (EQ)"),
    HIGH: QT_TRANSLATE_NOOP("Surface", "Highs (EQ)"),
    ECHO: QT_TRANSLATE_NOOP("Surface", "Echo"),
}
ECHO_THROW = "echo_throw"  # a button held: everything playing goes into the live echo at once
DRY_CUT = "dry_cut"  # a button held: the sounds themselves go silent, their echo goes on
LOW_KILL = "low_kill"  # a button held: the sounds' lows go, like a mixer's kill
MID_KILL = "mid_kill"  # a button held: the sounds' mids go
HIGH_KILL = "high_kill"  # a button held: the sounds' highs go
KILLS = {LOW_KILL: LOW, MID_KILL: MID, HIGH_KILL: HIGH}
FILTER_OFF = "filter_off"  # a button held: the Filter knob does nothing, the sound comes back open
MUTE = "mute"  # a button held: the sounds and their echo go silent  # a kill button -> the equaliser band it takes away
PRESS_JOBS = {
    ECHO_THROW: QT_TRANSLATE_NOOP("Surface", "Throw an echo"),
    DRY_CUT: QT_TRANSLATE_NOOP("Surface", "Cut the dry sound"),
    LOW_KILL: QT_TRANSLATE_NOOP("Surface", "Cut the lows"),
    MID_KILL: QT_TRANSLATE_NOOP("Surface", "Cut the mids"),
    HIGH_KILL: QT_TRANSLATE_NOOP("Surface", "Cut the highs"),
    FILTER_OFF: QT_TRANSLATE_NOOP("Surface", "Switch the filter off"),
    MUTE: QT_TRANSLATE_NOOP("Surface", "Mute"),
}


@dataclass(frozen=True)
class SoundKnob:
    """What a knob or fader does to the pads' sounds (`job` in KNOB_JOBS), or a button held (PRESS_JOBS), to the
    pad named `pad` on the same surface, or to every sound of the surface when `pad` is ""."""

    job: str
    pad: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"job": self.job, "pad": self.pad}

    @classmethod
    def from_dict(cls, data: object) -> SoundKnob | None:
        if not isinstance(data, dict) or (data.get("job") not in KNOB_JOBS and data.get("job") not in PRESS_JOBS):
            return None
        pad = data.get("pad", "")
        return cls(data["job"], pad if isinstance(pad, str) else "")

# The board: matrices are placed in units (the Designer draws a unit as 8 px). A cell and its gap take
# CELL_UNITS; a matrix also has an edge and a title bar; GAP_UNITS stay free between two matrices.
CELL_UNITS = 10
EDGE_UNITS = 1
TITLE_UNITS = 4
GAP_UNITS = 2
SNAP_UNITS = 3  # the magnet's reach
OLD_STEP_UNITS = 5  # files with "at" counted in half cells
_PUSH_LIMIT = 64  # matrices moved down to make room, at most


def panel_width(columns: int) -> int:
    """Units a matrix of `columns` takes across."""
    return EDGE_UNITS + CELL_UNITS * columns


def panel_height(rows: int) -> int:
    """Units a matrix of `rows` takes down, its title bar included."""
    return EDGE_UNITS + TITLE_UNITS + CELL_UNITS * rows


# Colours the DJ can give a pad, shown in the app only.
COLOURS = ("#ff3b5c", "#ff8c1a", "#ffd21a", "#3ddc84", "#1ad1ff", "#4c6fff", "#b04cff", "#ffffff")

_CONFLICT = QT_TRANSLATE_NOOP("Surface", "{count} controls send the same message: the DJ software can't tell them apart")
_UNSET = QT_TRANSLATE_NOOP("Surface", "{count} controls have no function yet")
_EMPTY = QT_TRANSLATE_NOOP("Surface", "Drag a pad, a knob or a fader onto the surface to start, or click From my live set.")
_READY = QT_TRANSLATE_NOOP("Surface", "{count} controls, no conflict, each one has a function.")


@dataclass(frozen=True)
class Function:
    """A Serato tag and its slot (``cue_point`` slot 0 = hot cue 1)."""

    tag: str
    slot: int = 0

    def to_json(self) -> list[object]:
        return [self.tag, self.slot]


ACROSS = "across"  # a sampler's steps run left to right, each row is a sound
DOWN = "down"  # its steps run top to bottom, each column is a sound
STEPS_PER_BEAT = (1, 2, 3, 4)  # a step lasts a beat, a half, a third (triplets) or a quarter
LOOP_BARS = (1, 2, 4, 8)  # the audio loop's lengths offered (djmidi.audio_looper)
SWINGS = (50, 55, 60, 66, 75)  # where every second step starts in its pair, in %: 50 = straight, 66 = triplets
PATTERNS = 4  # a sampler's step patterns, switched live
ROLLS = (2, 4, 8)  # how long a roll repeats, in quarter beats: half a beat, a beat, two beats
SONG_LENGTH = 16  # the most passes a song chains


@dataclass
class StepGrid:
    """A matrix played as a sampler (`djmidi.step_sampler`): a light runs along its steps in time and the
    pads switched on play the sound of their lane. `on` = the cells switched on, (column, row); `per_beat`
    = steps in a beat, 0 = from the size (16 steps = a bar of sixteenths); `direction` = ACROSS or DOWN,
    "" = ACROSS (each row is a sound); `start_stop` = the control of the surface that starts and stops it;
    `loop_bars` = the audio loop's length (`djmidi.audio_looper`), 0 = one run; `loop_with` = the control of
    the surface that is the looper's button; `pattern` = the pattern playing (0 to PATTERNS - 1), its steps in
    `on`, the others kept in `patterns` (by index; the playing one's entry there is not used); `next_with` = the
    control of the surface that moves to the next pattern; `accents` = the playing pattern's steps played
    louder (all in `on`), the others' in `pattern_accents`; `muted` = the lanes silenced live (their steps
    kept, for every pattern); `mute_with` = the id of a matrix of buttons of the surface whose Nth button mutes
    or brings back the Nth lane; `roll_with` = the control of the surface that, held, repeats `roll`
    quarter beats of steps from the one playing (a loop roll) until it is let go; `song` = patterns played one
    pass each in that order, then from the start again (A A B C…), while `song_on`; `lane_swing` = a sound's
    own swing (lane -> one of SWINGS), the others follow `swing`."""

    on: set[tuple[int, int]] = field(default_factory=set)
    per_beat: int = 0
    direction: str = ""
    start_stop: str = ""
    loop_bars: int = 0
    loop_with: str = ""
    swing: int = 50
    pattern: int = 0
    patterns: dict[int, set[tuple[int, int]]] = field(default_factory=dict)
    next_with: str = ""
    accents: set[tuple[int, int]] = field(default_factory=set)
    pattern_accents: dict[int, set[tuple[int, int]]] = field(default_factory=dict)
    muted: set[int] = field(default_factory=set)
    mute_with: str = ""
    roll_with: str = ""
    roll: int = 4
    song: list[int] = field(default_factory=list)
    song_on: bool = False
    lane_swing: dict[int, int] = field(default_factory=dict)
    song_with: str = ""  # a button outside the matrix that switches the song on and off (lit while it plays)

    def to_json(self) -> dict[str, object]:
        data: dict[str, object] = {"on": sorted([column, row] for column, row in self.on)}
        if self.pattern:
            data["pattern"] = self.pattern
        kept = {str(i): sorted([c, r] for c, r in cells) for i, cells in sorted(self.patterns.items()) if cells and i != self.pattern}
        if kept:
            data["patterns"] = kept
        if self.next_with:
            data["next_with"] = self.next_with
        if self.accents & self.on:
            data["accents"] = sorted([c, r] for c, r in self.accents & self.on)
        kept_accents = {
            str(i): sorted([c, r] for c, r in cells)
            for i, cells in sorted(self.pattern_accents.items())
            if cells and i != self.pattern and i in self.patterns
        }
        if kept_accents:
            data["pattern_accents"] = kept_accents
        if self.per_beat:
            data["per_beat"] = self.per_beat
        if self.direction:
            data["direction"] = self.direction
        if self.start_stop:
            data["start_stop"] = self.start_stop
        if self.loop_bars:
            data["loop_bars"] = self.loop_bars
        if self.loop_with:
            data["loop_with"] = self.loop_with
        if self.swing != 50:
            data["swing"] = self.swing
        if self.muted:
            data["muted"] = sorted(self.muted)
        if self.mute_with:
            data["mute_with"] = self.mute_with
        if self.roll_with:
            data["roll_with"] = self.roll_with
        if self.roll != 4:
            data["roll"] = self.roll
        if self.song:
            data["song"] = list(self.song)
        if self.song_on and self.song:
            data["song_on"] = True
        if self.song_with:
            data["song_with"] = self.song_with
        if self.lane_swing:
            data["lane_swing"] = {str(lane): value for lane, value in sorted(self.lane_swing.items())}
        return data

    @classmethod
    def from_json(cls, data: object) -> StepGrid | None:
        if not isinstance(data, dict):
            return None
        def cells(raw: object) -> set[tuple[int, int]]:
            found = set()
            for cell in raw if isinstance(raw, list) else []:
                if isinstance(cell, list) and len(cell) == 2 and all(isinstance(v, int) and not isinstance(v, bool) for v in cell):
                    found.add((cell[0], cell[1]))
            return found

        on = cells(data.get("on"))
        pattern = data.get("pattern", 0)
        pattern = pattern if isinstance(pattern, int) and not isinstance(pattern, bool) and 0 <= pattern < PATTERNS else 0
        raw_patterns = data.get("patterns") if isinstance(data.get("patterns"), dict) else {}
        patterns = {
            int(key): cells(value)
            for key, value in raw_patterns.items()
            if key.isdigit() and 0 <= int(key) < PATTERNS and int(key) != pattern and cells(value)
        }
        next_with = data.get("next_with", "")
        raw_accents = data.get("pattern_accents") if isinstance(data.get("pattern_accents"), dict) else {}
        pattern_accents = {
            int(key): cells(value) & patterns[int(key)]
            for key, value in raw_accents.items()
            if key.isdigit() and int(key) in patterns and cells(value) & patterns[int(key)]
        }
        per_beat = data.get("per_beat", 0)
        direction = data.get("direction", "")
        start_stop = data.get("start_stop", "")
        loop_bars = data.get("loop_bars", 0)
        loop_with = data.get("loop_with", "")
        swing = data.get("swing", 50)
        raw_muted = data.get("muted") if isinstance(data.get("muted"), list) else []
        mute_with = data.get("mute_with", "")
        roll_with = data.get("roll_with", "")
        roll = data.get("roll", 4)
        raw_song = data.get("song") if isinstance(data.get("song"), list) else []
        song = [i for i in raw_song if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < PATTERNS][:SONG_LENGTH]
        raw_lane_swing = data.get("lane_swing") if isinstance(data.get("lane_swing"), dict) else {}
        lane_swing = {
            int(key): value
            for key, value in raw_lane_swing.items()
            if isinstance(key, str) and key.isdigit() and value in SWINGS and not isinstance(value, bool)
        }
        return cls(
            on,
            per_beat if per_beat in STEPS_PER_BEAT else 0,
            direction if direction in (ACROSS, DOWN) else "",
            start_stop if isinstance(start_stop, str) else "",
            loop_bars if loop_bars in LOOP_BARS else 0,
            loop_with if isinstance(loop_with, str) else "",
            swing if swing in SWINGS and not isinstance(swing, bool) else 50,
            pattern,
            patterns,
            next_with if isinstance(next_with, str) else "",
            cells(data.get("accents")) & on,
            pattern_accents,
            {lane for lane in raw_muted if isinstance(lane, int) and not isinstance(lane, bool) and lane >= 0},
            mute_with if isinstance(mute_with, str) else "",
            roll_with if isinstance(roll_with, str) else "",
            roll if roll in ROLLS and not isinstance(roll, bool) else 4,
            song,
            data.get("song_on") is True and bool(song),
            lane_swing,
            str(data.get("song_with") or ""),
        )


@dataclass
class Panel:
    """A matrix of cells, placed on the board at (`x`, `y`) units; `colour` = its background in the app
    ("" = the usual one); `sampler` = played as a sampler (None: its pads play as usual)."""

    id: str
    name: str = ""
    columns: int = COLUMNS
    rows: int = ROWS
    x: int = 0
    y: int = 0
    colour: str = ""
    sampler: StepGrid | None = None

    @property
    def width(self) -> int:
        return panel_width(self.columns)

    @property
    def height(self) -> int:
        return panel_height(self.rows)

    def covers(self, other: Panel) -> bool:
        """True when the two matrices overlap or are closer than the gap."""
        return (
            self.x < other.x + other.width + GAP_UNITS
            and other.x < self.x + self.width + GAP_UNITS
            and self.y < other.y + other.height + GAP_UNITS
            and other.y < self.y + self.height + GAP_UNITS
        )

    def to_json(self) -> dict[str, object]:
        data: dict[str, object] = {"id": self.id, "name": self.name, "size": [self.columns, self.rows], "pos": [self.x, self.y]}
        if self.colour:
            data["colour"] = self.colour
        if self.sampler is not None:
            data["sampler"] = self.sampler.to_json()
        return data

    @classmethod
    def from_json(cls, data: dict) -> Panel:
        columns, rows = data.get("size", [COLUMNS, ROWS])
        if "pos" in data:
            x, y = data["pos"]
        else:  # an older file: half cells
            x, y = (int(v) * OLD_STEP_UNITS for v in data.get("at", [0, 0]))
        return cls(
            str(data["id"]),
            str(data.get("name", "")),
            int(columns),
            int(rows),
            int(x),
            int(y),
            str(data.get("colour", "")),
            StepGrid.from_json(data.get("sampler")),
        )


def _ring_led(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 127 else None


def _pressed_from_json(data: object) -> dict:
    if not isinstance(data, dict):
        return {}
    light = data.get("light")
    mode = data.get("mode")
    return {
        "pressed_colour": str(data.get("colour") or ""),
        "pressed_light": light if isinstance(light, int) and not isinstance(light, bool) and 0 <= light <= 127 else None,
        "press_mode": mode if mode in MODES else HOLD,
    }


@dataclass
class SurfaceControl:
    kind: str
    column: int
    row: int
    name: str
    number: int
    channel: int = 1  # 1-based
    colour: str = ""
    message_type: str = ""  # NOTE, CC or PITCH_BEND; "" = the kind's usual one
    uses: int = 0  # times used in the live set it was made from
    # "layer/deck" -> function, e.g. "shift/3"
    functions: dict[str, Function] = field(default_factory=dict)
    panel: str = MAIN
    width: int = 1  # cells taken
    height: int = 1
    light: int | None = None  # the LED value its named colour lights on the real pad
    sound: PadSound | None = None  # the file the app plays when this pad is pressed (sampler.py)
    sound_knob: SoundKnob | None = None  # a knob or fader turning the pads' sounds
    # its light while pressed ("" = it keeps its colour), and how a press works (sampler.MODES): once, on until
    # pressed again, or while held. With a sound, the sound's mode is the one used (one setting for both).
    pressed_colour: str = ""
    pressed_light: int | None = None
    press_mode: str = HOLD
    # a knob with a ring of LEDs around it (led_data.RING_LED): the LED lit at rest, 0 = all off, None = not set
    ring_led: int | None = None

    @property
    def mode(self) -> str:
        return self.sound.mode if self.sound is not None else self.press_mode

    def cells(self) -> set[tuple[int, int]]:
        return {(self.column + dx, self.row + dy) for dx in range(self.width) for dy in range(self.height)}

    @property
    def event_type(self) -> str:
        return self.message_type or KINDS[self.kind][1]

    @property
    def lit(self) -> bool:
        return self.kind in LIT_KINDS

    @property
    def turns_sounds(self) -> bool:
        """A knob, fader or encoder sending Control Changes: it can turn the pads' sounds."""
        return self.kind in TURNED_KINDS and self.event_type == CC

    @property
    def presses_sounds(self) -> bool:
        """A button or pad with no sound of its own: held, it can act on the pads' sounds (PRESS_JOBS)."""
        return self.kind in LIT_KINDS and self.sound is None

    def message(self) -> tuple[str, int, int]:
        return self.event_type, self.channel, self.number

    def function(self, layer: str, deck: int) -> Function | None:
        return self.functions.get(f"{layer}/{deck}")

    def set_function(self, layer: str, deck: int, function: Function | None) -> None:
        key = f"{layer}/{deck}"
        if function is None:
            self.functions.pop(key, None)
        else:
            self.functions[key] = function

    def to_json(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "at": [self.column, self.row],
            "name": self.name,
            "number": self.number,
            "channel": self.channel,
            "colour": self.colour,
            "type": self.message_type,
            "uses": self.uses,
            "functions": {key: f.to_json() for key, f in sorted(self.functions.items())},
            "panel": self.panel,
            "span": [self.width, self.height],
            **({"light": self.light} if self.light is not None else {}),
            **({"sound": self.sound.to_dict()} if self.sound is not None else {}),
            **({"sound_knob": self.sound_knob.to_dict()} if self.sound_knob is not None else {}),
            **({"ring_led": self.ring_led} if self.ring_led is not None else {}),
            **(
                {"pressed": {"colour": self.pressed_colour, "light": self.pressed_light, "mode": self.press_mode}}
                if self.pressed_colour or self.press_mode != HOLD
                else {}
            ),
        }

    @classmethod
    def from_json(cls, data: dict) -> SurfaceControl:
        column, row = data["at"]
        return cls(
            kind=data["kind"],
            column=int(column),
            row=int(row),
            name=str(data.get("name", "")),
            number=int(data["number"]),
            channel=int(data.get("channel", 1)),
            colour=str(data.get("colour", "")),
            message_type=str(data.get("type", "")),
            uses=int(data.get("uses", 0)),
            functions={k: Function(str(v[0]), int(v[1])) for k, v in data.get("functions", {}).items()},
            panel=str(data.get("panel", MAIN)),
            width=int(data.get("span", [1, 1])[0]),
            height=int(data.get("span", [1, 1])[1]),
            light=int(data["light"]) if isinstance(data.get("light"), int) and 0 <= data["light"] <= 127 else None,
            sound=PadSound.from_dict(data.get("sound")),
            sound_knob=SoundKnob.from_dict(data.get("sound_knob")),
            ring_led=_ring_led(data.get("ring_led")),
            **_pressed_from_json(data.get("pressed")),
        )


@dataclass
class Surface:
    name: str
    panels: list[Panel] = field(default_factory=lambda: [Panel(MAIN)])
    controls: list[SurfaceControl] = field(default_factory=list)
    # the catalog controller it draws ("" = drawn by hand and not learned yet): its
    # recorded LEDs are what a colour lights on the real pad
    controller: str = ""
    # How it is drawn (a look id of gui/machine: "machines", "custom:<file>"); "" = the app's usual board
    skin: str = ""
    # Pad sounds per scene (2026-12-21): scene -> control name -> its sound there (None: silent in that scene).
    # The controls' `sound` hold the set of `sound_scene` ("" = every scene, the default set); a scene without
    # its own set plays the default one.
    sound_sets: dict[str, dict[str, PadSound | None]] = field(default_factory=dict)
    sound_scene: str = ""
    _default_sounds: dict[str, PadSound | None] = field(default_factory=dict, repr=False, compare=False)

    def _sounds_now(self) -> dict[str, PadSound | None]:
        return {c.name: c.sound for c in self.controls if c.lit}

    def has_own_sounds(self, scene: str) -> bool:
        if not scene:
            return False
        if scene == self.sound_scene:  # shown now: whether its pads differ from the default set
            return self._sounds_now() != self._default_sounds
        return scene in self.sound_sets

    def use_sound_scene(self, scene: str) -> None:
        """Puts `scene`'s sounds in the controls ("" = the default set). What was edited for the scene left is kept
        as its own set, unless it is the same as the default (then that scene follows the default again)."""
        if scene == self.sound_scene:
            return
        now = self._sounds_now()
        if self.sound_scene == "":
            self._default_sounds = now
        elif now == self._default_sounds:
            self.sound_sets.pop(self.sound_scene, None)
        else:
            self.sound_sets[self.sound_scene] = now
        wanted = self._default_sounds if scene == "" else self.sound_sets.get(scene, self._default_sounds)
        for control in self.controls:
            if control.lit:
                control.sound = wanted.get(control.name)  # a pad added in another scene: silent here
        self.sound_scene = scene

    def follow_default_sounds(self, scene: str) -> None:
        """`scene` drops its own set and plays the default one again."""
        self.sound_sets.pop(scene, None)
        if self.sound_scene == scene:
            for control in self.controls:
                if control.lit:
                    control.sound = self._default_sounds.get(control.name)

    # the first matrix's size (one-grid surfaces and older callers)
    @property
    def columns(self) -> int:
        return self.panels[0].columns

    @columns.setter
    def columns(self, value: int) -> None:
        self.panels[0].columns = value

    @property
    def rows(self) -> int:
        return self.panels[0].rows

    @rows.setter
    def rows(self, value: int) -> None:
        self.panels[0].rows = value

    def panel(self, panel_id: str | None = None) -> Panel:
        """The matrix `panel_id` (the first one when None)."""
        if panel_id is None:
            return self.panels[0]
        found = next((p for p in self.panels if p.id == panel_id), None)
        if found is None:
            raise ValueError(f"no matrix {panel_id!r}")
        return found

    def controls_of(self, panel_id: str) -> list[SurfaceControl]:
        return [c for c in self.controls if c.panel == panel_id]

    def at(self, column: int, row: int, panel: str | None = None) -> SurfaceControl | None:
        """The control covering that cell of a matrix (the first matrix when None)."""
        panel_id = self.panel(panel).id
        return next((c for c in self.controls_of(panel_id) if (column, row) in c.cells()), None)

    def inside(self, column: int, row: int, panel: str | None = None) -> bool:
        target = self.panel(panel)
        return 0 <= column < target.columns and 0 <= row < target.rows

    def fits(
        self, column: int, row: int, width: int, height: int, panel: str | None = None,
        ignore: SurfaceControl | None = None,
    ) -> bool:
        """A control of that size fits there: inside the matrix, over no other control."""
        panel_id = self.panel(panel).id
        cells = {(column + dx, row + dy) for dx in range(width) for dy in range(height)}
        if not all(self.inside(c, r, panel_id) for c, r in cells):
            return False
        return not any(cells & c.cells() for c in self.controls_of(panel_id) if c is not ignore)

    def free_cells(self, panel: str | None = None) -> list[tuple[int, int]]:
        target = self.panel(panel)
        return [(c, r) for r in range(target.rows) for c in range(target.columns) if self.at(c, r, target.id) is None]

    def first_fit(self, width: int, height: int) -> tuple[str, int, int] | None:
        """The first place, matrix by matrix, where a control of that size fits."""
        for target in self.panels:
            for row in range(target.rows):
                for column in range(target.columns):
                    if self.fits(column, row, width, height, target.id):
                        return target.id, column, row
        return None

    def next_number(self, event_type: str, channel: int = 1) -> int:
        """The first message number of that type nobody uses on `channel`."""
        if event_type == PITCH_BEND:
            return 0  # Pitch Bend has no number: one per channel
        used = {c.number for c in self.controls if c.event_type == event_type and c.channel == channel}
        start = FIRST_NUMBER[event_type]
        for number in [*range(start, 128), *range(start)]:
            if number not in used:
                return number
        raise ValueError("no free MIDI number left on this channel")

    def add(
        self, kind: str, column: int, row: int, translate: Translate = untranslated, panel: str | None = None
    ) -> SurfaceControl:
        """A new control of `kind` at a free place, with the next free message. It takes the kind's usual
        cells (`SPANS`), or one cell where those don't fit."""
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        panel_id = self.panel(panel).id
        width, height = SPANS.get(kind, (1, 1))
        if not self.fits(column, row, width, height, panel_id):
            width = height = 1
        if not self.fits(column, row, width, height, panel_id):
            raise ValueError("that cell is taken or outside the surface")
        same = sum(1 for c in self.controls if c.kind == kind) + 1
        control = SurfaceControl(
            kind=kind,
            column=column,
            row=row,
            name=f"{translate(KINDS[kind][0])} {same}",
            number=self.next_number(KINDS[kind][1]),
            panel=panel_id,
            width=width,
            height=height,
        )
        self.controls.append(control)
        return control

    def move(self, control: SurfaceControl, column: int, row: int, panel: str | None = None) -> bool:
        """Move `control` (to another matrix too). A same-size control already there swaps places with it;
        False when it doesn't fit there."""
        panel_id = self.panel(panel).id if panel is not None else control.panel
        if self.fits(column, row, control.width, control.height, panel_id, ignore=control):
            control.panel, control.column, control.row = panel_id, column, row
            return True
        other = self.at(column, row, panel_id)
        if other is None or other is control or (other.column, other.row) != (column, row):
            return False
        # swap: each one must fit at the other's place, ignoring both
        old = (control.panel, control.column, control.row)
        control.panel, control.column, control.row = panel_id, column, row
        other.panel, other.column, other.row = old
        others = [c for c in self.controls if c is not control and c is not other]
        ok = all(
            self.inside(c, r, item.panel) and not any(
                (c, r) in x.cells() for x in others + [pair] if x.panel == item.panel
            )
            for item, pair in ((control, other), (other, control))
            for c, r in item.cells()
        )
        if not ok:
            other.panel, other.column, other.row = control.panel, control.column, control.row
            control.panel, control.column, control.row = old
        return ok

    def resize_control(self, control: SurfaceControl, width: int, height: int) -> bool:
        """`control` takes `width` x `height` cells from its corner; False when that doesn't fit."""
        if width < 1 or height < 1 or not self.fits(control.column, control.row, width, height, control.panel, control):
            return False
        control.width, control.height = width, height
        return True

    # matrices
    def add_panel(self, columns: int, rows: int, name: str = "") -> Panel:
        """A new matrix, placed under the others."""
        number = 1
        while any(p.id == f"m{number}" for p in self.panels):
            number += 1
        bottom = self.bottom()
        panel = Panel(f"m{number}", name, max(1, min(columns, MAX_SIZE)), max(1, min(rows, MAX_SIZE)), 0, bottom)
        self.panels.append(panel)
        return panel

    def bottom(self, without: Panel | None = None) -> int:
        """The first free row of units under every matrix (but `without`), gap included."""
        return max((p.y + p.height + GAP_UNITS for p in self.panels if p is not without), default=0)

    def covering(self, panel: Panel) -> list[Panel]:
        return [p for p in self.panels if p is not panel and p.covers(panel)]

    def make_room(self, panel: Panel) -> list[Panel]:
        """`panel` stays where it is; the matrices it covers move down under it (and those they then
        cover, in turn). Returns the matrices moved."""
        moved: list[Panel] = []
        pending = [panel]
        while pending and len(moved) < _PUSH_LIMIT:
            fixed = pending.pop(0)
            for other in sorted(self.covering(fixed), key=lambda p: (p.y, p.x)):
                if other is panel or other in pending:
                    continue
                other.y = fixed.y + fixed.height + GAP_UNITS
                if other not in moved:
                    moved.append(other)
                pending.append(other)
        return moved

    def snap(self, panel: Panel, x: int, y: int, reach: int = SNAP_UNITS) -> tuple[int, int]:
        """(x, y) moved onto the nearest edge of another matrix within `reach` units: side by side
        one gap apart, or lined up on an edge (the magnet)."""
        xs, ys = [0], [0]
        for other in self.panels:
            if other is panel:
                continue
            right, below = other.x + other.width, other.y + other.height
            xs += [other.x, right - panel.width, right + GAP_UNITS, other.x - panel.width - GAP_UNITS]
            ys += [other.y, below - panel.height, below + GAP_UNITS, other.y - panel.height - GAP_UNITS]

        def nearest(value: int, targets: list[int]) -> int:
            best = min(targets, key=lambda t: abs(t - value))
            return best if abs(best - value) <= reach else value

        return max(0, nearest(x, xs)), max(0, nearest(y, ys))

    def smallest_size(self, panel_id: str) -> tuple[int, int]:
        """The size a matrix can shrink to without dropping a control."""
        controls = self.controls_of(panel_id)
        return (
            max((c.column + c.width for c in controls), default=1),
            max((c.row + c.height for c in controls), default=1),
        )

    def resize_panel(self, panel_id: str, columns: int, rows: int) -> bool:
        """New size for a matrix; False when a control would fall outside."""
        least_columns, least_rows = self.smallest_size(panel_id)
        if not (least_columns <= columns <= MAX_SIZE and least_rows <= rows <= MAX_SIZE):
            return False
        target = self.panel(panel_id)
        target.columns, target.rows = columns, rows
        if target.sampler is not None:  # steps of cells cut away go
            target.sampler.on = {(c, r) for c, r in target.sampler.on if c < columns and r < rows}
        return True

    def remove_panel(self, panel_id: str, with_controls: bool = False) -> bool:
        """Removes a matrix (never the last one); one holding controls only `with_controls`, and they go too."""
        if len(self.panels) < 2 or (self.controls_of(panel_id) and not with_controls):
            return False
        self.controls = [c for c in self.controls if c.panel != panel_id]
        self.panels.remove(self.panel(panel_id))
        return True

    def copy_control(self, control: SurfaceControl, panel_id: str, deck_shift: int = 0) -> SurfaceControl:
        """A copy of `control` in `panel_id` at the same cell, with the next free message of its type (on its
        channel) and its functions moved `deck_shift` decks on (4 wraps to 1); a name ending with its deck follows it."""
        copy = SurfaceControl.from_json(control.to_json())
        copy.panel = panel_id
        copy.number = self.next_number(control.event_type, control.channel)
        copy.uses = 0
        if deck_shift:
            copy.functions = {}
            for key, function in control.functions.items():
                layer, deck = key.split("/")
                copy.functions[f"{layer}/{(int(deck) - 1 + deck_shift) % len(DECKS) + 1}"] = function
            decks = {key.split("/")[1] for key in control.functions}
            if control.kind != "pad" and len(decks) == 1 and control.name.endswith(f" {decks.pop()}"):
                copy.name = _next_number_in(control.name, deck_shift)  # "Play 1" made for deck 2: "Play 2"
        self.controls.append(copy)
        return copy

    def duplicate_panel(self, panel_id: str, deck_shift: int = 0) -> Panel:
        """A copy of a matrix and its controls, placed under the others; `deck_shift` moves the functions
        (and a final number in the matrix's name) that many decks on: deck 1's layout made for deck 2."""
        source = self.panel(panel_id)
        name = _next_number_in(source.name, deck_shift or 1) if source.name else ""
        copy = self.add_panel(source.columns, source.rows, name)
        copy.colour = source.colour
        if source.sampler is not None:
            grid = source.sampler
            copy.sampler = StepGrid(set(grid.on), grid.per_beat, grid.direction, loop_bars=grid.loop_bars, swing=grid.swing)  # its buttons stay the original's
        for control in self.controls_of(source.id):
            self.copy_control(control, copy.id, deck_shift)
        return copy

    def duplicate_control(self, control: SurfaceControl) -> SurfaceControl | None:
        """A copy of `control` at the first free place of its matrix (else of any matrix); None when full."""
        places = [
            (control.panel, column, row)
            for row in range(self.panel(control.panel).rows)
            for column in range(self.panel(control.panel).columns)
        ] + [(p.id, c, r) for p in self.panels for r in range(p.rows) for c in range(p.columns)]
        for panel_id, column, row in places:
            if self.fits(column, row, control.width, control.height, panel_id):
                copy = self.copy_control(control, panel_id)
                copy.column, copy.row = column, row
                copy.name = _next_number_in(control.name, 1) if control.name[-1:].isdigit() else control.name
                return copy
        return None

    def find(self, event_type: str, channel: int, number: int) -> SurfaceControl | None:
        """The control that sends this message, if any."""
        return next((c for c in self.controls if c.message() == (event_type, channel, number)), None)

    def learn(self, control: SurfaceControl, event_type: str, channel: int, number: int) -> None:
        """`control` now sends what the real controller sent."""
        if event_type not in (NOTE, CC, PITCH_BEND):
            raise ValueError("only notes, control changes and pitch bend can be learned")
        control.message_type = "" if event_type == KINDS[control.kind][1] else event_type
        control.channel, control.number = channel, 0 if event_type == PITCH_BEND else number

    def add_touched(self, event_type: str, channel: int, number: int, translate: Translate = untranslated) -> SurfaceControl | None:
        """A control for a message nobody sends yet, on the first free cell:
        a pad for a note, a knob for a control change. None when full."""
        place = self.first_fit(1, 1)
        if place is None or self.find(event_type, channel, number) is not None:
            return None
        panel_id, column, row = place
        kind = "pad" if event_type == NOTE else "fader" if event_type == PITCH_BEND else "knob"
        control = self.add(kind, column, row, translate=translate, panel=panel_id)
        self.learn(control, event_type, channel, number)
        return control

    def set_kind(self, control: SurfaceControl, kind: str) -> None:
        """Another shape for `control`; it keeps the message it sends."""
        event_type = control.event_type
        control.kind = kind
        control.message_type = "" if event_type == KINDS[kind][1] else event_type
        if not control.lit:
            control.colour, control.light = "", None

    def remove(self, control: SurfaceControl) -> None:
        self.controls.remove(control)

    def conflicts(self) -> list[SurfaceControl]:
        """Controls whose message another control also sends."""
        seen: dict[tuple[str, int, int], list[SurfaceControl]] = {}
        for control in self.controls:
            seen.setdefault(control.message(), []).append(control)
        return [c for group in seen.values() if len(group) > 1 for c in group]

    def without_function(self, layer: str = "normal") -> list[SurfaceControl]:
        """Controls doing nothing on any deck of `layer` (a pad playing deck 3 only has its function)."""
        return [c for c in self.controls if all(c.function(layer, deck) is None for deck in DECKS)]

    def status(self, translate: Translate = untranslated) -> list[tuple[str, str]]:
        """What the DJ should look at, as (level, text): "ok", "todo", "blocking"."""
        if not self.controls:
            return [("todo", translate(_EMPTY))]
        lines = []
        conflicts = self.conflicts()
        if conflicts:
            lines.append(("blocking", translate(_CONFLICT).format(count=len(conflicts))))
        unset = self.without_function()
        if unset:
            lines.append(("todo", translate(_UNSET).format(count=len(unset))))
        if not lines:
            lines.append(("ok", translate(_READY).format(count=len(self.controls))))
        return lines

    def to_json(self) -> dict[str, object]:
        scene = self.sound_scene
        self.use_sound_scene("")  # the controls' sounds = the default set, in the file
        data = {
            "format": FORMAT,
            "name": self.name,
            "size": [self.columns, self.rows],
            "panels": [p.to_json() for p in self.panels],
            "controls": [c.to_json() for c in self.controls],
            **({"controller": self.controller} if self.controller else {}),
            **({"skin": self.skin} if self.skin else {}),
            **({"sound_sets": {
                name: {control: (sound.to_dict() if sound else None) for control, sound in sounds.items()}
                for name, sounds in sorted(self.sound_sets.items())
            }} if self.sound_sets else {}),
        }
        self.use_sound_scene(scene)
        return data

    @classmethod
    def from_json(cls, data: dict) -> Surface:
        if data.get("format") != FORMAT:
            raise ValueError("not a DJ MIDI Studio surface")
        columns, rows = data.get("size", [COLUMNS, ROWS])
        panels = [Panel.from_json(p) for p in data.get("panels", [])] or [Panel(MAIN, "", int(columns), int(rows))]
        controls = [SurfaceControl.from_json(c) for c in data.get("controls", [])]
        known = {p.id for p in panels}
        for control in controls:
            if control.panel not in known:
                control.panel = panels[0].id
        sound_sets: dict[str, dict[str, PadSound | None]] = {}
        raw_sets = data.get("sound_sets")
        for scene, sounds in (raw_sets.items() if isinstance(raw_sets, dict) else ()):
            if isinstance(scene, str) and scene and isinstance(sounds, dict):
                sound_sets[scene] = {str(name): PadSound.from_dict(sound) for name, sound in sounds.items()}
        return cls(
            name=str(data.get("name", "")), panels=panels, controls=controls, controller=str(data.get("controller", "")),
            skin=str(data.get("skin", "") or ""),
            sound_sets=sound_sets,
        )


SHOWN_DECK, DECK_PER_COLUMN, DECK_PER_ROW = "shown", "columns", "rows"


def assign_function(
    controls: list[SurfaceControl], panel_ids: list[str], layer: str, deck: int,
    tag: str | None, slot: int, spread: str = SHOWN_DECK,
) -> None:
    """One function on several pads. SHOWN_DECK: all on `deck`, in reading order. DECK_PER_COLUMN / DECK_PER_ROW:
    the selection's first column (row) plays deck 1, the next deck 2… (deck 1 again after 4), and its other decks of
    this layer are cleared (one message plays one deck in Serato). Hot cues are numbered on from `slot`, again in
    each column (row); a pad past hot cue 16 keeps what it had."""

    def panel(control: SurfaceControl) -> int:
        return panel_ids.index(control.panel) if control.panel in panel_ids else 0

    if spread == SHOWN_DECK:
        lines = [sorted(controls, key=lambda c: (panel(c), c.row, c.column))]
    else:
        across = spread == DECK_PER_COLUMN
        groups: dict[tuple[int, int], list[SurfaceControl]] = {}
        for control in controls:
            groups.setdefault((panel(control), control.column if across else control.row), []).append(control)
        lines = [
            sorted(groups[key], key=lambda c: (c.row, c.column) if across else (c.column, c.row)) for key in sorted(groups)
        ]
    for number, line in enumerate(lines):
        line_deck = deck if spread == SHOWN_DECK else DECKS[number % len(DECKS)]
        for index, control in enumerate(line):
            value = slot + index if tag == "cue_point" else slot
            if value > 15:
                break
            if spread != SHOWN_DECK:
                for other in DECKS:
                    control.set_function(layer, other, None)
            control.set_function(layer, line_deck, Function(tag, value) if tag else None)


def _next_number_in(name: str, step: int) -> str:
    """"Deck 1" → "Deck 2" (wrapping 4 → 1 for a deck); a name without a final number gets " 2"."""
    match = re.search(r"(\d+)$", name)
    if match is None:
        return f"{name} 2" if name else name
    number = int(match.group(1)) + step
    if int(match.group(1)) <= len(DECKS) and number > len(DECKS):
        number = (number - 1) % len(DECKS) + 1
    return name[: match.start()] + str(number)


class History:
    """Undo / redo for one surface: a snapshot after each change, at most `LIMIT` steps back."""

    LIMIT = 100

    def __init__(self, surface: Surface) -> None:
        self.reset(surface)

    def reset(self, surface: Surface) -> None:
        self._now = _snapshot(surface)
        self._undo: list[str] = []
        self._redo: list[str] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def record(self, surface: Surface) -> bool:
        """`surface` as it is now; False when nothing changed since the last record."""
        snapshot = _snapshot(surface)
        if snapshot == self._now:
            return False
        self._undo.append(self._now)
        del self._undo[: -self.LIMIT]
        self._redo.clear()
        self._now = snapshot
        return True

    def undo(self) -> Surface | None:
        """The surface one change back, or None."""
        if not self._undo:
            return None
        self._redo.append(self._now)
        self._now = self._undo.pop()
        return Surface.from_json(json.loads(self._now))

    def redo(self) -> Surface | None:
        """The change undone last, again, or None."""
        if not self._redo:
            return None
        self._undo.append(self._now)
        self._now = self._redo.pop()
        return Surface.from_json(json.loads(self._now))


def _snapshot(surface: Surface) -> str:
    return json.dumps(surface.to_json(), sort_keys=True)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "surface"


def path_for(directory: str | Path, name: str) -> Path:
    return Path(directory) / f"{slug(name)}{SUFFIX}"


def save(surface: Surface, directory: str | Path) -> Path:
    path = path_for(directory, surface.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(surface.to_json(), indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)
    return path


def delete(directory: str | Path, name: str) -> bool:
    """Deletes the surface file of `name` (the app's own file in the workspace)."""
    path = path_for(directory, name)
    if not path.is_file():
        return False
    path.unlink()
    return True


def load_all(directory: str | Path) -> list[Surface]:
    """Every surface in `directory`, by name; unreadable files are skipped."""
    found = []
    for path in sorted(Path(directory).glob(f"*{SUFFIX}")):
        try:
            found.append(Surface.from_json(json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(found, key=lambda s: s.name.casefold())


__all__ = [
    "CC",
    "COLOURS",
    "DECKS",
    "DECK_PER_COLUMN",
    "DECK_PER_ROW",
    "KINDS",
    "LAYERS",
    "MAIN",
    "NOTE",
    "SHOWN_DECK",
    "SPANS",
    "Function",
    "History",
    "Panel",
    "Surface",
    "SurfaceControl",
    "assign_function",
    "delete",
    "load_all",
    "panel_height",
    "panel_width",
    "path_for",
    "save",
]
