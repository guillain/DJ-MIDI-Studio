"""My controllers: a card per controller, four lines each, one action per line."""

from __future__ import annotations

from pathlib import Path

import pytest

from djmidi import catalog
from djmidi import controller_hub as hub
from djmidi.gui.main_window import MainWindow

NAMES = ["A", "B", "C", "D"]


def _cards(**kw):
    return hub.build_cards(NAMES, **kw)


def _card_a(**kw):
    return next(card for card in _cards(**kw) if card.controller == "A")


def test_only_plugged_asked_for_or_started_controllers_get_a_card_plugged_first():
    cards = _cards(plugged=["C"], shown=["D"], has_captures=lambda c: c == "B")
    assert [(c.controller, c.plugged) for c in cards] == [("C", True), ("B", False), ("D", False)]


def test_a_fresh_controller_has_four_lines_with_one_action_each():
    [card] = _cards(plugged=["A"])
    assert [f.key for f in card.facets] == [hub.BUTTONS, hub.LIGHTS, hub.PADS, hub.SOFTWARE]
    assert [(f.state, f.action) for f in card.facets] == [
        (hub.TODO, hub.CHECK), (hub.TODO, hub.FIND_LIGHTS), (hub.OPTIONAL, hub.SOUNDS), (hub.OPTIONAL, hub.MAPPING)]
    assert card.todo == 2
    assert card.facets[1].text() == "Its lights are not found yet."


def test_lights_go_from_not_found_to_no_scene_to_lit_by_the_scene():
    def lights(has_leds, scene):
        card = _card_a(plugged=["A"], has_leds=lambda _c: has_leds, scene_of=lambda _c: scene)
        return card.facets[1]

    assert lights(False, None).text_key == "no_lights"
    assert lights(True, None).text_key == "no_scene" and lights(True, None).action == hub.SCENE
    done = lights(True, "Warm-up")
    assert (done.state, done.text()) == (hub.OK, "Lit by the scene Warm-up.")


def test_pads_and_software_lines_say_what_is_there():
    card = _card_a(
        plugged=["A"], has_captures=lambda _c: True, has_leds=lambda _c: True, scene_of=lambda _c: "Setup",
        surface_of=lambda _c: hub.SurfaceInfo(1, 3), mapping_files=lambda _c: [Path("x/xdj-xz ddj-xp2.xml")],
    )
    assert card.todo == 0
    assert card.facets[2].text() == "3 sound(s) on its pads."
    assert card.facets[3].text() == "Mapping: xdj-xz ddj-xp2.xml."
    drawn = _card_a(plugged=["A"], surface_of=lambda _c: hub.SurfaceInfo(1, 0))
    assert drawn.facets[2].text_key == "no_sound"
    lit_only = _card_a(plugged=["A"], surface_of=lambda _c: hub.SurfaceInfo(1, 0, 2))
    assert (lit_only.facets[2].state, lit_only.facets[2].text()) == (hub.OK, "2 pad(s) lit when pressed.")
    both = _card_a(plugged=["A"], surface_of=lambda _c: hub.SurfaceInfo(1, 3, 2))
    assert both.facets[2].text() == "3 sound(s) on its pads, 2 pad(s) lit when pressed."


@pytest.fixture(autouse=True)
def _every_controller_enabled():
    catalog.set_enabled_plugin_ids(None)


def test_the_view_lists_the_cards_and_its_buttons_ask_for_the_tool(monkeypatch):
    window = MainWindow()
    view = window.controller_hub_view
    target = catalog.CONTROLLER_NAMES[0]
    window.controller_selection.set_current(target, by_user=True)
    view.refresh()
    assert target in view.card_controllers()  # the controller worked on is always shown
    asked = []
    view.actionRequested.connect(lambda controller, action: asked.append((controller, action)))
    button = next(b for b in view._body.findChildren(type(view.more_button)) if b.text() == "Check it")
    button.click()
    assert asked == [(target, hub.CHECK)]
    assert window.left_tabs.tabText(window._tab_indexes["hub"]) == "My controllers"
    window.close()


