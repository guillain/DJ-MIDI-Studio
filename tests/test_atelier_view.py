"""Atelier step 4 (issue #413): the Atelier tab, a scene designer."""

import pytest

from djmidi import catalog
from djmidi.controller_sync import ControllerSyncSet, SyncMessage
from djmidi.gui.atelier_view import AtelierView

SYNC = "deck.beat-sync@1"
SYNC_ON = SyncMessage("Note On", 1, 88, 127)
STRANGER = SyncMessage("Control Change", 16, 120, 5)
CLUB = ControllerSyncSet("DDJ-XP2", "DDJ-XP2", (SYNC_ON, STRANGER), scene="Club")


@pytest.fixture(autouse=True)
def _every_controller_enabled():
    catalog.set_enabled_plugin_ids(None)


def _view(stored=None) -> AtelierView:
    sets = {("DDJ-XP2", "Club"): CLUB} if stored is None else stored
    view = AtelierView(
        sync_set_provider=lambda controller, scene: sets.get((controller, scene)),
        scene_names_provider=lambda: ["Default", "Club"],
        active_scene_provider=lambda: "Club",
    )
    view.controller_combo.setCurrentText("DDJ-XP2")
    return view


def test_a_stored_sync_set_shows_as_the_scene_state():
    view = _view()
    assert view.scene_combo.currentText() == "Club"
    lines = [view.state_list.item(row).text() for row in range(view.state_list.count())]
    assert lines[0] == "BEAT SYNC (deck 1): LED on"
    assert "kept as is" in lines[1]
    assert ("DDJ-XP2", "DECK", "BEAT SYNC") in view.photo._led_keys
    assert not view.is_dirty


def test_each_deck_lights_its_own_side_of_the_photo():
    both = ControllerSyncSet("DDJ-XP2", messages=(SYNC_ON, SyncMessage("Note On", 2, 88, 127)), scene="Club")
    view = _view({("DDJ-XP2", "Club"): both})
    assert view.photo._led_keys == {("DDJ-XP2", "DECK", "BEAT SYNC"), ("DDJ-XP2", "DECK", "BEAT SYNC (R)")}


def test_clicking_a_control_and_choosing_its_led_edits_the_scene():
    view = _view()
    feature = view.pick_key(("DDJ-XP2", "PAD", "Pad 3"))
    assert feature is not None and feature.deck == 1
    assert view.feature_card.feature == feature
    view.set_led_choice(2)  # on
    assert view.scene.led_value(feature.id) == 127 and view.is_dirty
    view.set_led_choice(3, 42)  # a value
    assert view.scene.led_value(feature.id) == 42
    view.set_led_choice(0)  # not set
    assert view.scene.led_value(feature.id) is None


def test_saving_emits_the_sync_set_and_keeps_unknown_messages():
    view = _view()
    saved = []
    view.saveRequested.connect(saved.append)
    view.select_feature(SYNC)
    view.set_led_choice(1)  # off
    result = view.save()
    assert saved == [result]
    assert result.scene == "Club" and result.output_port == "DDJ-XP2"
    assert result.messages == (SyncMessage("Note On", 1, 88, 0), STRANGER)
    assert not view.is_dirty


def test_send_emits_the_unsaved_scene():
    view = _view()
    sent = []
    view.sendRequested.connect(sent.append)
    view.send_button.click()
    assert sent and sent[0].messages == (SYNC_ON, STRANGER)


def test_switching_scene_reloads_and_clear_keeps_raw_messages():
    view = _view()
    view.scene_combo.setCurrentText("Default")
    assert view.scene.messages() == ()
    view.scene_combo.setCurrentText("Club")
    view.clear_leds()
    assert view.scene.messages() == (STRANGER,)


def test_the_main_window_stores_a_saved_scene_in_the_preferences():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    view = window.atelier_view
    view.controller_combo.setCurrentText("DDJ-XP2")
    view.select_feature(SYNC)
    view.set_led_choice(2)
    view.save()
    stored = window.preferences.sync_set_for("DDJ-XP2", window.preferences.active_sync_scene)
    assert stored is not None and SYNC_ON in stored.messages
    window.close()


