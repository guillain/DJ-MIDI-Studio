"""Mix styles: a set that alternates blocks of two (or more) groups of styles,
e.g. reggae / ragga / dub with psytrance, drum & bass, tribe or hardcore.

Qt-free. Within a block, tracks follow each other at their real BPM (within the
tolerance). A switch to the next group may also go by half or double time: dub
at 72 BPM mixes into psytrance at 144, ragga at 87 into drum & bass at 174.
Keys are preferred, never required: a compatible key costs nothing, an unknown
key a little and a clash more, so a clash is chosen only when nothing better is
there. Nothing here reads or writes a file.
"""

from __future__ import annotations

import random
from bisect import bisect_left, bisect_right
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from djmidi.library.playlist import is_camelot_compatible

# The ratios a switch between groups may use: the same tempo, double, half.
SWITCH_RATIOS = (1.0, 2.0, 0.5)
DEFAULT_BLOCK_LENGTH = 3
MAX_BLEND_LENGTH = 200
DEFAULT_TRACK_SECONDS = 300.0
# Key costs, against a BPM gap that costs up to 1.0 at the tolerance.
KEY_UNKNOWN_COST = 0.5
KEY_CLASH_COST = 1.5
OPENERS_TRIED = 8
LOOKAHEAD = 12
# Another version (a seed) picks among the options this close to the best one,
# so a variation never trades a matching key for an unknown one.
VARIATION_MARGIN = 0.5
# A track to avoid (played lately) costs about an unknown key and a half: taken
# only when nothing fresh follows as well. None as a cost = never taken.
AVOID_COST = 0.75
# Tempo curves: the tempo stays where the mix takes it, climbs, falls, or
# climbs to a peak two thirds in and comes back down to where it opened.
STEADY, RISE, FALL, PEAK = "steady", "rise", "fall", "peak"
CURVES = (STEADY, RISE, FALL, PEAK)
PEAK_AT = 2 / 3


@dataclass(frozen=True)
class _Prefs:
    lengths: tuple[int, ...]  # block length per group (the last one for any further group)
    curve: tuple[str, float, float, float] | None  # (shape, low, high, plan seconds)
    curve_weight: float
    avoid: frozenset[str]
    avoid_cost: float | None

    def length(self, group: int) -> int:
        return self.lengths[min(group, len(self.lengths) - 1)]


@dataclass(frozen=True)
class BlendTrack:
    path: str
    bpm: float
    style: str
    camelot_key: str | None = None
    duration: float | None = None


@dataclass(frozen=True)
class Link:
    """How `after` follows `before`: `after.bpm ≈ before.bpm × ratio`."""

    ratio: float
    gap_pct: float
    key_ok: bool | None

    @property
    def tempo_change(self) -> bool:
        return self.ratio != 1.0


@dataclass(frozen=True)
class BlendStep:
    path: str
    group: int
    link: Link | None  # None for the opener


@dataclass(frozen=True)
class StyleBlend:
    steps: tuple[BlendStep, ...]
    duration_seconds: float
    duration_known: bool
    reached_target: bool
    groups_used: frozenset[int] = field(default_factory=frozenset)

    @property
    def paths(self) -> list[str]:
        return [step.path for step in self.steps]

    @property
    def switches(self) -> int:
        return sum(
            1 for before, after in zip(self.steps, self.steps[1:], strict=False) if before.group != after.group
        )


def link(before: BlendTrack, after: BlendTrack, tolerance_pct: float, ratios: Sequence[float] = (1.0,)) -> Link | None:
    """The closest tempo link from `before` to `after` among `ratios`, or None
    when none is within `tolerance_pct`. Ties keep the earlier ratio (1× first)."""
    if before.bpm <= 0 or after.bpm <= 0:
        return None
    best: tuple[float, float] | None = None
    for ratio in ratios:
        target = before.bpm * ratio
        gap = abs(after.bpm - target) / target * 100.0
        if gap <= tolerance_pct and (best is None or gap < best[1]):
            best = (ratio, gap)
    if best is None:
        return None
    key_ok = (
        is_camelot_compatible(before.camelot_key, after.camelot_key)
        if before.camelot_key and after.camelot_key
        else None
    )
    return Link(best[0], best[1], key_ok)