def test_a_hub_action_selects_the_controller_and_opens_its_tool(monkeypatch):
    window = MainWindow()
    names = catalog.CONTROLLER_NAMES
    target = "DDJ-XP2" if "DDJ-XP2" in names else names[-1]
    window._on_hub_action(target, hub.SCENE)
    assert window.controller_selection.current == target
    assert window.left_tabs.currentIndex() == window._tab_indexes["atelier"]
    window._on_hub_action(target, hub.MAPPING)
    assert window.left_tabs.currentIndex() == window._tab_indexes["controller"]
    window.close()


def test_the_studio_follows_the_scene_picked_at_the_top():
    window = MainWindow()
    window._set_active_sync_scene("Peak")
    assert window.atelier_view.scene_combo.currentText() == "Peak"
    assert window.atelier_view.scene_combo.isHidden()
    window.close()


def test_a_fresh_install_with_nothing_plugged_shows_no_controller_as_the_djs(monkeypatch):
    """Golden rule audit: Working on falls back to the catalog's first model, but My controllers
    must not list that model's to-do as if the DJ owned it."""
    from djmidi.gui import main_window as main_window_mod

    monkeypatch.setattr(main_window_mod, "list_input_ports", list)
    window = MainWindow()
    view = window.controller_hub_view
    window.refresh_controller_selection()
    assert window.controller_selection.current  # the tools still have a model to show
    view.refresh()
    assert view.card_controllers() == []
    assert view.headline.text() == "No controller yet: plug one in, or add one below."
    # Picked by the DJ: now it's theirs.
    window.controller_selection.set_current(catalog.CONTROLLER_NAMES[-1], by_user=True)
    view.refresh()
    assert view.card_controllers() == [catalog.CONTROLLER_NAMES[-1]]
    window.close()


def test_the_cards_sit_two_by_two_on_a_wide_window_and_one_per_row_on_a_narrow_one():
    from djmidi.gui.controller_hub_view import ControllerHubView

    view = ControllerHubView(lambda shown: _cards(plugged={"A", "B", "C"}))
    view.resize(1400, 800)
    view.show()  # resizes reach a shown window only
    grid = view._body_layout

    def place(name):
        frame = next(t for t in view._tiles if t.findChild(type(view.headline), "hubCardTitle").text() == name)
        row, column, _, _ = grid.getItemPosition(grid.indexOf(frame))
        return row, column

    assert view.columns == 2
    assert [place(name) for name in view.card_controllers()] == [(0, 0), (0, 1), (1, 0)]
    view.resize(700, 800)
    assert view.columns == 1
    assert [place(name) for name in view.card_controllers()] == [(0, 0), (1, 0), (2, 0)]
    view.deleteLater()


def test_a_card_tells_how_many_lights_are_left_to_try(tmp_path):
    """#803: the light atlas on the card — 53 of 79 checked on the maintainer's XDJ-XZ on 2026-12-27."""
    from djmidi.atelier import light_atlas
    from djmidi.atelier.features import features_for
    from djmidi.atelier.led_data import LedRecord, save_led_record

    controller = "XDJ-XZ"
    candidates = light_atlas.light_candidates(list(features_for(controller)))
    first, second = candidates[0], candidates[1]
    save_led_record(controller, LedRecord(first.id, first.led.channel, first.led.note), tmp_path)
    save_led_record(controller, LedRecord(second.id, second.led.channel, second.led.note, dark=True), tmp_path)
    known = light_atlas.coverage(controller, tmp_path)
    assert (known.total, known.lit, known.none, known.untried) == (len(candidates), 1, 1, len(candidates) - 2)
    assert light_atlas.coverage("Not a controller", tmp_path) is None

    [card] = hub.build_cards(
        [controller], [controller], has_leds=lambda _c: True, light_coverage=lambda _c: known
    )
    lights = next(facet for facet in card.facets if facet.key == hub.LIGHTS)
    assert lights.state == hub.TODO and lights.action == hub.FIND_LIGHTS
    assert lights.text() == f"2 of its {len(candidates)} lights checked: {len(candidates) - 2} still to try."
    assert lights.label() == "Try the lights left"
    done = light_atlas.LightCoverage(4, 3, 1, 0)
    [card] = hub.build_cards([controller], [controller], has_leds=lambda _c: True, light_coverage=lambda _c: done)
    assert next(f for f in card.facets if f.key == hub.LIGHTS).text_key == "no_scene"


