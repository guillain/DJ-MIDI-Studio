from djmidi import catalog
from djmidi.gui.geometry import (
    CONTROL_GEOMETRY,
    ControlGeometry,
    resolve_geometry_label,
)


def _without_knobs(controller: str) -> set[str]:
    """The controller's markers less its knobs and faders (`continuous_controls`, pinned in test_continuous_controls)."""
    from djmidi import continuous_controls

    knobs = {name for _section, name in continuous_controls.table(controller).values()}
    return {label for label in CONTROL_GEOMETRY[controller] if label.removesuffix(" (R)") not in knobs}

def test_control_geometry_fractions_are_within_the_unit_square():
    for controller, entries in CONTROL_GEOMETRY.items():
        for label, geom in entries.items():
            assert 0.0 <= geom.x <= 1.0, f"{controller} {label} x out of range"
            assert 0.0 <= geom.y <= 1.0, f"{controller} {label} y out of range"
            assert geom.w > 0.0, f"{controller} {label} w must be positive"
            assert geom.h > 0.0, f"{controller} {label} h must be positive"
            assert geom.x + geom.w <= 1.0, f"{controller} {label} extends past the right edge"
            assert geom.y + geom.h <= 1.0, f"{controller} {label} extends past the bottom edge"
            assert geom.shape in ("rect", "circle")


def test_ddj_xp2_has_no_transport_controls():
    """DDJ-XP2 is a pad/FX companion controller with no deck transport
    section (no PLAY/CUE/SYNC) -- see gui/geometry.py's module docstring."""
    for label in ("PLAY/PAUSE", "CUE", "SYNC"):
        assert label not in CONTROL_GEOMETRY["DDJ-XP2"]


def test_xdj_xz_transport_geometry_covers_the_expected_controls():
    """v0.47.88 (issue #103) added a right-tray (deck 2/4) " (R)" copy of
    every non-pad entry -- the pad grid already had both sides since
    v0.47.55, but the transport/pad-mode cluster stayed left-tray-only
    until now (the module docstring used to (wrongly) claim there was
    nothing left on the right tray to model)."""
    non_pad = {
        "PLAY/PAUSE",
        "CUE",
        "SYNC",
        "SHIFT",  # added v0.47.68 so the emulator's SHIFT-held state is clickable
        "Jog wheel",
        "Tempo",
        "HOT CUE",
        "BEAT LOOP",
        "SLIP LOOP",
        "BEAT JUMP",
    }
    assert set(CONTROL_GEOMETRY["XDJ-XZ"]) >= (
        non_pad
        | {f"{name} (R)" for name in non_pad}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )


def test_xdj_xz_every_physical_control_has_a_place_on_the_photo():
    """v0.50.20: every catalog/documented control of decks 1-2 has a marker (the long presses share their
    button's). v0.50.23: the jog touch sits on the jog, the Beat FX selectors' positions on their knob."""
    from djmidi.atelier.surface_from_catalog import catalog_controls, extra_controls
    from djmidi.gui.surface_designer import photo_box

    box = photo_box("XDJ-XZ")
    missing = {f.name for f in [*catalog_controls("XDJ-XZ"), *extra_controls("XDJ-XZ")] if box(f) is None}
    assert missing == set()


def test_xdj_xz_right_deck_entries_do_not_overlap_their_left_counterparts():
    """Same sanity check as DDJ-1000/DDJ-FLX10: every " (R)" entry actually
    landed on the right tray, not a copy-paste of the left fraction."""
    geometry = CONTROL_GEOMETRY["XDJ-XZ"]
    for label, geom in geometry.items():
        if label.endswith(" (R)"):
            left_label = label[: -len(" (R)")]
            left_geom = geometry[left_label]
            assert geom.x > left_geom.x + left_geom.w, (
                f"{label} does not sit to the right of {left_label}"
            )


def test_xdj_xz_hot_cue_pad_grid_is_a_non_overlapping_2x4_layout():
    pads = {n: CONTROL_GEOMETRY["XDJ-XZ"][f"Pad {n}"] for n in range(1, 9)}
    for row in range(2):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_resolve_geometry_label_extracts_pad_number_from_xdj_xz_pad_names():
    """XDJ-XZ's pad_lookup() produces names like "Deck 1 Performance Pad 3
    (HOT CUE mode)" -- verified against the real lookup path."""
    hit = next(
        hit
        for hit in catalog.lookup("6", "NOTE", "2")  # XDJ-XZ deck-1 pad channel, HOT CUE mode
        if hit.controller == "XDJ-XZ"
    )
    assert resolve_geometry_label("XDJ-XZ", hit.name) == "Pad 3"


def test_resolve_geometry_label_strips_direct_button_suffix_for_hot_cue_modes():
    assert resolve_geometry_label("XDJ-XZ", "HOT CUE (direct button)") == "HOT CUE"
    assert resolve_geometry_label("XDJ-XZ", "BEAT JUMP (direct button, +SHIFT)") == "BEAT JUMP"


def test_ddj_xp2_geometry_covers_the_expected_controls():
    # Both physical clusters (decks 1/3 and 2/4) are modeled directly here
    # now -- see the module's DDJ-XP2 comment for why the right cluster used
    # to live only in layout_view._RIGHT_MIRROR_GEOMETRY instead. Rotary
    # Selector and SHIFT are single physical controls shared by both decks,
    # so they have no " (R)" counterpart.
    assert set(CONTROL_GEOMETRY["DDJ-XP2"]) == {
        *(f"Pad {n}" for n in range(1, 17)),
        *(f"Pad {n} (R)" for n in range(1, 17)),
        "PAD MODE 1/5",
        "PAD MODE 2/6",
        "PAD MODE 3/7",
        "PAD MODE 4/8",
        "PAD MODE 1/5 (R)",
        "PAD MODE 2/6 (R)",
        "PAD MODE 3/7 (R)",
        "PAD MODE 4/8 (R)",
        "EFFECT 1",
        "EFFECT 2",
        "EFFECT 3",
        "EFFECT 1 (R)",
        "EFFECT 2 (R)",
        "EFFECT 3 (R)",
        "TOUCH STRIP HOLD",
        "TOUCH STRIP HOLD (R)",
        "FX LEVEL",
        "Slide FX 2",
        "4 BEAT LOOP",
        "4 BEAT LOOP (R)",
        "1/2X",
        "1/2X (R)",
        "2X",
        "2X (R)",
        "QUANTIZE",
        "QUANTIZE (R)",
        "BEAT SYNC",
        "BEAT SYNC (R)",
        "SILENT CUE",
        "SILENT CUE (R)",
        "KEY -",
        "KEY - (R)",
        "KEY +",
        "KEY + (R)",
        "Rotary Selector",
        "LOAD DECK 1/3",
        "LOAD DECK 2/4",
        "SHIFT",
    }