def test_rings_of_leds_are_set_in_the_scene_and_saved_with_it():
    from djmidi.atelier.led_data import (
        RING_LED,
        LedRecord,
        ring_id,
        ring_label,
        save_led_record,
    )
    from djmidi.atelier.scene import Scene

    ring = LedRecord(ring_id("Encoder 1", 8), 8, 16, 8, 0, kind=RING_LED, positions=15)
    assert ring_label(ring) == "Encoder 1"
    scene = Scene("DDJ-XP2", [STRANGER])
    scene.set_ring(ring, 5)
    scene.set_ring(ring, 7)  # replaced in place
    assert scene.ring_value(ring) == 7 and scene.raw_messages == [STRANGER, SyncMessage("Control Change", 8, 16, 7)]
    scene.set_ring(ring, None)
    assert scene.ring_value(ring) is None and scene.raw_messages == [STRANGER]

    view = _view()
    assert view.rings_box.isHidden()  # no ring recorded: no box
    save_led_record("DDJ-XP2", ring)
    view.refresh_library("DDJ-XP2")
    assert not view.rings_box.isHidden()  # shown in the light scene mode
    view.lower_tabs.setCurrentIndex(1)
    assert view.rings_box.isHidden()  # not while remapping
    view.lower_tabs.setCurrentIndex(0)
    spin = view.ring_spins[ring.feature_id]
    assert spin.value() == -1 and spin.maximum() == 15
    spin.setValue(4)
    assert "Ring Encoder 1: LED 4" in [view.state_list.item(i).text() for i in range(view.state_list.count())]
    assert view.save().messages[-1] == SyncMessage("Control Change", 8, 16, 4)
    view.load()  # read back from the saved set: the ring keeps its LED
    dark = LedRecord(ring.feature_id, 8, 16, 8, 64, kind=RING_LED, positions=15)  # this ring goes off on 64
    save_led_record("DDJ-XP2", dark)
    view.refresh_library("DDJ-XP2")
    view.ring_spins[ring.feature_id].setValue(0)
    assert view.scene.ring_value(dark) == 64
    view.refresh_library("DDJ-XP2")
    assert view.ring_spins[ring.feature_id].value() == 0  # read back as all off
    view.clear_leds()
    assert view.scene.ring_value(ring) is None and view.ring_spins[ring.feature_id].value() == -1


def test_a_press_on_the_real_controller_picks_its_control_in_the_studio():
    from types import SimpleNamespace

    from djmidi.atelier.features import features_for

    view = _view()
    listened = []
    view.ensure_listening = lambda: listened.append(True)
    view.show()
    assert listened  # the Studio hears the controller while shown
    lit = next(f for f in features_for("DDJ-XP2") if f.led is not None and f.input.kind == "NOTE" and f.deck == 1)

    def press(velocity="127", port="DDJ-XP2"):
        return SimpleNamespace(
            direction="in", event_type="Note On", channel=str(lit.input.channel), data1=str(lit.input.number),
            data2=velocity, port=port,
        )

    assert not view.feed_event(press(velocity="0"))  # a release does nothing
    assert view.feed_event(press())
    assert view.feature is not None and view.feature.id == lit.id
    assert "picked from your controller" in view.status_label.text()
    unknown = SimpleNamespace(direction="in", event_type="Note On", channel="16", data1="127", data2="127", port="x")
    assert not view.feed_event(unknown)
    view.hide()
    assert not view.feed_event(press())  # not on screen: the press belongs to someone else
    view.close()


def test_a_pad_is_lit_by_colour_name_and_painted_without_any_number():
    from djmidi.atelier.led_data import LedRecord, save_led_record
    from djmidi.gui import simple_mode

    view = _view()
    pad3 = view.pick_key(("DDJ-XP2", "PAD", "Pad 3"))
    # Colours not known yet: the app says so and offers the colour chart.
    assert view.colours_hint.isVisibleTo(view) and view.find_colours_button.isVisibleTo(view)
    asked = []
    view.coloursRequested.connect(asked.append)
    view.find_colours_button.click()
    assert asked == ["DDJ-XP2"]
    assert view.value_spin.isVisibleTo(view)  # nothing named yet: the raw value stays
    named = {1: "vert fix", 5: "bleu", 9: "bleu", 3: "violet"}
    save_led_record("DDJ-XP2", LedRecord(pad3.id, pad3.led.channel, pad3.led.note, colours=named))
    pad4 = view.pick_key(("DDJ-XP2", "PAD", "Pad 4"))
    save_led_record("DDJ-XP2", LedRecord(pad4.id, pad4.led.channel, pad4.led.note, colours={7: "bleu"}))
    view.refresh_library("DDJ-XP2")
    view.pick_key(("DDJ-XP2", "PAD", "Pad 3"))
    assert list(view.colour_buttons) == ["vert fix", "violet", "bleu"]  # value order, each name once
    assert not view.value_spin.isVisibleTo(view) and not simple_mode.is_expert()  # no number in simple mode
    assert not view.colour_buttons["bleu"].icon().isNull()  # a blue swatch
    view.colour_buttons["bleu"].click()
    assert view.scene.led_value(pad3.id) == 5 and view.colour_buttons["bleu"].isChecked()
    view.paint_check.setChecked(True)
    view.pick_key(("DDJ-XP2", "PAD", "Pad 4"))  # painted: its own value for blue
    assert view.scene.led_value(pad4.id) == 7
    pad5 = view.pick_key(("DDJ-XP2", "PAD", "Pad 5"))  # no colours recorded: left alone, said so
    assert view.scene.led_value(pad5.id) is None
    assert view.status_label.text() == f"{pad5.name}: no colour called bleu recorded for it."
    pad3_line = next(view.state_list.item(r).text() for r in range(view.state_list.count()) if "Pad 3" in view.state_list.item(r).text())
    assert pad3_line.endswith(": bleu")  # the scene list names the colour, not its number