def test_a_controller_with_pads_gets_a_sampler_line_that_says_what_is_there():
    [plain] = _cards(plugged=["A"])
    assert hub.SAMPLER not in [f.key for f in plain.facets]  # no pads known: no sampler line
    [card] = _cards(plugged=["A"], has_pads=lambda c: True)
    assert [f.key for f in card.facets] == [hub.BUTTONS, hub.LIGHTS, hub.PADS, hub.SAMPLER, hub.SOFTWARE]
    sampler = card.facets[3]
    assert (sampler.state, sampler.action, sampler.label()) == (hub.OPTIONAL, hub.OPEN_SAMPLER, "Make a sampler")
    assert card.todo == 2  # optional: it never counts as something left to do
    empty = _card_a(plugged=["A"], surface_of=lambda c: hub.SurfaceInfo(1, samplers=1))
    assert empty.facets[3].text() == "A sampler on its pads, no sound yet: one per row."
    assert empty.facets[3].label() == "Open the sampler" and empty.facets[3].state == hub.OPTIONAL
    ready = _card_a(plugged=["A"], surface_of=lambda c: hub.SurfaceInfo(1, 4, samplers=1, sampler_sounds=4))
    assert ready.facets[3].state == hub.OK and ready.facets[3].text() == "A sampler on its pads: 4 sound(s) ready."


def test_the_sampler_button_opens_the_designer_on_the_pad_grid_set_as_a_sampler():
    from djmidi.atelier import surface as surface_model
    from djmidi.gui import main_window as main_window_module

    assert main_window_module._has_pads("Behringer CMD LC-1")  # its grid is of lit buttons, not "pads"
    window = MainWindow()
    window._on_hub_action("Behringer CMD LC-1", hub.OPEN_SAMPLER)
    assert window.left_tabs.currentIndex() == window._tab_indexes["designer"]
    designer = window.surface_designer
    panel = designer.canvas.selected_panel
    assert panel is not None and panel.sampler is not None and panel.name == "GRID"
    assert designer.sampler_shown and "Sampler ready on GRID" in designer.touch_label.text()
    saved = next(s for s in surface_model.load_all(designer.directory()) if s.controller == "Behringer CMD LC-1")
    assert [p.name for p in saved.panels if p.sampler is not None] == ["GRID"]
    window._on_hub_action("Behringer CMD LC-1", hub.OPEN_SAMPLER)  # again: the same surface, the same grid
    assert len([s for s in surface_model.load_all(designer.directory()) if s.controller == "Behringer CMD LC-1"]) == 1
    [card] = [c for c in window._hub_cards({"Behringer CMD LC-1"}) if c.controller == "Behringer CMD LC-1"]
    assert next(f for f in card.facets if f.key == hub.SAMPLER).text_key == "sampler_empty"
    panel = designer.canvas.selected_panel
    pad = next(c for c in designer.surface.controls if c.panel == panel.id)
    designer.canvas.select(pad)
    assert designer.sampler_link.isVisibleTo(designer)  # a pad of the sampler: its settings one click away
    designer.canvas.select_panel(None)
    designer.canvas.select(pad)
    designer.sampler_link.click()
    assert designer.canvas.selected_panel.id == panel.id
    window.close()
