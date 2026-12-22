"""A live press lights the button of the deck it came from on the photo: decks 2/4 on the right copy, 1/3 on
the left (the maintainer's XDJ-XZ on decks 3/4 lit nothing of its own side)."""
from __future__ import annotations

import pytest

from djmidi import catalog
from djmidi.gui import layout
from djmidi.gui.geometry import CONTROL_GEOMETRY, resolve_geometry_label


def _sides():
    for definition in catalog.all_controller_definitions():
        geometry = CONTROL_GEOMETRY.get(definition.name, {})
        for entry in definition.static_entries:
            if len(entry.channels) < 2:
                continue
            kind = "Note On" if entry.note_or_cc == "NOTE" else "Control Change"
            for channel in entry.channels:
                hits = catalog.on_channel_heard(channel, catalog.lookup(channel, kind, entry.data1))
                for hit in hits:
                    if hit.controller != definition.name or hit.name != entry.name:
                        continue
                    right = layout.is_definitively_right_side(hit.controller, hit.section, hit)
                    label = resolve_geometry_label(hit.controller, hit.name, right)
                    plain = resolve_geometry_label(hit.controller, hit.name)
                    if plain is not None and f"{plain} (R)" in geometry:
                        yield definition.name, entry.name, channel, label, plain


SIDES = list(_sides())


def test_every_controller_with_two_sides_is_checked():
    assert {"XDJ-XZ", "DDJ-XP2", "DDJ-1000", "DDJ-FLX10", "DDJ-REV1", "DDJ-REV5"} <= {side[0] for side in SIDES}


@pytest.mark.parametrize("controller", sorted({side[0] for side in SIDES}))
def test_both_sides_of_a_controller_light_on_the_photo(controller):
    seen = {}
    for name, entry, channel, label, plain in (side for side in SIDES if side[0] == controller):
        seen.setdefault(entry, set()).add(label)
        assert label in (plain, f"{plain} (R)"), (entry, channel, label)
    lopsided = [entry for entry, labels in seen.items() if len(labels) < 2]
    assert not lopsided, f"{controller}: one side only for {lopsided}"


def test_the_xdj_xz_decks_3_and_4_light_their_own_side():
    for channel, expected in (("1", "PLAY/PAUSE"), ("2", "PLAY/PAUSE (R)"), ("3", "PLAY/PAUSE"), ("4", "PLAY/PAUSE (R)")):
        [hit] = [h for h in catalog.on_channel_heard(channel, catalog.lookup(channel, "Note On", "0")) if h.controller == "XDJ-XZ"]
        assert hit.channels == (channel,)
        right = layout.is_definitively_right_side(hit.controller, hit.section, hit)
        assert resolve_geometry_label("XDJ-XZ", hit.name, right) == expected
