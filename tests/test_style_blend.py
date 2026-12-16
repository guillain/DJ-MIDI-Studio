from itertools import pairwise

from djmidi.library.style_blend import BlendTrack, blend_styles, link

DUB = {"Electro%%Dub"}
TEK = {"Tek%%PsyTrance", "Electro%%Drum & Bass"}


def _track(path, bpm, style, key=None, duration=300.0):
    return BlendTrack(path, bpm, style, key, duration)


def test_link_goes_by_half_or_double_time_only_when_allowed():
    dub = _track("dub", 72.0, "Electro%%Dub", "8A")
    psy = _track("psy", 145.0, "Tek%%PsyTrance", "8A")
    assert link(dub, psy, 6.0) is None  # same tempo only
    found = link(dub, psy, 6.0, (1.0, 2.0, 0.5))
    assert found.ratio == 2.0 and found.tempo_change and found.key_ok is True
    assert round(found.gap_pct, 2) == 0.69
    back = link(psy, dub, 6.0, (1.0, 2.0, 0.5))
    assert back.ratio == 0.5
    assert link(dub, _track("x", 72.5, "Electro%%Dub"), 6.0).key_ok is None  # unknown key


def test_blocks_alternate_and_switch_by_double_time():
    tracks = [
        _track("dub1", 70.0, "Electro%%Dub", "8A"),
        _track("dub2", 71.0, "Electro%%Dub", "8A"),
        _track("dub3", 72.0, "Electro%%Dub", "9A"),
        _track("psy1", 144.0, "Tek%%PsyTrance", "9A"),
        _track("psy2", 145.0, "Tek%%PsyTrance", "9A"),
        _track("dnb1", 146.0, "Electro%%Drum & Bass", "10A"),
        _track("dub4", 73.0, "Electro%%Dub", "10A"),
        _track("techno", 130.0, "Electro%%Techno", "8A"),  # in no group: never used
    ]
    blend = blend_styles(tracks, [DUB, TEK], block_length=3)
    groups = [step.group for step in blend.steps]
    assert groups == [0, 0, 0, 1, 1, 1, 0]
    assert "techno" not in blend.paths
    switch = blend.steps[3].link
    assert switch.ratio == 2.0 and switch.key_ok is True
    assert blend.steps[6].link.ratio == 0.5
    assert blend.switches == 2 and blend.groups_used == {0, 1}


def test_keys_are_preferred_not_required():
    tracks = [
        _track("a", 70.0, "Electro%%Dub", "8A"),
        _track("clash", 70.5, "Electro%%Dub", "3B"),
        _track("match", 71.5, "Electro%%Dub", "9A"),
        _track("nokey", 70.2, "Electro%%Dub", None),
    ]
    blend = blend_styles(tracks, [DUB], block_length=4, start="a")
    assert blend.paths[1] == "match"  # a compatible key beats a closer tempo
    assert set(blend.paths) == {"a", "clash", "match", "nokey"}  # no track is refused for its key


def test_a_block_runs_on_when_the_next_group_is_out_of_reach_and_stops_at_the_target():
    tracks = [_track(f"dub{i}", 70.0 + i * 0.5, "Electro%%Dub") for i in range(6)]
    tracks.append(_track("hardcore", 200.0, "Tek%%HardCore"))  # neither 1× nor 2× of ~72
    blend = blend_styles(tracks, [DUB, {"Tek%%HardCore"}], block_length=2, target_duration_seconds=4 * 300)
    assert len(blend.steps) == 4 and all(step.group == 0 for step in blend.steps)
    assert blend.reached_target and blend.duration_known and blend.duration_seconds == 1200


def test_nothing_to_blend():
    assert blend_styles([], [DUB, TEK]).steps == ()
    assert blend_styles([_track("psy", 145.0, "Tek%%PsyTrance")], [DUB, TEK]).steps == ()  # no opener in group 0
    assert blend_styles([_track("dub", 70.0, "Electro%%Dub")], []).steps == ()


def test_an_order_rotates_the_other_styles_with_the_first_between():
    from djmidi.library.style_blend import BlendTrack, blend_styles

    tracks = [BlendTrack(f"/dub{n}", 70.0 + n * 0.1, "Dub", "8A", 300.0) for n in range(6)]
    tracks += [BlendTrack(f"/psy{n}", 142.0 + n * 0.1, "Psy", "8A", 300.0) for n in range(2)]
    tracks += [BlendTrack(f"/dnb{n}", 140.0 + n * 0.1, "DnB", "8A", 300.0) for n in range(2)]
    tracks += [BlendTrack("/tribe", 300.0, "Tribe", "8A", 300.0)]  # out of reach: skipped, not a dead end
    blend = blend_styles(tracks, [{"Dub"}, {"Psy"}, {"DnB"}, {"Tribe"}], block_length=2, order=[0, 1, 0, 2, 0, 3])
    groups = [step.group for step in blend.steps]
    assert groups == [0, 0, 1, 1, 0, 0, 2, 2, 0, 0]