def test_ddj_xp2_pad_grid_is_a_non_overlapping_4x4_layout():
    """Sanity check the pad grid reads left-to-right, top-to-bottom like the
    real hardware, and that no two pads' bounding boxes overlap."""
    pads = {n: CONTROL_GEOMETRY["DDJ-XP2"][f"Pad {n}"] for n in range(1, 17)}
    for row in range(4):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(4)]
        assert ys == sorted(ys)
    for a in range(1, 17):
        for b in range(a + 1, 17):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def _assert_non_overlapping_4x4(pads: dict[int, ControlGeometry]) -> None:
    for row in range(4):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(4)]
        assert ys == sorted(ys)
    for a in range(1, 17):
        for b in range(a + 1, 17):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_ddj_xp2_right_pad_grid_is_a_non_overlapping_4x4_layout_to_the_right_of_the_left_grid():
    left = {n: CONTROL_GEOMETRY["DDJ-XP2"][f"Pad {n}"] for n in range(1, 17)}
    right = {n: CONTROL_GEOMETRY["DDJ-XP2"][f"Pad {n} (R)"] for n in range(1, 17)}
    _assert_non_overlapping_4x4(right)
    # The right grid sits entirely to the right of the left grid's last column.
    left_right_edge = max(g.x + g.w for g in left.values())
    assert min(g.x for g in right.values()) >= left_right_edge
    # Same row Y's as the left grid -- it's a horizontal mirror, not a
    # vertically shifted copy.
    for n in range(1, 17):
        assert right[n].y == left[n].y


