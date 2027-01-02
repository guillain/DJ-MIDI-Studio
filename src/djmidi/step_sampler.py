"""A pad matrix played as a sampler: a light runs along its steps in time (a "chenillard"), and every pad
switched on plays the sound of its lane when the light reaches it. Qt-free.

A matrix of the Designer (`atelier.surface.Panel`) becomes a sampler with a `surface.StepGrid`. Its
cells are lanes × steps: each row is a sound and the steps run left to right (a CMD LC-1's 8 rows of 4
pads: 8 sounds, 4 steps), or down when the DJ turns them (4 sounds, 8 steps). A lane's sound is the first pad of that lane that carries one (dropped
there in the Designer as for any pad), so its volume, trim and outputs are the pad's.

Time comes from a beat (`advance(beat)`), as the app's tempo sources give it (`tempo_source`, Ableton
Link, the MIDI Clock master): step N starts at beat N / per_beat, so the first step falls on the bar's 1.
Nothing here opens a port or a sound card: `StepPlayer` says what to play, `step_lights` what the real
pads should show, `LightBoard` keeps only the changes to send.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from djmidi import audio_looper
from djmidi.atelier import surface as model
from djmidi.atelier.features import Feature, LedOutput
from djmidi.pad_sounds import LightChange
from djmidi.sampler import ONE_SHOT, PadSound

BEATS_PER_BAR = 4


def direction(panel: model.Panel) -> str:
    """Which way the steps run: left to right (each row is a sound), unless the DJ turned them."""
    grid = panel.sampler
    return grid.direction if grid is not None and grid.direction else model.ACROSS


def step_count(panel: model.Panel) -> int:
    return panel.rows if direction(panel) == model.DOWN else panel.columns


def lane_count(panel: model.Panel) -> int:
    return panel.columns if direction(panel) == model.DOWN else panel.rows


def per_beat(panel: model.Panel) -> int:
    """Steps in one beat: the DJ's choice, else so that the steps make about a bar (16 → sixteenths, 8 → eighths)."""
    grid = panel.sampler
    if grid is not None and grid.per_beat:
        return grid.per_beat
    return max(1, min(4, step_count(panel) // BEATS_PER_BAR))


def cell(panel: model.Panel, lane: int, step: int) -> tuple[int, int]:
    """(column, row) of a lane's step."""
    return (lane, step) if direction(panel) == model.DOWN else (step, lane)


def lane_and_step(panel: model.Panel, column: int, row: int) -> tuple[int, int]:
    return (column, row) if direction(panel) == model.DOWN else (row, column)


def _straight(position: float, swing: int) -> float:
    """A position counted in steps, with every second step late by the swing: 50 = straight, 66 = a triplet feel
    (the second step of each pair starts at that % of the pair). The result counts in straight steps."""
    if swing <= 50:
        return position
    pair, inside = divmod(position, 2.0)
    late = swing / 50.0  # where the second step starts in the pair, in steps (1 = straight)
    if inside < late:
        return pair * 2 + inside / late
    return pair * 2 + 1 + (inside - late) / (2 - late)


def step_at(beat: float, steps: int, steps_per_beat: int, swing: int = 50) -> int:
    """The step the light is on at `beat` (the bar's 1 = step 0), every second step late by `swing`."""
    if steps <= 0:
        return 0
    return math.floor(_straight(beat * steps_per_beat, swing) + 1e-9) % steps


def nearest_step(beat: float, steps: int, steps_per_beat: int, swing: int = 50) -> int:
    """The step closest to `beat`: where a hit played live goes (a hit just before a step belongs to it)."""
    if steps <= 0:
        return 0
    position = beat * steps_per_beat
    pair = math.floor(position / 2) * 2
    late = max(50, swing) / 50.0
    starts = (pair - 2 + late, pair, pair + late, pair + 2)  # the steps around it: second of the pair before, …
    found = min(range(4), key=lambda i: abs(position - starts[i]))
    return (pair - 1 + found) % steps


def swing(panel: model.Panel) -> int:
    grid = panel.sampler
    return grid.swing if grid is not None and grid.swing in model.SWINGS else 50


def lane_swing(panel: model.Panel, lane: int) -> int:
    """A sound's own swing (the hi-hat shuffles, the kick stays straight), else the sampler's."""
    grid = panel.sampler
    own = grid.lane_swing.get(lane) if grid is not None else None
    return own if own in model.SWINGS else swing(panel)


def bars(panel: model.Panel) -> float:
    """How many bars one run along the steps lasts."""
    return step_count(panel) / per_beat(panel) / BEATS_PER_BAR


@dataclass(frozen=True)
class Lane:
    index: int
    control: model.SurfaceControl | None  # the pad whose sound the lane plays (None: no sound yet)
    sound: PadSound | None
    key: tuple[str, str, str] = ("", "", "")  # the sampler voice key, as a press of that pad (`PadEntry.key`)


def lanes(surface: model.Surface, panel: model.Panel) -> list[Lane]:
    """Each lane with the sound of its first pad that has one."""
    found = []
    for index in range(lane_count(panel)):
        source = None
        for step in range(step_count(panel)):
            control = surface.at(*cell(panel, index, step), panel.id)
            if control is not None and control.sound is not None:
                source = control
                break
        sound = source.sound if source is not None else None
        if source is None or sound is None:
            found.append(Lane(index, None, None))
        else:
            found.append(Lane(index, source, sound, (surface.name, source.name, sound.path)))
    return found


@dataclass(frozen=True)
class Hit:
    """A lane's sound to play now (always played once, from the start: a step is a hit)."""

    key: tuple[str, str, str]
    sound: PadSound
    lane: int


def as_hit(sound: PadSound) -> PadSound:
    return sound if sound.mode == ONE_SHOT else replace(sound, mode=ONE_SHOT)


class StepPlayer:
    """One running sampler: `advance(beat)` gives the hits of a step the light just reached."""

    def __init__(self, surface: model.Surface, panel: model.Panel) -> None:
        self.surface = surface
        self.panel = panel
        self.step: int | None = None
        self.queued: int | None = None  # the pattern to play from the next pass
        self.switched: int | None = None  # set when `advance` just switched to the queued pattern
        self._lanes = lanes(surface, panel)
        self._early: set[tuple[int, int]] = set()  # (lane, step) already heard: hit live just before that step
        self.rolling: tuple[int, int] | None = None  # a roll held: (its first step, its length in steps)
        self.link = 0  # where the song is (an index in the sampler's `song`) while it plays a song
        self._lane_steps: dict[int, int] = {}  # a swing of its own -> the step its sounds are on

    def rebind(self, surface: model.Surface, panel: model.Panel) -> None:
        """The surface was edited (steps switched, sounds changed): go on from the same step with it."""
        self.surface, self.panel = surface, panel
        self._lanes = lanes(surface, panel)
        if self.step is not None and self.step >= step_count(panel):
            self.step = None

    def start_roll(self) -> None:
        """A roll held: from the step playing now, its `roll` quarter beats of steps repeat until `end_roll`;
        the time keeps going underneath, so letting go lands where the sampler would be (like a DJ's loop roll)."""
        grid = self.panel.sampler
        quarters = grid.roll if grid is not None else 4
        length = max(1, min(step_count(self.panel), round(quarters * per_beat(self.panel) / 4)))
        self.rolling = (self.step or 0, length)

    def end_roll(self) -> None:
        self.rolling = None

    def shown(self, step: int) -> int:
        """The step heard and lit for the time's `step`: itself, or its place in the roll held."""
        if self.rolling is None:
            return step
        first, length = self.rolling
        steps = step_count(self.panel)
        return (first + ((step - first) % steps) % length) % steps

    def _go(self, index: int) -> None:
        grid = self.panel.sampler
        if grid is not None and switch_pattern(grid, index):
            self.switched = index

    def _new_pass(self, starting: bool) -> None:
        """The light is back on the first step (or starts): the pattern asked for, else the song's next one."""
        grid = self.panel.sampler
        if grid is None:
            return
        if self.queued is not None and not starting:
            self._go(self.queued)  # a new pass: the pattern asked for plays from its first step
            self.queued = None
        elif grid.song_on and grid.song:
            self.link = 0 if starting else (self.link + 1) % len(grid.song)
            self._go(grid.song[self.link])

    def _fresh(self, hits: list[Hit], step: int) -> list[Hit]:
        """`hits` of `step` but the ones already heard live just before it."""
        early = {lane for lane, at in self._early if at == step}
        if early:
            self._early = {(lane, at) for lane, at in self._early if not (at == step and lane in early)}
        return [hit for hit in hits if hit.lane not in early]

    def advance(self, beat: float) -> list[Hit] | None:
        """None while nothing reaches a new step, else the hits of the steps reached (a jump plays only the step
        it lands on: never a burst of late steps). Sounds with a swing of their own reach theirs on their time."""
        steps, steps_per_beat, main_swing = step_count(self.panel), per_beat(self.panel), swing(self.panel)
        step = step_at(beat, steps, steps_per_beat, main_swing)
        found: list[Hit] | None = None
        if step != self.step:
            if self.step is None or step < self.step:
                self._new_pass(self.step is None)
            self.step = step
            if self.rolling is not None:  # the roll's steps again, live hits left out (they belong to the time)
                return self.hits(self.shown(step))
            found = self._fresh(self.hits(step, lambda lane: lane_swing(self.panel, lane) == main_swing), step)
        if self.rolling is not None:
            return found
        for own in sorted({lane_swing(self.panel, lane.index) for lane in self._lanes} - {main_swing}):
            lane_step = step_at(beat, steps, steps_per_beat, own)
            if self._lane_steps.get(own) == lane_step:
                continue
            self._lane_steps[own] = lane_step
            played = self.hits(lane_step, lambda lane, own=own: lane_swing(self.panel, lane) == own)
            found = (found or []) + self._fresh(played, lane_step)
        return found

    def record(self, beat: float, column: int, row: int) -> tuple[tuple[int, int], Hit | None]:
        """A hit played live on a pad of a lane while it runs: the cell of the step nearest the beat (to switch
        on) and the lane's sound to play now. A step not reached yet is marked heard, so it doesn't sound twice."""
        lane = lane_and_step(self.panel, column, row)[0]
        own = lane_swing(self.panel, lane)
        step = nearest_step(beat, step_count(self.panel), per_beat(self.panel), own)
        if step != (self.step if own == swing(self.panel) else self._lane_steps.get(own)):
            self._early.add((lane, step))
        sound = self._lanes[lane].sound if 0 <= lane < len(self._lanes) and not muted(self.panel, lane) else None
        hit = Hit(self._lanes[lane].key, as_hit(sound), lane) if sound is not None else None
        return cell(self.panel, lane, step), hit

    def hits(self, step: int, only=None) -> list[Hit]:
        """The sounds of `step` (`only`: the lanes it keeps, by index)."""
        grid = self.panel.sampler
        if grid is None:
            return []
        found = []
        for lane in self._lanes:
            if only is not None and not only(lane.index):
                continue
            here = cell(self.panel, lane.index, step)
            if lane.sound is not None and here in grid.on and lane.index not in grid.muted:
                found.append(Hit(lane.key, accented(as_hit(lane.sound), grid, here), lane.index))
        return found

    def lane_hit(self, column: int, row: int) -> Hit | None:
        """The sound of the lane holding this cell, to hear what a step switched on will play."""
        lane = lane_and_step(self.panel, column, row)[0]
        sound = self._lanes[lane].sound if 0 <= lane < len(self._lanes) and not muted(self.panel, lane) else None
        return Hit(self._lanes[lane].key, as_hit(sound), lane) if sound is not None else None


def muted(panel: model.Panel, lane: int) -> bool:
    return panel.sampler is not None and lane in panel.sampler.muted


def toggle_mute(panel: model.Panel, lane: int) -> bool:
    """Silence a lane of the sampler, or bring it back (its steps are kept). True when it is muted now."""
    grid = panel.sampler
    if grid is None or not 0 <= lane < lane_count(panel):
        return False
    grid.muted ^= {lane}
    return lane in grid.muted


def mute_buttons(surface: model.Surface, panel: model.Panel) -> list[model.SurfaceControl]:
    """The buttons of its **Mute with** matrix that send a note, in reading order: the Nth mutes the Nth lane
    (one button per lane at most)."""
    grid = panel.sampler
    if grid is None or not grid.mute_with or grid.mute_with == panel.id:
        return []
    buttons = sorted(
        (c for c in surface.controls_of(grid.mute_with) if c.event_type == model.NOTE), key=lambda c: (c.row, c.column)
    )
    return buttons[: lane_count(panel)]


def song_button(surface: model.Surface, panel: model.Panel) -> model.SurfaceControl | None:
    """Its **Song with** button (outside the matrix), if it has one."""
    grid = panel.sampler
    name = grid.song_with if grid is not None else ""
    control = next((c for c in surface.controls if c.name == name), None) if name else None
    return control if control is not None and control.panel != panel.id else None


def toggle_song(grid: model.StepGrid) -> bool:
    """The song on or off (never on without passes); True when it changed."""
    if not grid.song and not grid.song_on:
        return False
    grid.song_on = not grid.song_on and bool(grid.song)
    return True


def mute_panels(surface: model.Surface, panel: model.Panel) -> list[model.Panel]:
    """The other matrices of the surface with buttons sending notes: each can mute the sampler's lanes."""
    return [
        other
        for other in surface.panels
        if other.id != panel.id and any(c.event_type == model.NOTE for c in surface.controls_of(other.id))
    ]


def pattern_steps(grid: model.StepGrid, index: int) -> set[tuple[int, int]]:
    """The steps of pattern `index`: the playing one's in `on`."""
    return grid.on if index == grid.pattern else grid.patterns.get(index, set())


def switch_pattern(grid: model.StepGrid, index: int) -> bool:
    """Play pattern `index`: the steps switched on now are kept as their pattern. False when it already plays."""
    if index == grid.pattern or not 0 <= index < model.PATTERNS:
        return False
    if grid.on:
        grid.patterns[grid.pattern] = set(grid.on)
        grid.pattern_accents[grid.pattern] = grid.accents & grid.on
    else:
        grid.patterns.pop(grid.pattern, None)
        grid.pattern_accents.pop(grid.pattern, None)
    grid.on = set(grid.patterns.pop(index, set()))
    grid.accents = set(grid.pattern_accents.pop(index, set())) & grid.on
    grid.pattern = index
    return True


def next_pattern(grid: model.StepGrid) -> int:
    """The pattern after the one playing among those with steps, back to the first after the last: a
    controller's button never lands on an empty pattern (a silent pass, live). The playing one when alone."""
    used = [i for i in range(model.PATTERNS) if pattern_steps(grid, i)]
    later = [i for i in used if i > grid.pattern]
    return later[0] if later else used[0] if used else grid.pattern


def copy_pattern(grid: model.StepGrid, index: int) -> bool:
    """The playing pattern's steps copied into pattern `index` (a starting point for a variation)."""
    if index == grid.pattern or not 0 <= index < model.PATTERNS:
        return False
    if grid.on:
        grid.patterns[index] = set(grid.on)
        grid.pattern_accents[index] = grid.accents & grid.on
    else:
        grid.patterns.pop(index, None)
        grid.pattern_accents.pop(index, None)
    return True


ACCENT_REST = 0.7  # once a pattern has accents, its other steps play at this share of their volume


def toggle(panel: model.Panel, column: int, row: int, accent: bool = False) -> bool:
    """Switch one step on or off; True when it is on now. `accent` (the Accent button down): a step off
    comes on accented, a step on gets its accent, an accented one loses it (it stays on)."""
    grid = panel.sampler
    if grid is None or not (0 <= column < panel.columns and 0 <= row < panel.rows):
        return False
    here = (column, row)
    if accent:
        grid.on.add(here)
        if here in grid.accents:
            grid.accents.discard(here)
        else:
            grid.accents.add(here)
        return True
    if here in grid.on:
        grid.on.discard(here)
        grid.accents.discard(here)
        return False
    grid.on.add(here)
    return True


def accented(sound: PadSound, grid: model.StepGrid, here: tuple[int, int]) -> PadSound:
    """A step's sound at its level: full when accented or when the pattern has no accent, else softer."""
    if not grid.accents & grid.on or here in grid.accents:
        return sound
    return replace(sound, volume=round(sound.volume * ACCENT_REST))


def step_lights(
    surface: model.Surface,
    panel: model.Panel,
    step: int | None,
    feature_of: Callable[[model.SurfaceControl], Feature | None],
) -> list[LightChange]:
    """What each pad of the sampler shows: a step on = its colour (the Designer's, else lit), a step off =
    out, the light's step = its colour when pressed (else lit; a step on that would look the same goes out
    for that step, so the light is always seen). Pads without recorded LED data are left out."""
    grid = panel.sampler
    if grid is None:
        return []
    found = []
    for control in surface.controls_of(panel.id):
        if not control.lit:
            continue
        feature = feature_of(control)
        if feature is None or feature.led is None:
            continue
        led = feature.led
        on = (control.column, control.row) in grid.on
        rest_value = control.light if control.light is not None else led.on_value
        lane, at = lane_and_step(panel, control.column, control.row)
        here = step is not None and at == step
        if on and lane in grid.muted:  # a silenced lane goes dark, its steps kept; the running light still passes
            on = False
        if here:
            value = control.pressed_light if control.pressed_light is not None else led.on_value
            colour = control.pressed_colour
            if on and value == rest_value:
                value, colour = led.off_value, ""
        elif on:
            value, colour = rest_value, control.colour
        else:
            value, colour = led.off_value, ""
        found.append(LightChange(feature, value, colour))
    for lane, button in enumerate(mute_buttons(surface, panel)):  # lit while its lane plays, out when muted
        feature = feature_of(button)
        if feature is None or feature.led is None:
            continue
        playing = lane not in grid.muted
        value = (button.light if button.light is not None else feature.led.on_value) if playing else feature.led.off_value
        found.append(LightChange(feature, value, button.colour if playing else ""))
    button = song_button(surface, panel)  # lit while the song plays
    feature = feature_of(button) if button is not None else None
    if feature is not None and feature.led is not None:
        on = grid.song_on and bool(grid.song)
        value = (button.light if button.light is not None else feature.led.on_value) if on else feature.led.off_value
        found.append(LightChange(feature, value, button.colour if on else ""))
    return found


def grid_palette(leds: Iterable[LedOutput]) -> list[str]:
    """The colour names every pad of a grid has in its recorded chart (Check a Controller → Lights), in the
    order of their values: what its steps and its running light can show."""
    names: list[str] | None = None
    for led in leds:
        own = [name for _value, name in sorted(led.colours)]
        names = own if names is None else [name for name in names if name in own]
    seen: list[str] = []
    for name in names or []:
        if name not in seen:
            seen.append(name)
    return seen


def default_colours(led: LedOutput) -> tuple[str, str]:
    """(steps switched on, running light) for a grid nobody coloured yet, from its recorded chart only: the steps
    in its first colour that is neither its usual lit value nor off, the light as usually lit; ("", "") = none
    recorded (both lit as usual, the light then shown by putting a lit step out)."""
    usual = next((name for value, name in led.colours if value == led.on_value), "")
    step = next(
        (name for value, name in sorted(led.colours) if value not in (led.on_value, led.off_value) and name != usual), ""
    )
    return (step, usual) if step else ("", "")


def loop_buttons(surfaces: Iterable[model.Surface]) -> list[tuple[model.Surface, model.SurfaceControl]]:
    """The looper's buttons (a sampler's **Loop with**), each once."""
    found: list[tuple[model.Surface, model.SurfaceControl]] = []
    for surface, panel in sampler_panels(surfaces):
        name = panel.sampler.loop_with if panel.sampler is not None else ""
        control = next((c for c in surface.controls if c.name == name), None) if name else None
        if control is not None and control.panel != panel.id and all(c is not control for _s, c in found):
            found.append((surface, control))
    return found


def loop_light(
    control: model.SurfaceControl, state: str, seconds: float, feature_of: Callable[[model.SurfaceControl], Feature | None]
) -> LightChange | None:
    """What the looper's button shows for the looper's `state` at `seconds` (for the blinking), with the
    values its LED was given in the Designer (colour at rest, colour when pressed), else its LED's on / off:

    no loop: off · waiting for the bar: the pressed colour, blinking fast · recording: the pressed colour ·
    playing: the colour at rest · adding a layer: the pressed and rest colours in turn · stopped: the colour at
    rest, blinking slowly. None when the button has no LED the app knows."""
    feature = feature_of(control)
    if feature is None or feature.led is None:
        return None
    led = feature.led
    rest = (control.light if control.light is not None else led.on_value, control.colour)
    pressed = (control.pressed_light if control.pressed_light is not None else led.on_value, control.pressed_colour)
    off = (led.off_value, "")
    fast, slow = int(seconds * 4) % 2 == 0, int(seconds * 1.5) % 2 == 0
    value, colour = {
        audio_looper.EMPTY: off,
        audio_looper.WAITING: pressed if fast else off,
        audio_looper.RECORDING: pressed,
        audio_looper.PLAYING: rest,
        audio_looper.LAYERING: pressed if fast else rest,
        audio_looper.STOPPED: rest if slow else off,
    }.get(state, off)
    return LightChange(feature, value, colour)


class LightBoard:
    """The last value sent to each LED, so a step sends only what changed (two lanes of pads, not the grid)."""

    def __init__(self) -> None:
        self._sent: dict[str, int] = {}

    def changes(self, lights: Iterable[LightChange]) -> list[LightChange]:
        out = []
        for light in lights:
            if self._sent.get(light.feature.id) != light.value:
                self._sent[light.feature.id] = light.value
                out.append(light)
        return out

    def forget(self) -> None:
        self._sent.clear()


def sampler_panels(surfaces: Iterable[model.Surface]) -> list[tuple[model.Surface, model.Panel]]:
    return [(surface, panel) for surface in surfaces for panel in surface.panels if panel.sampler is not None]


@dataclass(frozen=True)
class StepPress:
    """A live press on a sampler: a step to switch (`cell`), its start/stop button (`cell` None), or its
    looper's button (`loop`), its next-pattern button (`next_pattern`), a button of its Mute with matrix
    (`mute_lane`), its roll button (`roll`, which also answers its release)."""

    surface: str
    panel: str
    controller: str
    cell: tuple[int, int] | None
    loop: bool = False
    next_pattern: bool = False
    mute_lane: int | None = None  # a button of its Mute with matrix: mutes or brings back this lane
    roll: bool = False  # its roll button: held = a roll, let go = back in time
    song: bool = False  # its song button: the song on or off


class StepPressMap:
    """Live messages → presses on the samplers' pads and on their start/stop buttons."""

    def __init__(self, surfaces: Iterable[model.Surface]) -> None:
        self._found: dict[tuple[str, int, int], list[StepPress]] = {}
        for surface, panel in sampler_panels(surfaces):
            grid = panel.sampler
            assert grid is not None
            for control in surface.controls_of(panel.id):
                if control.event_type == model.NOTE:
                    press = StepPress(surface.name, panel.id, surface.controller, (control.column, control.row))
                    self._found.setdefault(control.message(), []).append(press)
            for name, loop, following in ((grid.start_stop, False, False), (grid.loop_with, True, False), (grid.next_with, False, True)):
                button = None if not name else next((c for c in surface.controls if c.name == name), None)
                if button is not None and button.panel != panel.id:
                    press = StepPress(surface.name, panel.id, surface.controller, None, loop, following)
                    self._found.setdefault(button.message(), []).append(press)
            roll = None if not grid.roll_with else next((c for c in surface.controls if c.name == grid.roll_with), None)
            if roll is not None and roll.panel != panel.id:
                press = StepPress(surface.name, panel.id, surface.controller, None, roll=True)
                self._found.setdefault(roll.message(), []).append(press)
            song = song_button(surface, panel)
            if song is not None:
                press = StepPress(surface.name, panel.id, surface.controller, None, song=True)
                self._found.setdefault(song.message(), []).append(press)
            for lane, button in enumerate(mute_buttons(surface, panel)):
                press = StepPress(surface.name, panel.id, surface.controller, None, mute_lane=lane)
                self._found.setdefault(button.message(), []).append(press)

    def __bool__(self) -> bool:
        return bool(self._found)

    def match(self, event_type: str, channel: int, number: int, port_controller: str | None = None) -> list[StepPress]:
        kind = model.NOTE if event_type in ("Note On", "Note Off", model.NOTE) else model.CC if event_type == model.CC else None
        if kind is None:
            return []
        return [
            press
            for press in self._found.get((kind, channel, number), [])
            if not press.controller or port_controller is None or press.controller == port_controller
        ]