def test_another_version_varies_the_tracks_but_keeps_the_rules():
    tracks = [_track(f"dub{i}", 70.0 + i * 0.2, "Electro%%Dub", "8A") for i in range(20)]
    tracks += [_track(f"psy{i}", 142.0 + i * 0.3, "Tek%%PsyTrance", "8A") for i in range(20)]
    tracks.append(_track("clash", 70.1, "Electro%%Dub", "3B"))
    best = blend_styles(tracks, [DUB, TEK], block_length=3, target_duration_seconds=3600)
    assert blend_styles(tracks, [DUB, TEK], block_length=3, target_duration_seconds=3600) == best  # no seed: stable
    versions = [blend_styles(tracks, [DUB, TEK], 3, 3600, seed=seed) for seed in (1, 2, 3)]
    assert any(version.paths != best.paths for version in versions)
    for version in versions:
        assert version.reached_target and version.groups_used == {0, 1}
        assert "clash" not in version.paths  # a variation never trades a matching key for a clash
        assert all(step.link is None or step.link.key_ok for step in version.steps)


def test_a_rising_tempo_opens_low_and_climbs_evenly():
    tracks = [_track(f"dub{i}", 68.0 + (i * 7) % 12 * 0.5, "Electro%%Dub", "8A") for i in range(12)]
    tracks += [_track(f"psy{i}", 136.0 + (i * 5) % 12, "Tek%%PsyTrance", "8A") for i in range(12)]
    by_path = {track.path: track for track in tracks}

    def tempos(blend):  # at the dub tempo: psytrance counts half
        return [by_path[p].bpm / (2 if by_path[p].bpm > 100 else 1) for p in blend.paths]

    flat = tempos(blend_styles(tracks, [DUB, TEK], block_length=3))
    rising = blend_styles(tracks, [DUB, TEK], block_length=3, rising=True)
    climb = tempos(rising)
    assert flat != sorted(flat)  # without it the tempo wanders
    assert climb[0] == 68.0 and climb[-1] >= 73.0
    assert all(after >= before - 0.6 for before, after in pairwise(climb))  # no real drop
    assert rising.groups_used == {0, 1} and len(rising.steps) >= 20


def test_tracks_to_avoid_are_left_aside_while_others_mix_in():
    tracks = [_track(f"dub{i}", 70.0 + i * 0.1, "Electro%%Dub", "8A") for i in range(8)]
    tracks += [_track(f"psy{i}", 140.0 + i * 0.2, "Tek%%PsyTrance", "8A") for i in range(8)]
    avoid = {"dub0", "dub1", "psy0", "psy1"}
    fresh = blend_styles(tracks, [DUB, TEK], block_length=3, target_duration_seconds=12 * 300, avoid=avoid)
    assert fresh.reached_target and not avoid & set(fresh.paths)
    everything = blend_styles(tracks, [DUB, TEK], block_length=3, avoid=avoid)  # no target: all of them
    assert len(everything.steps) == 16 and everything.paths[0] not in avoid  # used last, never to open


def test_swap_step_keeps_the_mix_on_both_sides():
    from djmidi.library.style_blend import swap_step

    tracks = [_track(f"dub{i}", 70.0 + i * 0.2, "Electro%%Dub", "8A") for i in range(6)]
    tracks += [_track(f"psy{i}", 140.0 + i * 0.4, "Tek%%PsyTrance", "8A") for i in range(6)]
    tracks.append(_track("far", 90.0, "Electro%%Dub", "8A"))  # mixes with nothing
    blend = blend_styles(tracks, [DUB, TEK], block_length=2, target_duration_seconds=6 * 300)
    middle = 2  # the first psy track: a switch from dub, by double time
    swapped = swap_step(blend, middle, tracks, [DUB, TEK])
    assert swapped is not None and swapped.paths[middle] != blend.paths[middle]
    assert swapped.paths[middle].startswith("psy") and "far" not in swapped.paths
    assert swapped.steps[middle].link.ratio == 2.0 and swapped.steps[middle + 1].link is not None
    assert swapped.paths[:middle] == blend.paths[:middle] and swapped.paths[middle + 1:] == blend.paths[middle + 1:]
    tried = {blend.paths[middle], swapped.paths[middle]}
    again = swap_step(swapped, middle, tracks, [DUB, TEK], tried=tried)
    assert again is None or again.paths[middle] not in tried
    assert swap_step(blend, 99, tracks, [DUB, TEK]) is None


def test_curves_strength_blocks_per_side_and_left_out_tracks():
    tracks = [_track(f"dub{i}", 68.0 + i * 0.5, "Electro%%Dub", "8A") for i in range(12)]
    tracks += [_track(f"psy{i}", 136.0 + i, "Tek%%PsyTrance", "8A") for i in range(12)]
    by_path = {track.path: track for track in tracks}

    def tempos(blend):
        return [by_path[p].bpm / (2 if by_path[p].bpm > 100 else 1) for p in blend.paths]

    target = 12 * 300
    fall = tempos(blend_styles(tracks, [DUB, TEK], 3, target, curve="fall"))
    assert fall[0] >= 72.0 and fall[-1] < fall[0]
    peak = tempos(blend_styles(tracks, [DUB, TEK], 3, target, curve="peak"))
    top = peak.index(max(peak))
    assert 0 < top < len(peak) - 1 and peak[-1] < max(peak)
    sides = blend_styles(tracks, [DUB, TEK], (3, 1), target)
    assert [step.group for step in sides.steps][:8] == [0, 0, 0, 1, 0, 0, 0, 1]
    out = blend_styles(tracks, [DUB, TEK], 3, avoid={"dub0", "psy0"}, avoid_cost=None)
    assert {"dub0", "psy0"}.isdisjoint(out.paths) and len(out.steps) == 22