def test_xdj_xz_right_pad_grid_is_a_non_overlapping_2x4_layout_to_the_right_of_the_left_grid():
    left = {n: CONTROL_GEOMETRY["XDJ-XZ"][f"Pad {n}"] for n in range(1, 9)}
    right = {n: CONTROL_GEOMETRY["XDJ-XZ"][f"Pad {n} (R)"] for n in range(1, 9)}
    for row in range(2):
        xs = [right[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = right[a], right[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} (R) and Pad {b} (R) overlap"
    left_right_edge = max(g.x + g.w for g in left.values())
    assert min(g.x for g in right.values()) >= left_right_edge
    for n in range(1, 9):
        assert right[n].y == left[n].y


def test_resolve_geometry_label_picks_the_right_grid_for_ddj_xp2_deck_2_and_4():
    hit_deck2 = next(
        hit for hit in catalog.lookup("10", "NOTE", "0") if hit.controller == "DDJ-XP2"
    )
    assert resolve_geometry_label("DDJ-XP2", hit_deck2.name) == "Pad 1 (R)"
    hit_deck4 = next(
        hit for hit in catalog.lookup("14", "NOTE", "0") if hit.controller == "DDJ-XP2"
    )
    assert resolve_geometry_label("DDJ-XP2", hit_deck4.name) == "Pad 1 (R)"


def test_resolve_geometry_label_keeps_the_left_grid_for_ddj_xp2_deck_1_and_3():
    hit_deck1 = next(
        hit for hit in catalog.lookup("8", "NOTE", "0") if hit.controller == "DDJ-XP2"
    )
    assert resolve_geometry_label("DDJ-XP2", hit_deck1.name) == "Pad 1"
    hit_deck3 = next(
        hit for hit in catalog.lookup("12", "NOTE", "0") if hit.controller == "DDJ-XP2"
    )
    assert resolve_geometry_label("DDJ-XP2", hit_deck3.name) == "Pad 1"


def test_resolve_geometry_label_picks_the_right_grid_for_xdj_xz_deck_2():
    hit = next(hit for hit in catalog.lookup("7", "NOTE", "2") if hit.controller == "XDJ-XZ")
    assert resolve_geometry_label("XDJ-XZ", hit.name) == "Pad 3 (R)"


def test_control_geometry_is_frozen():
    geom = ControlGeometry(0.1, 0.2, 0.3, 0.4, "rect", "#ffffff")
    try:
        geom.x = 0.5
        raise AssertionError("expected a FrozenInstanceError")
    except AttributeError:
        pass


def test_resolve_geometry_label_matches_exact_catalog_names():
    assert resolve_geometry_label("XDJ-XZ", "PLAY/PAUSE") == "PLAY/PAUSE"
    assert resolve_geometry_label("XDJ-XZ", "SYNC") == "SYNC"


def test_resolve_geometry_label_strips_shift_suffixes():
    assert resolve_geometry_label("XDJ-XZ", "SYNC (long press)") == "SYNC"


def test_resolve_geometry_label_extracts_pad_number_from_ddj_xp2_pad_names():
    """DDJ-XP2's pad_lookup() produces names like "Deck 1 Pad 3 (PAD MODE
    2)", never a bare "Pad 3" -- verified against the real lookup path, not
    a hand-written string, so a future format change here is caught."""
    hit = next(
        hit
        for hit in catalog.lookup("8", "NOTE", "0")  # DDJ-XP2 deck-1 pad channel
        if hit.controller == "DDJ-XP2"
    )
    assert resolve_geometry_label("DDJ-XP2", hit.name) == "Pad 1"


def test_resolve_geometry_label_finds_the_shared_marker_for_a_combined_label():
    """PAD MODE 5 shares DDJ-XP2's PAD MODE 1 button (see catalog/ddj_xp2.py);
    the catalog's raw name is "PAD MODE 5", never "PAD MODE 1/5"."""
    assert resolve_geometry_label("DDJ-XP2", "PAD MODE 5") == "PAD MODE 1/5"
    assert resolve_geometry_label("DDJ-XP2", "LOAD DECK 3") == "LOAD DECK 1/3"


def test_resolve_geometry_label_returns_none_for_an_unmodeled_control():
    assert resolve_geometry_label("DDJ-XP2", "SHIFT") == "SHIFT"  # sanity: this one IS modeled
    assert resolve_geometry_label("DDJ-XP2", "Rotary Selector (+SHIFT press)") == "Rotary Selector"
    assert resolve_geometry_label("XDJ-XZ", "TIME") is None  # not in the catalog
    assert resolve_geometry_label("__unknown_controller__", "PLAY/PAUSE") is None


def test_ddj_rev1_geometry_covers_every_catalog_entry():
    """DDJ-REV1's catalog (catalog/ddj_rev1.py) has exactly six DECK entries
    plus an 8-pad grid -- this is the whole controller, not a subset. Plus
    one display-only "Jog wheel" (no catalog entry -- a continuous control,
    spun by gui/jog.py, v0.47.66). Issue #103 added a right-deck (deck 2/4)
    " (R)" copy of every non-pad entry, same as DDJ-1000; the pad grid's own
    right-deck copy (originally a known-remaining gap -- repeated attempts
    to precisely locate the right grid's column/row bounds kept landing on
    a pad boundary rather than a pad center) was filled in the issue-#118
    ("layout" session) pass, anchored off the one edge that cropped
    unambiguously: the SAMPLER pad's boundary against the jog wheel."""
    non_pad = {
        "Jog wheel",
        "PLAY/PAUSE",
        "CUE",
        "AUTO LOOP",
        "1/2X",
        "2X",
        "SYNC",
    }
    assert _without_knobs("DDJ-REV1") == (
        non_pad
        | {f"{name} (R)" for name in non_pad}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )


def test_ddj_rev1_right_deck_entries_do_not_overlap_their_left_counterparts():
    """A cheap sanity check that every " (R)" entry actually landed on the
    right half of the reference image, not a copy-paste of the left
    fraction."""
    geometry = CONTROL_GEOMETRY["DDJ-REV1"]
    for label, geom in geometry.items():
        if label.endswith(" (R)"):
            left_label = label[: -len(" (R)")]
            left_geom = geometry[left_label]
            assert geom.x > left_geom.x + left_geom.w, (
                f"{label} does not sit to the right of {left_label}"
            )


def test_ddj_rev1_pad_grid_is_a_non_overlapping_2x4_layout():
    pads = {n: CONTROL_GEOMETRY["DDJ-REV1"][f"Pad {n}"] for n in range(1, 9)}
    for row in range(2):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_resolve_geometry_label_extracts_pad_number_from_ddj_rev1_pad_names():
    """DDJ-REV1's pad_lookup() produces names like "Deck 1 Pad 3 (PAD MODE
    2)" -- verified against the real lookup path."""
    hit = next(
        hit
        for hit in catalog.lookup("8", "NOTE", "18")  # DDJ-REV1 deck-1 pad channel
        if hit.controller == "DDJ-REV1"
    )
    assert resolve_geometry_label("DDJ-REV1", hit.name) == "Pad 3"


def test_numark_mixtrack_pro_fx_geometry_covers_every_catalog_entry():
    """Every physical control of the Numark profile has a marker on each
    side (" (R)" = deck 2), the CUE/PFL buttons included (v0.50.22: under the
    diagram's numbered badge, measured on their visible edge), the BEAT JUMP / SAMPLE 2
    pad modes (the CUE / Sampler mode buttons' SHIFT layer) take their button's place in a template. LOAD sits between
    the decks, one per deck. v0.47.89 measured the transport and pads; the
    rest came with the Mixxx-derived profile (issue #372)."""
    sided = {
        "PLAY/PAUSE", "CUE", "SYNC", "LOOP", "SHIFT", "SCRATCH", "PITCH BEND UP", "PITCH BEND DOWN",
        "HOT CUE", "AUTO LOOP", "FADER CUTS", "SAMPLE", "LOOP HALF", "LOOP DOUBLE", "PFL",
    }
    assert _without_knobs("Numark Mixtrack Pro FX") == (
        sided
        | {f"{name} (R)" for name in sided}
        | {"LOAD DECK 1", "LOAD DECK 2"}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )


def test_numark_mixtrack_pro_fx_markers_resolve_to_catalog_cells():
    from djmidi.gui.layout import cell_key_for_geometry_label

    for label in _without_knobs("Numark Mixtrack Pro FX"):  # knobs and faders have no catalog cell
        assert cell_key_for_geometry_label("Numark Mixtrack Pro FX", label) is not None, label
    assert resolve_geometry_label("Numark Mixtrack Pro FX", "SYNC +SHIFT") == "SYNC"


def test_numark_mixtrack_pro_fx_pad_grid_is_a_non_overlapping_2x4_layout():
    pads = {n: CONTROL_GEOMETRY["Numark Mixtrack Pro FX"][f"Pad {n}"] for n in range(1, 9)}
    for row in range(2):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_numark_mixtrack_pro_fx_right_deck_entries_do_not_overlap_their_left_counterparts():
    """Same sanity check as DDJ-1000/DDJ-FLX10/XDJ-XZ: every " (R)" entry
    actually landed on the right tray, not a copy-paste of the left
    fraction."""
    geometry = CONTROL_GEOMETRY["Numark Mixtrack Pro FX"]
    for label, geom in geometry.items():
        if label.endswith(" (R)"):
            left_label = label[: -len(" (R)")]
            left_geom = geometry[left_label]
            assert geom.x > left_geom.x + left_geom.w, (
                f"{label} does not sit to the right of {left_label}"
            )


def test_numark_mixtrack_pro_fx_right_pad_grid_is_a_non_overlapping_2x4_layout_to_the_right_of_the_left_grid():
    left = {n: CONTROL_GEOMETRY["Numark Mixtrack Pro FX"][f"Pad {n}"] for n in range(1, 9)}
    right = {n: CONTROL_GEOMETRY["Numark Mixtrack Pro FX"][f"Pad {n} (R)"] for n in range(1, 9)}
    for row in range(2):
        xs = [right[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = right[a], right[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} (R) and Pad {b} (R) overlap"
    left_right_edge = max(g.x + g.w for g in left.values())
    assert min(g.x for g in right.values()) >= left_right_edge


def test_resolve_geometry_label_extracts_pad_number_from_numark_pad_names():
    """Numark Mixtrack Pro FX's pad_lookup() produces names like
    "Deck 1 Pad 4" -- verified against the real lookup path."""
    hit = next(
        hit
        for hit in catalog.lookup("5", "NOTE", "23")  # deck-1 pad channel 5, pad 4 = note 20+3 (#372)
        if hit.controller == "Numark Mixtrack Pro FX"
    )
    assert resolve_geometry_label("Numark Mixtrack Pro FX", hit.name) == "Pad 4"


def test_resolve_geometry_label_picks_the_right_grid_for_numark_deck_2():
    """v0.47.89: Numark's pad_lookup() names already carry a "Deck N" prefix,
    so wiring it into _RIGHT_GRID_DECKS was enough to make this work for
    free, the same mechanism DDJ-1000/DDJ-FLX10 already use."""
    hit = next(
        hit
        for hit in catalog.lookup("6", "NOTE", "31")  # deck-2 pad channel 6, SHIFT + pad 4 = 20+3+8 (#372)
        if hit.controller == "Numark Mixtrack Pro FX"
    )
    assert resolve_geometry_label("Numark Mixtrack Pro FX", hit.name) == "Pad 4 (R)"


def test_ddj_1000_geometry_covers_every_catalog_entry():
    """DDJ-1000's catalog (catalog/ddj_1000.py) has exactly twelve DECK
    entries plus an 8-pad grid -- this is the whole controller, not a
    subset. Plus one display-only "Jog wheel" (no catalog entry -- a
    continuous control, spun by gui/jog.py, v0.47.64). Issue #103 added a
    right-deck (deck 2/4) " (R)" copy of every non-pad entry (v0.47.83),
    then the pad grid too (v0.47.86) once the shipped left "Pad 1" entry
    -- found imprecise while first measuring the right deck -- was
    re-measured for both decks with a cleaner crop technique (see the
    module's DDJ-1000 comment)."""
    non_pad = {
        "Jog wheel",
        "PLAY/PAUSE",
        "CUE",
        "MASTER TEMPO",
        "BEAT SYNC",
        "KEY SYNC",
        "KEY RESET",
        "LOOP IN",
        "LOOP OUT",
        "4 BEAT LOOP/EXIT",
        "QUANTIZE",
        "SLIP",
        "SLIP REVERSE",
    }
    assert _without_knobs("DDJ-1000") == (
        non_pad
        | {f"{name} (R)" for name in non_pad}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )


def test_ddj_1000_right_deck_entries_do_not_overlap_their_left_counterparts():
    """A cheap sanity check that every " (R)" entry actually landed on the
    right half of the reference image, not a copy-paste of the left
    fraction (which would draw two identical markers stacked on the left
    deck instead of one on each deck)."""
    geometry = CONTROL_GEOMETRY["DDJ-1000"]
    for label, geom in geometry.items():
        if label.endswith(" (R)"):
            left_label = label[: -len(" (R)")]
            left_geom = geometry[left_label]
            assert geom.x > left_geom.x + left_geom.w, (
                f"{label} does not sit to the right of {left_label}"
            )


def test_ddj_1000_pad_grid_is_a_non_overlapping_2x4_layout():
    pads = {n: CONTROL_GEOMETRY["DDJ-1000"][f"Pad {n}"] for n in range(1, 9)}
    for row in range(2):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_ddj_1000_right_pad_grid_is_a_non_overlapping_2x4_layout_to_the_right_of_the_left_grid():
    """v0.47.86 (issue #103): the right pad grid, re-measured alongside the
    left one after the shipped left "Pad 1" turned out imprecise. Same
    shape check as DDJ-XP2/XDJ-XZ's right grids, but same-row-Y is not
    asserted here -- unlike those two, DDJ-1000's right grid was measured
    independently rather than mirrored, and while it landed on the same
    rows in practice, that's a fact to verify, not assume."""
    left = {n: CONTROL_GEOMETRY["DDJ-1000"][f"Pad {n}"] for n in range(1, 9)}
    right = {n: CONTROL_GEOMETRY["DDJ-1000"][f"Pad {n} (R)"] for n in range(1, 9)}
    for row in range(2):
        xs = [right[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [right[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = right[a], right[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} (R) and Pad {b} (R) overlap"
    left_right_edge = max(g.x + g.w for g in left.values())
    assert min(g.x for g in right.values()) >= left_right_edge


def test_resolve_geometry_label_picks_the_right_grid_for_ddj_1000_deck_2_and_4():
    """v0.47.86: unlike DDJ-1000's other DECK entries, pad_lookup() names
    already carry a "Deck N" prefix, so wiring DDJ-1000 into
    _RIGHT_GRID_DECKS (once the right grid's geometry existed to resolve
    to) was enough to make this work for free, the same mechanism DDJ-XP2/
    XDJ-XZ already use."""
    hit_deck2 = next(
        hit for hit in catalog.lookup("10", "NOTE", "2") if hit.controller == "DDJ-1000"
    )
    assert resolve_geometry_label("DDJ-1000", hit_deck2.name) == "Pad 3 (R)"
    hit_deck4 = next(
        hit for hit in catalog.lookup("14", "NOTE", "2") if hit.controller == "DDJ-1000"
    )
    assert resolve_geometry_label("DDJ-1000", hit_deck4.name) == "Pad 3 (R)"


def test_resolve_geometry_label_keeps_the_left_grid_for_ddj_1000_deck_1_and_3():
    hit_deck1 = next(
        hit for hit in catalog.lookup("8", "NOTE", "2") if hit.controller == "DDJ-1000"
    )
    assert resolve_geometry_label("DDJ-1000", hit_deck1.name) == "Pad 3"
    hit_deck3 = next(
        hit for hit in catalog.lookup("12", "NOTE", "2") if hit.controller == "DDJ-1000"
    )
    assert resolve_geometry_label("DDJ-1000", hit_deck3.name) == "Pad 3"


def test_resolve_geometry_label_extracts_pad_number_from_ddj_1000_pad_names():
    """DDJ-1000's pad_lookup() produces names like "Deck 1 Pad 3 (HOT CUE,
    PAGE 1)" -- verified against the real lookup path."""
    hit = next(
        hit
        for hit in catalog.lookup("8", "NOTE", "2")  # DDJ-1000 deck-1 pad channel
        if hit.controller == "DDJ-1000"
    )
    assert resolve_geometry_label("DDJ-1000", hit.name) == "Pad 3"


def test_ddj_flx10_geometry_covers_every_catalog_entry():
    """DDJ-FLX10's catalog (catalog/ddj_flx10.py) has exactly twenty-two DECK
    entries plus an 8-pad grid -- this is the whole controller, not a
    subset. Plus one display-only "Jog wheel" (no catalog entry -- a
    continuous control, spun by gui/jog.py, v0.47.65). Issue #103 added a
    right-deck (deck 2/4) " (R)" copy of every non-pad entry (v0.47.85),
    then the pad grid too (v0.47.87, both decks re-measured together with
    the clean-crop technique established for DDJ-1000's re-measurement)."""
    non_pad = {
        "Jog wheel",
        "PLAY/PAUSE",
        "CUE",
        "BEAT SYNC",
        "TEMPO RESET",
        "KEY SYNC",
        "ACTIVE PART DRUMS",
        "ACTIVE PART VOCAL",
        "ACTIVE PART INST",
        "CUE/LOOP CALL <",
        "CUE/LOOP CALL >",
        "LOOP IN / 1/2X",
        "LOOP OUT / 2X",
        "4 BEAT/EXIT",
        "MIX POINT SELECT <",
        "MIX POINT SELECT >",
        "MIX POINT LINK",
        "SLIP REVERSE",
        "QUANTIZE",
        "SLIP",
        "4 BEAT JUMP <",
        "4 BEAT JUMP >",
        "SHIFT",
    }
    assert _without_knobs("DDJ-FLX10") == (
        non_pad
        | {f"{name} (R)" for name in non_pad}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )


def test_ddj_flx10_right_deck_entries_do_not_overlap_their_left_counterparts():
    """A cheap sanity check that every " (R)" entry actually landed on the
    right half of the reference image, not a copy-paste of the left
    fraction."""
    geometry = CONTROL_GEOMETRY["DDJ-FLX10"]
    for label, geom in geometry.items():
        if label.endswith(" (R)"):
            left_label = label[: -len(" (R)")]
            left_geom = geometry[left_label]
            assert geom.x > left_geom.x + left_geom.w, (
                f"{label} does not sit to the right of {left_label}"
            )


def test_ddj_flx10_pad_grid_is_a_non_overlapping_2x4_layout():
    pads = {n: CONTROL_GEOMETRY["DDJ-FLX10"][f"Pad {n}"] for n in range(1, 9)}
    for row in range(2):
        xs = [pads[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [pads[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = pads[a], pads[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} and Pad {b} overlap"


def test_ddj_flx10_right_pad_grid_is_a_non_overlapping_2x4_layout_to_the_right_of_the_left_grid():
    """v0.47.87 (issue #103): the right pad grid, measured alongside a
    re-measurement of the left one. Same shape check as DDJ-1000's right
    grid test."""
    left = {n: CONTROL_GEOMETRY["DDJ-FLX10"][f"Pad {n}"] for n in range(1, 9)}
    right = {n: CONTROL_GEOMETRY["DDJ-FLX10"][f"Pad {n} (R)"] for n in range(1, 9)}
    for row in range(2):
        xs = [right[row * 4 + col + 1].x for col in range(4)]
        assert xs == sorted(xs)
    for col in range(4):
        ys = [right[row * 4 + col + 1].y for row in range(2)]
        assert ys == sorted(ys)
    for a in range(1, 9):
        for b in range(a + 1, 9):
            ga, gb = right[a], right[b]
            x_overlap = ga.x < gb.x + gb.w and gb.x < ga.x + ga.w
            y_overlap = ga.y < gb.y + gb.h and gb.y < ga.y + ga.h
            assert not (x_overlap and y_overlap), f"Pad {a} (R) and Pad {b} (R) overlap"
    left_right_edge = max(g.x + g.w for g in left.values())
    assert min(g.x for g in right.values()) >= left_right_edge
    # Measured together, not mirrored -- both grids landed on the same
    # rows in practice, so assert that fact (unlike DDJ-1000's, whose left
    # and right grids were measured in two separate PRs and only turned
    # out to share rows by coincidence -- here it's expected by
    # construction, worth pinning down either way).
    for n in range(1, 9):
        assert right[n].y == left[n].y


def test_resolve_geometry_label_picks_the_right_grid_for_ddj_flx10_deck_2_and_4():
    hit_deck2 = next(
        hit for hit in catalog.lookup("10", "NOTE", "2") if hit.controller == "DDJ-FLX10"
    )
    assert resolve_geometry_label("DDJ-FLX10", hit_deck2.name) == "Pad 3 (R)"
    hit_deck4 = next(
        hit for hit in catalog.lookup("14", "NOTE", "2") if hit.controller == "DDJ-FLX10"
    )
    assert resolve_geometry_label("DDJ-FLX10", hit_deck4.name) == "Pad 3 (R)"


def test_resolve_geometry_label_keeps_the_left_grid_for_ddj_flx10_deck_1_and_3():
    hit_deck1 = next(
        hit for hit in catalog.lookup("8", "NOTE", "2") if hit.controller == "DDJ-FLX10"
    )
    assert resolve_geometry_label("DDJ-FLX10", hit_deck1.name) == "Pad 3"
    hit_deck3 = next(
        hit for hit in catalog.lookup("12", "NOTE", "2") if hit.controller == "DDJ-FLX10"
    )
    assert resolve_geometry_label("DDJ-FLX10", hit_deck3.name) == "Pad 3"


def test_resolve_geometry_label_extracts_pad_number_from_ddj_flx10_pad_names():
    """DDJ-FLX10's pad_lookup() produces names like "Deck 1 Pad 3 (HOT CUE,
    PAGE 1)" -- verified against the real lookup path."""
    hit = next(
        hit
        for hit in catalog.lookup("8", "NOTE", "2")  # DDJ-FLX10 deck-1 pad channel
        if hit.controller == "DDJ-FLX10"
    )
    assert resolve_geometry_label("DDJ-FLX10", hit.name) == "Pad 3"


def test_behringer_cmd_micro_geometry_covers_every_catalog_entry():
    """Every CMD Micro button has a marker, keyed by its catalog name, so a
    live hit resolves on either deck without any _RIGHT_GRID_DECKS entry."""
    names = {entry.name for entry in catalog.static_entries("Behringer CMD Micro")}
    # Plus the two display-only jogs (issue #442: no catalog entry, a continuous control).
    assert _without_knobs("Behringer CMD Micro") == names | {"Jog wheel", "Jog wheel (R)"}
    for name in names:
        assert resolve_geometry_label("Behringer CMD Micro", name) == name


def test_behringer_cmd_micro_markers_do_not_overlap():
    boxes = list(CONTROL_GEOMETRY["Behringer CMD Micro"].items())
    for i, (a_name, a) in enumerate(boxes):
        for b_name, b in boxes[i + 1 :]:
            overlap = a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
            assert not overlap, (a_name, b_name)


def test_behringer_cmd_micro_decks_sit_on_their_own_side():
    geometry = CONTROL_GEOMETRY["Behringer CMD Micro"]
    for name, box in geometry.items():
        if name.startswith("Deck A") or name.endswith(" A"):
            assert box.x + box.w < 0.5, name
        if name.startswith("Deck B") or name.endswith(" B"):
            assert box.x > 0.5, name


def test_behringer_cmd_studio_4a_geometry_covers_every_catalog_entry():
    """Each side's names cover both of its deck layers ("(A/C)", "(B/D)"),
    so one marker per button resolves live hits from either layer."""
    names = {entry.name for entry in catalog.static_entries("Behringer CMD Studio 4a")}
    # Plus the two display-only jogs (issue #442: no catalog entry, a continuous control).
    # Plus the two pitch faders, which send Pitch Bend (continuous_controls.pitch_bend_name).
    assert _without_knobs("Behringer CMD Studio 4a") == names | {
        "Jog wheel", "Jog wheel (R)", "PITCH FADER · Deck 1", "PITCH FADER · Deck 2"
    }
    for name in names:
        assert resolve_geometry_label("Behringer CMD Studio 4a", name) == name


def test_behringer_cmd_studio_4a_markers_do_not_overlap():
    geometry = CONTROL_GEOMETRY["Behringer CMD Studio 4a"]
    jogs = {name: geometry[name] for name in ("Jog wheel", "Jog wheel (R)")}
    boxes = [(name, box) for name, box in geometry.items() if name not in jogs]
    for i, (a_name, a) in enumerate(boxes):
        for b_name, b in boxes[i + 1 :]:
            overlap = a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
            assert not overlap, (a_name, b_name)
    # The jogs are round: no button's box reaches inside their circle (the
    # SCRATCH buttons sit in the corner of a jog's square box).
    for jog_name, jog in jogs.items():
        cx, cy, rx, ry = jog.x + jog.w / 2, jog.y + jog.h / 2, jog.w / 2, jog.h / 2
        for name, box in boxes:
            nearest_x = min(max(cx, box.x), box.x + box.w)
            nearest_y = min(max(cy, box.y), box.y + box.h)
            assert ((nearest_x - cx) / rx) ** 2 + ((nearest_y - cy) / ry) ** 2 > 1, (jog_name, name)


def test_behringer_cmd_studio_4a_sides_and_reversed_right_loop_arrows():
    geometry = CONTROL_GEOMETRY["Behringer CMD Studio 4a"]
    for name, box in geometry.items():
        if name.endswith("(A/C)") or name in ("DECK A", "DECK C"):
            assert box.x + box.w < 0.5, name
        if name.endswith("(B/D)") or name in ("DECK B", "DECK D"):
            assert box.x > 0.5, name
    # Placed by printed arrow: "<" left of ">" on both sides.
    assert geometry["LOOP < (A/C)"].x < geometry["LOOP > (A/C)"].x
    assert geometry["LOOP < (B/D)"].x < geometry["LOOP > (B/D)"].x


def test_korg_nanopad2_pad_markers_resolve_every_scene():
    """The 4 scenes are modelled as pad modes, so one marker per physical
    pad resolves a live hit from any scene."""
    geometry = CONTROL_GEOMETRY["Korg nanoPAD2"]
    assert set(geometry) == {f"Pad {n}" for n in range(1, 17)}
    for scene in range(1, 5):
        for pad in range(1, 17):
            assert resolve_geometry_label("Korg nanoPAD2", f"Pad {pad} (SCENE {scene})") == f"Pad {pad}"


def test_korg_nanopad2_pad_grid_is_a_non_overlapping_2x8_layout():
    pads = CONTROL_GEOMETRY["Korg nanoPAD2"]
    for row in range(2):
        for col in range(1, 8):
            left, right = pads[f"Pad {row * 8 + col}"], pads[f"Pad {row * 8 + col + 1}"]
            assert left.x + left.w <= right.x
            assert abs(left.y - right.y) < 0.002
    for col in range(1, 9):
        top, bottom = pads[f"Pad {col}"], pads[f"Pad {col + 8}"]
        assert top.y + top.h <= bottom.y


def test_behringer_cmd_lc_1_geometry_covers_every_catalog_entry_in_13_rows_of_4():
    from djmidi import continuous_controls

    names = {entry.name for entry in catalog.static_entries("Behringer CMD LC-1")}
    encoders = {name for _section, name in continuous_controls.table("Behringer CMD LC-1").values()}
    geometry = CONTROL_GEOMETRY["Behringer CMD LC-1"]
    assert set(geometry) == names | encoders and len(names) == 52 and len(encoders) == 8
    for name in names:
        assert resolve_geometry_label("Behringer CMD LC-1", name) == name
    knobs = sorted((geometry[name] for name in encoders), key=lambda b: (round(b.y, 2), b.x))
    assert [round(b.y, 2) for b in knobs] == [0.09] * 4 + [0.19] * 4  # 2 rows of 4 above the buttons
    rows: list[list] = []
    for box in sorted((geometry[name] for name in names), key=lambda b: b.y):
        if rows and abs(box.y - rows[-1][0].y) < 0.01:
            rows[-1].append(box)
        else:
            rows.append([box])
    assert [len(row) for row in rows] == [4] * 13


# ─── DDJ-FLX4 / DDJ-800 (issue #338) ────────────────────────────────────────

# Catalog entries with no marker, each for a stated reason: the DDJ-800's
# LINE/PHONO switch is on the rear panel; nothing else is left out.
_FLX4_800_UNPLACED: dict[str, set[str]] = {"DDJ-FLX4": set(), "DDJ-800": set()}  # LINE/PHONO SW: v0.50.22
# Entries that are one shared button rather than one per deck.
_SINGLE_MARKER = {
    "DDJ-FLX4": {"BROWSE", "LOAD DECK 1", "LOAD DECK 2", "MASTER CUE", "SMART CFX", "SMART FADER",
                 "FX SELECT", "BEAT <", "BEAT >", "FX ON/OFF"},
    "DDJ-800": {"BROWSE", "BACK", "VIEW", "MASTER CUE", "COLOR FX D-ECHO", "COLOR FX PITCH",
                "COLOR FX NOISE", "COLOR FX FILTER", "BEAT <", "BEAT >", "BEAT FX ON/OFF"},
}


def _overlaps(a, b):
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def test_ddj_flx4_and_ddj_800_geometry_covers_every_catalog_entry_on_both_decks():
    for controller in ("DDJ-FLX4", "DDJ-800"):
        geometry = CONTROL_GEOMETRY[controller]
        names = {entry.name for entry in catalog.static_entries(controller)} - _FLX4_800_UNPLACED[controller]
        for name in names:
            assert name in geometry, (controller, name)
            assert resolve_geometry_label(controller, name) == name
            if name not in _SINGLE_MARKER[controller]:
                # A per-deck button exists on each deck; the mixer's two CUE
                # buttons are one entry split by channel the same way.
                assert f"{name} (R)" in geometry, (controller, name)
        for pad in range(1, 9):
            assert f"Pad {pad}" in geometry and f"Pad {pad} (R)" in geometry
        # Every label is a catalog name, a pad, or a display-only jog.
        for label in _without_knobs(controller):
            base = label.removesuffix(" (R)")
            assert base in names or base.startswith("Pad ") or base == "Jog wheel", (controller, label)


def test_ddj_flx4_and_ddj_800_markers_do_not_overlap_and_sit_on_their_side():
    for controller in ("DDJ-FLX4", "DDJ-800"):
        geometry = CONTROL_GEOMETRY[controller]
        boxes = [(name, box) for name, box in geometry.items() if not name.startswith("Jog wheel")]
        for i, (a_name, a) in enumerate(boxes):
            for b_name, b in boxes[i + 1 :]:
                assert not _overlaps(a, b), (controller, a_name, b_name)
        for name, box in geometry.items():
            if name.endswith(" (R)"):
                left = geometry[name.removesuffix(" (R)")]
                assert box.x > left.x + left.w, (controller, name)
                assert abs(box.y - left.y) < 0.002, (controller, name)


def test_resolve_geometry_label_picks_the_right_grid_for_ddj_flx4_and_ddj_800():
    assert resolve_geometry_label("DDJ-FLX4", "Deck 1 Pad 3 (BEAT JUMP)") == "Pad 3"
    assert resolve_geometry_label("DDJ-FLX4", "Deck 2 Pad 3 (BEAT JUMP) (+SHIFT)") == "Pad 3 (R)"
    for deck, label in ((1, "Pad 6"), (3, "Pad 6"), (2, "Pad 6 (R)"), (4, "Pad 6 (R)")):
        assert resolve_geometry_label("DDJ-800", f"Deck {deck} Pad 6 (SAMPLER PAGE 2)") == label


# ---- DDJ-REV5 / Hercules DJControl Inpulse 500 (issue #339) ----------------


def _boxes_overlap(a: ControlGeometry, b: ControlGeometry) -> bool:
    if not (a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h):
        return False
    if a.shape == "circle" and b.shape == "rect":
        a, b = b, a
    if b.shape == "circle" and a.shape == "rect":
        # Closest point of the rect to the ellipse's centre, in the
        # ellipse's own unit coordinates: inside it means a real overlap.
        cx, cy, rx, ry = b.x + b.w / 2, b.y + b.h / 2, b.w / 2, b.h / 2
        px = min(max(cx, a.x), a.x + a.w)
        py = min(max(cy, a.y), a.y + a.h)
        return ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 < 1
    return True


def test_ddj_rev5_geometry_covers_every_catalog_entry_on_both_decks():
    """Every catalog control has a marker except CROSSFADER REVERSE, a
    front-panel switch (its MIDI Message List, M20) the top view can't show.
    Per-deck controls get a " (R)" copy; FX/BEAT/SHIFT are single."""
    geometry = CONTROL_GEOMETRY["DDJ-REV5"]
    names = {entry.name for entry in catalog.static_entries("DDJ-REV5")}
    single = {"FX1-1", "FX1-2", "FX1-3", "FX2-1", "FX2-2", "FX2-3", "BEAT <", "BEAT >", "SHIFT"}
    load = {f"LOAD DECK {n}" for n in range(1, 5)}
    per_deck = names - single - load - {"CROSSFADER REVERSE"}
    assert _without_knobs("DDJ-REV5") == (
        single
        | per_deck
        | {f"{name} (R)" for name in per_deck}
        | {"Jog wheel", "Jog wheel (R)"}
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
        | {"LOAD DECK 1/3", "LOAD DECK 2/4"}
    )
    for name in names - load - {"CROSSFADER REVERSE"}:
        assert resolve_geometry_label("DDJ-REV5", name) == name
    # Issue #350: one LOAD button per side, covering that side's two decks.
    for n, label in ((1, "LOAD DECK 1/3"), (2, "LOAD DECK 2/4"), (3, "LOAD DECK 1/3"), (4, "LOAD DECK 2/4")):
        assert resolve_geometry_label("DDJ-REV5", f"LOAD DECK {n}") == label
    for name in ("HOT CUE", "SCRATCH BANK"):
        assert geometry[name].x < geometry["LOAD DECK 1/3"].x + 0.05 < geometry[f"{name} (R)"].x


def test_hercules_inpulse_500_geometry_covers_every_catalog_entry_on_both_decks():
    geometry = _without_knobs("Hercules DJControl Inpulse 500")
    deck = {
        "PLAY/PAUSE", "CUE", "SHIFT", "LOOP IN", "LOOP OUT", "AUTOLOOP (press)", "SYNC",
        "VINYL", "SLIP", "QUANTIZE", "PAD MODE 1/5", "PAD MODE 2/6", "PAD MODE 3/7", "PAD MODE 4/8",
        "Jog wheel",
    }  # fmt: skip
    shared = {
        "LOAD DECK 1", "LOAD DECK 2", "BROWSE (press)", "FX 1", "FX 2", "FX 3", "FX 4",
        "DECK 1 PFL", "DECK 2 PFL", "MASTER PFL", "XFADER CURVE ON/OFF",
    }  # fmt: skip
    assert geometry == (
        deck
        | {f"{name} (R)" for name in deck}
        | shared
        | {f"Pad {n}" for n in range(1, 9)}
        | {f"Pad {n} (R)" for n in range(1, 9)}
    )
    # Every catalog name finds its marker, SHIFT and long-press layers
    # included (the "(+SHIFT press)" encoder pushes since issue #347).
    for entry in catalog.static_entries("Hercules DJControl Inpulse 500"):
        assert resolve_geometry_label("Hercules DJControl Inpulse 500", entry.name) is not None, entry.name
    assert resolve_geometry_label("Hercules DJControl Inpulse 500", "PAD MODE 7") == "PAD MODE 3/7"


def test_inpulse_500_shift_encoder_pushes_resolve_to_their_press_marker():
    # issue #347: "AUTOLOOP (+SHIFT press)" / "BROWSE (+SHIFT press)" are
    # the same physical push as their plain "(press)" entries.
    controller = "Hercules DJControl Inpulse 500"
    for channel, label in (("5", "AUTOLOOP (press)"), ("4", "BROWSE (press)")):
        data1 = "44" if label.startswith("AUTOLOOP") else "0"
        (hit,) = [h for h in catalog.lookup(channel, "NOTE", data1) if h.controller == controller]
        assert hit.name.endswith("(+SHIFT press)")
        assert resolve_geometry_label(controller, hit.name) == label
    # DDJ-XP2's bare "Rotary Selector" still resolves through _base_name.
    assert resolve_geometry_label("DDJ-XP2", "Rotary Selector (+SHIFT press)") == resolve_geometry_label(
        "DDJ-XP2", "Rotary Selector"
    )


def test_issue_339_markers_do_not_overlap_and_sit_on_their_side():
    for controller in ("DDJ-REV5", "Hercules DJControl Inpulse 500"):
        geometry = CONTROL_GEOMETRY[controller]
        boxes = list(geometry.items())
        for i, (a_name, a) in enumerate(boxes):
            for b_name, b in boxes[i + 1 :]:
                if "Jog wheel" in (a_name.removesuffix(" (R)"), b_name.removesuffix(" (R)")):
                    continue  # a platter's bounding box covers its corners
                assert not _boxes_overlap(a, b), (controller, a_name, b_name)
        for label, box in geometry.items():
            if label.endswith(" (R)"):
                left = geometry[label.removesuffix(" (R)")]
                assert box.x > left.x + left.w, (controller, label)
                assert abs(box.y - left.y) < 0.01, (controller, label)


def test_issue_339_pad_grids_are_2x4_and_resolve_by_deck():
    for controller in ("DDJ-REV5", "Hercules DJControl Inpulse 500"):
        geometry = CONTROL_GEOMETRY[controller]
        for suffix in ("", " (R)"):
            for row in range(2):
                xs = [geometry[f"Pad {row * 4 + col + 1}{suffix}"].x for col in range(4)]
                assert xs == sorted(xs)
            for col in range(1, 5):
                assert geometry[f"Pad {col}{suffix}"].y < geometry[f"Pad {col + 4}{suffix}"].y
    # DDJ-REV5: pad channels 8 (deck 1) / 10 (deck 2) / 12 (deck 3) / 14 (deck 4).
    for channel, label in (("8", "Pad 3"), ("10", "Pad 3 (R)"), ("12", "Pad 3"), ("14", "Pad 3 (R)")):
        hit = next(h for h in catalog.lookup(channel, "NOTE", "2") if h.controller == "DDJ-REV5")
        assert resolve_geometry_label("DDJ-REV5", hit.name) == label
    # Inpulse 500: pad channels 7 (deck 1) / 8 (deck 2).
    for channel, label in (("7", "Pad 3"), ("8", "Pad 3 (R)")):
        hit = next(
            h for h in catalog.lookup(channel, "NOTE", "2") if h.controller == "Hercules DJControl Inpulse 500"
        )
        assert resolve_geometry_label("Hercules DJControl Inpulse 500", hit.name) == label


def test_right_grid_tables_stay_in_sync():
    from djmidi.gui import geometry, layout

    assert geometry._RIGHT_GRID_DECKS == layout._RIGHT_GRID_DECKS


def test_mixtrack_shift_pad_modes_sit_on_their_mode_button_in_a_template():
    """v0.50.23: Mixxx's script ties BEAT JUMP to the CUE (hot cue) mode button and SAMPLE 2 to Sampler."""
    from djmidi.atelier.surface_from_catalog import catalog_controls
    from djmidi.gui.surface_designer import photo_box

    box = photo_box("Numark Mixtrack Pro FX")
    by_key = {(f.name, f.input.channel): box(f) for f in catalog_controls("Numark Mixtrack Pro FX")}
    for channel in (5, 6):
        assert by_key[("BEAT JUMP", channel)] == by_key[("HOT CUE", channel)] is not None
        assert by_key[("SAMPLE 2", channel)] == by_key[("SAMPLE", channel)] is not None
    assert by_key[("HOT CUE", 5)] != by_key[("HOT CUE", 6)]


def test_the_xdj_xz_jog_touch_is_framed_on_its_jog():
    """The light check framed nothing for "Jog dial touch" (2026-12-31): it has no marker of its own."""
    assert resolve_geometry_label("XDJ-XZ", "Jog dial touch") == "Jog wheel"
    assert resolve_geometry_label("XDJ-XZ", "Jog dial touch (+SHIFT)") == "Jog wheel"
    assert resolve_geometry_label("XDJ-XZ", "Jog dial touch", right=True) == "Jog wheel (R)"
