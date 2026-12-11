"""A colour picked in the Studio or the Designer lights the real pad and every virtual controller."""

from types import SimpleNamespace

import pytest

from djmidi import catalog
from djmidi.atelier.features import feature_by_id, features_for
from djmidi.atelier.led_data import LedRecord, save_led_record
from djmidi.gui.colour_names import light_colour
from djmidi.gui.pad_light import PadLighter

BLUE = light_colour("bleu")


@pytest.fixture(autouse=True)
def _every_controller_enabled():
    catalog.set_enabled_plugin_ids(None)


def _pad(controller="DDJ-XP2", name="Pad 3"):
    return next(f for f in features_for(controller) if f.kind == "pad" and f.name.startswith(f"Deck 1 {name} (PAD MODE 1)") and f.led)


def _name_colours(feature, colours):
    save_led_record(feature.controller, LedRecord(feature.id, feature.led.channel, feature.led.note, colours=colours))
    return feature_by_id(feature.controller, feature.id)


def test_the_lighter_sends_to_the_real_controller_and_shows_on_virtual_ones():
    pad = _pad()
    shown, sent = [], []
    view = SimpleNamespace(show_light=lambda feature, colour: shown.append((feature.id, colour)))
    lighter = PadLighter(
        views=lambda: [view, object()],  # a view without lights is skipped
        ports=lambda: ["IAC Driver Bus 1", "DDJ-XP2"],
        sender=lambda **message: sent.append(message),
    )
    assert lighter.light(pad, 5, BLUE)
    assert shown == [(pad.id, BLUE)]
    assert sent == [
        {"output_port_name": "DDJ-XP2", "event_type": "Note On", "channel_1_based": pad.led.channel,
         "data1": pad.led.note, "data2": 5}
    ]
    unplugged = PadLighter(views=lambda: [view], ports=lambda: ["IAC Driver Bus 1"], sender=sent.append)
    assert not unplugged.light(pad, 5, BLUE) and len(sent) == 1  # nothing sent, the virtual one still shows it
    assert len(shown) == 2


def test_a_virtual_controller_shows_the_light_of_its_own_model_only():
    from djmidi.gui.controller_emulator import ControllerEmulatorView

    view = ControllerEmulatorView(config_provider=lambda: None)
    view._combo.setCurrentText("DDJ-XP2")
    pad = _pad()
    key = view.show_light(pad, BLUE)
    assert key is not None and view._emulator.light_colour(key) == BLUE
    view.show_light(pad, None)
    assert view._emulator.light_colour(key) is None
    other = next(f for f in features_for("Behringer CMD LC-1") if f.led)
    assert view.show_light(other, BLUE) is None
    view.close()


def test_the_studio_lights_the_pad_when_a_colour_is_picked():
    from djmidi.gui.atelier_view import AtelierView

    view = AtelierView(
        sync_set_provider=lambda _c, _s: None,
        scene_names_provider=lambda: ["Default"],
        active_scene_provider=lambda: "Default",
    )
    view.controller_combo.setCurrentText("DDJ-XP2")
    pad = view.pick_key(("DDJ-XP2", "PAD", "Pad 3"))
    _name_colours(pad, {5: "bleu"})
    view.refresh_library("DDJ-XP2")
    view.pick_key(("DDJ-XP2", "PAD", "Pad 3"))
    lit = []
    view.light_pad = lambda feature, value, colour: lit.append((feature.id, value, colour)) or True
    view.colour_buttons["bleu"].click()
    assert lit == [(pad.id, 5, BLUE)]
    assert "lit on your controller" in view.status_label.text()
    view.close()


def test_the_designer_lights_the_real_pad_with_its_named_colours(tmp_path):
    from djmidi.gui.surface_designer import SurfaceDesigner

    pad = _name_colours(_pad(), {5: "bleu", 9: "rouge"})
    designer = SurfaceDesigner(directory=lambda: tmp_path)
    lit = []
    designer.light_pad = lambda feature, value, colour: lit.append((feature.id, value, colour)) or True
    surface = designer.from_controller("DDJ-XP2")
    assert surface.controller == "DDJ-XP2"
    control = next(c for c in designer.surface.controls if (c.channel, c.number) == (pad.input.channel, pad.input.number))
    designer.canvas.select(control)
    assert list(designer.named_buttons) == ["bleu", "rouge"]
    assert not designer.app_swatches.isVisibleTo(designer)
    assert designer.colour_note.text() == "Lights the pad on your controller too."
    designer.named_buttons["bleu"].click()
    assert lit == [(pad.id, 5, BLUE)] and (control.colour, control.light) == (BLUE, 5)
    assert designer.named_buttons["bleu"].isChecked()
    designer.named_buttons["bleu"].click()  # again: out
    assert lit[-1] == (pad.id, pad.led.off_value, None) and (control.colour, control.light) == ("", None)

    # A pad whose colours have no names yet: the app's swatches light it in its usual colour.
    other = next(
        c for c in designer.surface.controls
        if c.lit and c is not control and (f := designer.feature_of(c)) is not None and f.led and not f.led.colours
    )
    designer.canvas.select(other)
    assert designer.app_swatches.isVisibleTo(designer) and designer.find_colours_button.isVisibleTo(designer)
    asked = []
    designer.coloursRequested.connect(asked.append)
    designer.find_colours_button.click()
    assert asked == ["DDJ-XP2"]
    designer.colour_buttons[0].click()
    feature = designer.feature_of(other)
    assert lit[-1] == (feature.id, feature.led.on_value, designer.colour_buttons[0].property("swatch"))
    designer.close()


def test_a_hand_drawn_surface_learns_its_controller_and_keeps_the_light(tmp_path):
    from djmidi.atelier import surface as model
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner(directory=lambda: tmp_path)
    designer.listen = lambda: True
    control = designer.canvas.add("pad", (0, 0))
    assert control is not None
    designer.canvas.select(control)
    assert designer.colour_note.text() == "Shown in the app only."
    pad = _pad()
    designer.learn_button.setChecked(True)
    designer.show()
    event = SimpleNamespace(
        direction="in", event_type="Note On", channel=str(pad.input.channel), data1=str(pad.input.number),
        data2="127", port="DDJ-XP2",
    )
    assert designer.feed_event(event)
    assert designer.surface.controller == "DDJ-XP2"
    designer.canvas.select(control)
    assert designer.colour_note.text() != "Shown in the app only."

    control.colour, control.light = BLUE, 5
    again = model.Surface.from_json(designer.surface.to_json())
    assert again.controller == "DDJ-XP2" and again.controls[-1].light == 5
    designer.close()


def test_the_main_window_wires_one_lighter_and_sends_nothing_in_tests():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    assert window.atelier_view.light_pad == window.pad_lighter.light
    assert window.surface_designer.light_pad == window.pad_lighter.light
    assert window.pad_lighter.port_for("DDJ-XP2") is None
    window.close()
