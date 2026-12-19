"""One "working on" controller for the whole Controller tab."""

from __future__ import annotations

import pytest

from djmidi import catalog
from djmidi.gui import main_window as main_window_module
from djmidi.gui.current_controller import ControllerBar, ControllerSelection
from djmidi.gui.main_window import MainWindow


@pytest.fixture(autouse=True)
def _every_controller_enabled():
    catalog.set_enabled_plugin_ids(None)


def test_nothing_is_chosen_until_refresh_then_the_plugged_controller_wins():
    plugged: list[str] = []
    selection = ControllerSelection(lambda: ["A", "B", "C"], lambda: plugged)
    seen: list[str] = []
    selection.changed.connect(seen.append)
    selection.refresh()
    assert selection.current == "A"  # nothing plugged: the first
    plugged.append("C")
    selection.refresh()
    assert selection.current == "C" and seen == ["A", "C"]
    selection.refresh()
    assert seen == ["A", "C"]  # no change, no signal


def test_a_controller_the_dj_picked_is_not_moved_by_a_plug_in():
    plugged: list[str] = []
    selection = ControllerSelection(lambda: ["A", "B", "C"], lambda: plugged)
    selection.refresh()
    assert selection.set_current("B", by_user=True)
    plugged.append("C")
    selection.refresh()
    assert selection.current == "B"
    assert not selection.set_current("nope")


def test_the_bar_lists_plugged_controllers_first_and_picking_one_selects_it():
    selection = ControllerSelection(lambda: ["A", "B", "C"], lambda: ["B"])
    bar = ControllerBar(selection)
    assert [bar.combo.itemData(i) for i in range(3)] == ["B", "A", "C"]
    assert bar.combo.itemText(0).startswith("●") and not bar.combo.itemText(1).startswith("●")
    bar.combo.setCurrentIndex(2)
    bar._picked(2)
    assert selection.current == "C" and selection.chosen
    assert bar.combo.currentData() == "C"


def test_every_tool_of_the_controller_tab_follows_the_shared_controller(tmp_path, monkeypatch):
    monkeypatch.setattr(main_window_module, "list_input_ports", list)
    window = MainWindow()
    names = catalog.CONTROLLER_NAMES
    target = "DDJ-XP2" if "DDJ-XP2" in names else names[-1]
    assert window.controller_selection.set_current(target, by_user=True)
    assert window.controller_image_view.current_controller_name() == target
    assert window.atelier_view.controller_combo.currentText() == target
    # the tools' own pickers are hidden: the bar is the one place
    assert window.controller_image_view._combo.isHidden() and window.atelier_view.controller_combo.isHidden()
    # and the other way round: a tool that moves the controller moves the bar
    other = next(n for n in names if n != target)
    window.controller_image_view.set_controller(other)
    assert window.controller_selection.current == other
    assert window.controller_bar.combo.currentData() == other
    window.close()


def test_the_designer_opens_the_surface_of_the_chosen_controller(tmp_path):
    from djmidi.atelier import surface as model

    window = MainWindow()
    designer = window.surface_designer
    surface = model.Surface("Mine XP2")
    surface.controller = "DDJ-XP2"
    model.save(surface, designer.directory())
    designer.reload()
    assert designer.show_controller("DDJ-XP2") is True or designer.surface.controller == "DDJ-XP2"
    assert designer.surface.name == "Mine XP2"
    assert designer.show_controller("DDJ-XP2") is False  # already shown
    assert designer.show_controller("Behringer CMD LC-1") is False  # none drawn: nothing created
    window.close()