def link_cost(found: Link, tolerance_pct: float) -> float:
    cost = found.gap_pct / tolerance_pct if tolerance_pct > 0 else 0.0
    if found.key_ok is None:
        cost += KEY_UNKNOWN_COST
    elif not found.key_ok:
        cost += KEY_CLASH_COST
    return cost


def group_of(style: str, groups: Sequence[Collection[str]]) -> int | None:
    return next((index for index, styles in enumerate(groups) if style in styles), None)


def blend_styles(
    tracks: Sequence[BlendTrack],
    groups: Sequence[Collection[str]],
    block_length: int | Sequence[int] = DEFAULT_BLOCK_LENGTH,
    target_duration_seconds: float | None = None,
    tolerance_pct: float = 6.0,
    start: str | None = None,
    order: Sequence[int] | None = None,
    seed: int | None = None,
    rising: bool = False,
    avoid: Collection[str] = frozenset(),
    curve: str = STEADY,
    curve_weight: float = 1.0,
    avoid_cost: float | None = AVOID_COST,
) -> StyleBlend:
    """A set that plays `block_length` tracks of group 0, then of group 1, …
    and around again, each mix within `tolerance_pct` (switches also by half
    or double time), until `target_duration_seconds` (or as long as it goes).
    `order` gives the round of groups instead (e.g. ``[0, 1, 0, 2]``: roots,
    psy, roots, drum & bass); it starts with group 0.

    A block ends early when its group has no compatible track left, and runs
    longer when no later group of the round can be reached from it yet (an
    unreachable group is skipped). Tries a few openers of group 0 and keeps
    the longest result. A `seed` gives another version: other openers, and
    a pick among the near-best options instead of always the best. `rising`
    makes the tempo climb: it opens in the slowest quarter of group 0 and
    aims, track after track, at a tempo that rises evenly to group 0's
    fast end (its 90th percentile) by the end (half/double time count as the same tempo).
    `curve` gives the shape instead (`RISE` = `rising`, `FALL` from the fast
    end down to the slow one, `PEAK` up to the fast end two thirds in and back
    down), followed more loosely or more strictly with `curve_weight` (1 = the
    distance to the tempo due counts like a BPM gap).
    Tracks in `avoid` (paths, e.g. played lately) cost `avoid_cost` more: used
    only when nothing else follows as well, and never as the opener if another
    can; `avoid_cost=None` leaves them out altogether.
    `block_length` may differ per group: ``(3, 2)`` = three tracks of group 0,
    two of each other group."""
    avoid = frozenset(avoid)
    if rising and curve == STEADY:
        curve = RISE
    rng = random.Random(seed) if seed is not None else None
    groups = [frozenset(styles) for styles in groups]
    if not any(groups):
        return StyleBlend((), 0.0, False, False)
    lengths = (block_length,) if isinstance(block_length, int) else tuple(block_length) or (DEFAULT_BLOCK_LENGTH,)
    lengths = tuple(max(1, int(length)) for length in lengths)
    pool = [
        (track, index)
        for track in tracks
        if track.bpm and track.bpm > 0 and (index := group_of(track.style, groups)) is not None
    ]
    members: dict[int, list[BlendTrack]] = {}
    for track, index in pool:
        members.setdefault(index, []).append(track)
    by_group = {index: _Group(tracks_of) for index, tracks_of in members.items()}
    if 0 not in by_group:
        return StyleBlend((), 0.0, False, False)
    rounds = [index for index in (order if order is not None else range(len(groups))) if index in by_group]
    if not rounds or rounds[0] != 0:
        rounds = [0, *rounds]
    wanted = set(rounds)

    firsts = by_group[0].tracks  # by BPM
    shape: tuple[str, float, float, float] | None = None
    if curve in (RISE, FALL, PEAK):
        plan = target_duration_seconds or min(len(pool), MAX_BLEND_LENGTH) * DEFAULT_TRACK_SECONDS
        # The 10th and 90th percentiles, not a stray outlier.
        low = firsts[len(firsts) // 10].bpm
        high = firsts[min(len(firsts) - 1, len(firsts) * 9 // 10)].bpm
        shape = (curve, low, high, plan)
    prefs = _Prefs(lengths, shape, max(0.0, curve_weight), avoid, avoid_cost)

    def build(opener: BlendTrack) -> StyleBlend:
        return _walk(opener, by_group, rounds, target_duration_seconds, tolerance_pct, rng, prefs)
    openers = [track for track in by_group[0].tracks if start is None or track.path == start]
    if start is not None:
        return build(openers[0]) if openers else StyleBlend((), 0.0, False, False)
    onward = _onward_counts(by_group[0].tracks, tolerance_pct)
    ranked = sorted(openers, key=lambda track: (-onward[track.path], track.path))
    quarter = max(1, len(firsts) // 4)
    if curve in (RISE, PEAK):  # open in the slowest quarter of the first side
        ranked = [track for track in ranked if track.bpm <= firsts[quarter - 1].bpm]
    elif curve == FALL:  # open in its fastest quarter
        ranked = [track for track in ranked if track.bpm >= firsts[-quarter].bpm]
    if avoid:
        fresh = [track for track in ranked if track.path not in avoid]
        ranked = fresh if fresh or avoid_cost is None else ranked
    if not ranked:
        return StyleBlend((), 0.0, False, False)
    if rng is not None:
        ranked = ranked[: OPENERS_TRIED * 4]
        rng.shuffle(ranked)
    best: StyleBlend | None = None
    for opener in ranked[:OPENERS_TRIED]:
        result = build(opener)
        if best is None or _score(result) > _score(best):
            best = result
        if (best.reached_target or len(best.steps) >= MAX_BLEND_LENGTH) and best.groups_used >= wanted:
            break
    assert best is not None
    return best


class _Group:
    """One group's tracks sorted by BPM, to look only at a BPM window."""

    def __init__(self, tracks: Sequence[BlendTrack]) -> None:
        self.tracks = sorted(tracks, key=lambda track: (track.bpm, track.path))
        self._bpms = [track.bpm for track in self.tracks]

    def near(self, bpm: float, tolerance_pct: float, ratios: Sequence[float] = (1.0,)) -> list[BlendTrack]:
        """The tracks within the tolerance of `bpm × ratio`, for each ratio."""
        factor = tolerance_pct / 100.0
        found: list[BlendTrack] = []
        for ratio in ratios:
            target = bpm * ratio
            low = bisect_left(self._bpms, target * (1 - factor))
            high = bisect_right(self._bpms, target * (1 + factor))
            found.extend(self.tracks[low:high])
        return found


def _score(result: StyleBlend) -> tuple[bool, int, float, int]:
    return result.reached_target, len(result.groups_used), result.duration_seconds, len(result.steps)


def _onward_counts(tracks: Sequence[BlendTrack], tolerance_pct: float) -> dict[str, int]:
    """For each track, how many others are within the tolerance at the same
    tempo (keys aside): the openers most likely to start a long block."""
    bpms = sorted(track.bpm for track in tracks)
    factor = tolerance_pct / 100.0
    return {
        track.path: bisect_right(bpms, track.bpm * (1 + factor)) - bisect_left(bpms, track.bpm * (1 - factor)) - 1
        for track in tracks
    }


def _walk(
    opener: BlendTrack,
    by_group: Mapping[int, _Group],
    rounds: Sequence[int],
    target: float | None,
    tolerance_pct: float,
    rng: random.Random | None,
    prefs: _Prefs,
) -> StyleBlend:
    """With a tempo curve, each pick aims at the tempo due at that point of
    the set."""
    used = {opener.path}
    steps = [BlendStep(opener.path, 0, None)]
    durations = [opener.duration]
    current, position, in_block = opener, 0, 1
    tempo = opener.bpm  # the current track's tempo in the opener's frame (half/double time undone)

    def running() -> float:
        return sum(seconds or DEFAULT_TRACK_SECONDS for seconds in durations)

    def aim() -> tuple[float, float] | None:
        if prefs.curve is None:
            return None
        return tempo, _due(prefs.curve, opener.bpm, running())

    def switch() -> tuple[int, list] | None:
        """The next group of the round reachable from `current`, skipping
        unreachable ones: its position and options."""
        group = rounds[position]
        for ahead in range(1, len(rounds)):
            later = (position + ahead) % len(rounds)
            if rounds[later] == group:
                continue
            found = _options(current, by_group, rounds[later], used, tolerance_pct, True, aim(), prefs)
            if found:
                return later, found
        return None

    while len(steps) < MAX_BLEND_LENGTH and (target is None or running() < target):
        group = rounds[position]
        full = in_block >= prefs.length(group)
        same = None if full else _options(current, by_group, group, used, tolerance_pct, False, aim(), prefs)
        moved = switch() if not same else None
        if moved is not None:
            position, options = moved  # a new block (or this one ended early)
        else:
            options = same or _options(current, by_group, group, used, tolerance_pct, False, aim(), prefs)  # the block runs on
        if not options:
            break
        group = rounds[position]
        chosen, found = _pick(options, by_group, group, used, tolerance_pct, rng)
        in_block = 1 if moved is not None else in_block + 1
        used.add(chosen.path)
        steps.append(BlendStep(chosen.path, group, found))
        durations.append(chosen.duration)
        tempo *= chosen.bpm / (current.bpm * found.ratio)
        current = chosen
    total = sum(seconds or 0.0 for seconds in durations)
    reached = target is not None and running() >= target
    return StyleBlend(tuple(steps), total, all(durations), reached, frozenset(step.group for step in steps))


def _due(curve: tuple[str, float, float, float], start: float, elapsed: float) -> float:
    """The tempo due `elapsed` seconds in, for a set that opened at `start`."""
    shape, low, high, plan = curve
    done = min(1.0, elapsed / plan) if plan > 0 else 1.0
    if shape == RISE:
        return start + (high - start) * done
    if shape == FALL:
        return start + (low - start) * done
    if done <= PEAK_AT:  # PEAK
        return start + (high - start) * done / PEAK_AT
    return high + (start - high) * (done - PEAK_AT) / (1 - PEAK_AT)


def _options(
    current: BlendTrack,
    by_group: Mapping[int, _Group],
    group: int,
    used: set[str],
    tolerance_pct: float,
    switching: bool,
    aim: tuple[float, float] | None = None,
    prefs: _Prefs | None = None,
) -> list[tuple[float, BlendTrack, Link]]:
    """The tracks of `group` that can follow `current`, cheapest first. With
    `aim` = (current's tempo in the set's frame, the tempo due now), the BPM
    cost is the distance to the tempo due instead of the gap."""
    ratios = SWITCH_RATIOS if switching else (1.0,)
    found = []
    seen: set[str] = set()
    members = by_group.get(group)
    for candidate in members.near(current.bpm, tolerance_pct, ratios) if members else ():
        if candidate.path in used or candidate.path in seen:
            continue
        seen.add(candidate.path)
        avoided = prefs is not None and candidate.path in prefs.avoid
        if avoided and prefs.avoid_cost is None:
            continue
        connection = link(current, candidate, tolerance_pct, ratios)
        if connection is not None:
            cost = link_cost(connection, tolerance_pct)
            if aim is not None and tolerance_pct > 0:
                frame, due = aim
                reached = frame * candidate.bpm / (current.bpm * connection.ratio)
                # Weight 0 = the plain gap (steady), 1 = the distance to the tempo due
                # instead of the gap, more = that distance outweighs the keys.
                weight = prefs.curve_weight if prefs is not None else 1.0
                distance = abs(reached - due) / due * 100.0
                cost += (weight * distance - min(weight, 1.0) * connection.gap_pct) / tolerance_pct
            if avoided:
                cost += prefs.avoid_cost
            found.append((cost, candidate, connection))
    found.sort(key=lambda option: (option[0], option[1].path))
    return found


def _pick(
    options: list[tuple[float, BlendTrack, Link]],
    by_group: Mapping[int, _Group],
    group: int,
    used: set[str],
    tolerance_pct: float,
    rng: random.Random | None = None,
) -> tuple[BlendTrack, Link]:
    """The cheapest option that still leads somewhere: among the cheapest few,
    one with a track of its own group to follow beats a dead end. With `rng`,
    the near-best options come in a random order."""
    members = by_group.get(group)
    first = options[:LOOKAHEAD]
    if rng is not None:
        close = [option for option in first if option[0] < options[0][0] + VARIATION_MARGIN]
        rng.shuffle(close)
        first = close + [option for option in first if option not in close]
    for _cost, candidate, connection in first:
        if members is not None and any(
            other.path not in used and other.path != candidate.path
            for other in members.near(candidate.bpm, tolerance_pct)
        ):
            return candidate, connection
    _cost, candidate, connection = first[0]
    return candidate, connection


@dataclass(frozen=True)
class SwapOption:
    """A track that can take a step's place: how it comes in from the track
    before (None for the opener) and goes into the one after (None at the end)."""

    track: BlendTrack
    into: Link | None
    onward: Link | None
    cost: float


def swap_options(
    blend: StyleBlend,
    index: int,
    tracks: Sequence[BlendTrack],
    groups: Sequence[Collection[str]],
    tolerance_pct: float = 6.0,
    tried: Collection[str] = (),
    limit: int = 12,
) -> list[SwapOption]:
    """The other tracks of the same group that mix from the track before
    `index` and into the one after (1× inside a block, also ½×/2× at a
    switch), best first, at most `limit`. `tried` = paths not to offer."""
    if not 0 <= index < len(blend.steps):
        return []
    by_path = {track.path: track for track in tracks}
    step = blend.steps[index]
    before = blend.steps[index - 1] if index > 0 else None
    after = blend.steps[index + 1] if index + 1 < len(blend.steps) else None
    used = set(blend.paths) | set(tried)
    wanted = frozenset(groups[step.group]) if step.group < len(groups) else frozenset()

    def ratios(first_group: int, second_group: int) -> Sequence[float]:
        return (1.0,) if first_group == second_group else SWITCH_RATIOS

    found: list[SwapOption] = []
    for candidate in tracks:
        if candidate.path in used or candidate.style not in wanted or not candidate.bpm or candidate.bpm <= 0:
            continue
        cost = 0.0
        into = onward = None
        if before is not None:
            into = link(by_path[before.path], candidate, tolerance_pct, ratios(before.group, step.group))
            if into is None:
                continue
            cost += link_cost(into, tolerance_pct)
        if after is not None:
            onward = link(candidate, by_path[after.path], tolerance_pct, ratios(step.group, after.group))
            if onward is None:
                continue
            cost += link_cost(onward, tolerance_pct)
        found.append(SwapOption(candidate, into, onward, cost))
    found.sort(key=lambda option: (option.cost, option.track.path))
    return found[:limit]


def swap_step(
    blend: StyleBlend,
    index: int,
    tracks: Sequence[BlendTrack],
    groups: Sequence[Collection[str]],
    tolerance_pct: float = 6.0,
    tried: Collection[str] = (),
    path: str | None = None,
) -> StyleBlend | None:
    """`blend` with its `index`-th track replaced by `path` (one of
    `swap_options`), or by the best option; None when there is none."""
    options = swap_options(blend, index, tracks, groups, tolerance_pct, tried, limit=len(tracks))
    chosen = next((option for option in options if path is None or option.track.path == path), None)
    if chosen is None:
        return None
    by_path = {track.path: track for track in tracks}
    steps = list(blend.steps)
    step = steps[index]
    steps[index] = BlendStep(chosen.track.path, step.group, chosen.into)
    if index + 1 < len(steps):
        after = steps[index + 1]
        steps[index + 1] = BlendStep(after.path, after.group, chosen.onward)
    durations = [by_path[each.path].duration for each in steps]
    return StyleBlend(
        tuple(steps), sum(seconds or 0.0 for seconds in durations), all(durations), blend.reached_target, blend.groups_used
    )


__all__ = [
    "CURVES",
    "DEFAULT_BLOCK_LENGTH",
    "FALL",
    "PEAK",
    "RISE",
    "STEADY",
    "SWITCH_RATIOS",
    "BlendStep",
    "BlendTrack",
    "Link",
    "StyleBlend",
    "SwapOption",
    "blend_styles",
    "group_of",
    "link",
    "link_cost",
    "swap_options",
    "swap_step",
]
