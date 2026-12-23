import pytest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
)

from djmidi.gui import theme
from djmidi.gui.introduction_view import IntroductionView
from djmidi.gui.window_size import ResponsiveRow


@pytest.fixture(autouse=True)
def _dark_theme():
    """These tests read the dark theme's colours: start from it whatever an earlier
    test on this xdist worker left on (the order changes as tests are added)."""
    theme.apply_theme(QApplication.instance(), "dark")
    yield
    theme.apply_theme(QApplication.instance(), "dark")


def test_refresh_controllers_populates_known_names():
    view = IntroductionView()
    view.refresh_controllers()
    assert view._controller_combo.count() >= 2
    assert "DDJ-XP2" in [view._controller_combo.itemText(i) for i in range(view._controller_combo.count())]


def test_drilldown_signal_emits_target_and_selected_controller():
    view = IntroductionView()
    view._controller_combo.setCurrentText("XDJ-XZ")

    captured: list[tuple[str, str]] = []
    view.drillDownRequested.connect(lambda target, controller: captured.append((target, controller)))

    view._emit_drilldown("deck")
    assert captured == [("deck", "XDJ-XZ")]


def test_set_controller_selects_dashboard_controller():
    view = IntroductionView()
    assert view.set_controller("XDJ-XZ")
    assert view._controller_combo.currentText() == "XDJ-XZ"
    assert not view.set_controller("Unknown controller")


def test_refresh_controllers_builds_controller_cards():
    view = IntroductionView()
    view.refresh_controllers()
    assert "DDJ-XP2" in view._card_stats
    assert "XDJ-XZ" in view._card_stats
    assert view._controller_tabs.count() == len(view._card_stats)
    assert [view._controller_tabs.tabText(i) for i in range(view._controller_tabs.count())] == list(
        view._card_stats
    )
    first_card = view._controller_tabs.widget(0)
    assert first_card.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding


def test_set_loaded_config_info_updates_status_label():
    view = IntroductionView()
    view.set_loaded_config_info("/tmp/example.xml", control_count=640)
    assert "example.xml" in view._loaded_file_label.text()
    assert "640" in view._loaded_file_label.text()


def test_usage_summary_updates_card_stats():
    view = IntroductionView()
    usage = {
        ("DDJ-XP2", "PAD", "Pad 1"): {"1": {"codfather_st", "foo"}},
        ("DDJ-XP2", "PAD", "Pad 2"): {"2": {"bar"}},
        ("XDJ-XZ", "PAD", "Pad 5"): {"1": {"baz"}},
    }
    view.set_usage_summary(usage)
    text = view._card_stats["DDJ-XP2"].text()
    assert "2 cell(s)" in text
    assert "2 deck(s)" in text
    assert "3 function(s)" in text


def test_dashboard_exposes_independent_midi_tool_buttons():
    view = IntroductionView()
    requested: list[str] = []
    view.toolRequested.connect(requested.append)
    buttons = {button.text(): button for button in view.findChildren(QPushButton)}
    buttons["Open Live Monitor"].click()
    buttons["Open MIDI Routing"].click()
    buttons["Open MIDI Clock"].click()
    buttons["Open Metronome"].click()
    assert requested == ["monitor", "routing", "clock", "metronome"]


def test_controller_cards_use_compact_drilldown_labels():
    view = IntroductionView()
    labels = {button.text() for button in view.findChildren(QPushButton)}
    assert {"Channel", "Controller", "Images"}.issubset(labels)
    assert "By Channel" not in labels
    assert "By Controller" not in labels


def test_refresh_midi_availability_marks_matching_controller():
    view = IntroductionView()
    view.refresh_midi_availability(["USB DDJ-XP2 MIDI 1"])
    assert view._availability_labels["DDJ-XP2"].text() == "Plugged in"
    assert view._availability_labels["XDJ-XZ"].text() == "Not plugged in"


def test_availability_labels_restyle_live_on_a_theme_switch():
    """The "not checked"/"not detected" availability labels used to set a
    literal hardcoded gray, so they never adapted to Light -- and since
    refresh_midi_availability only reruns on a MIDI port-list change (a
    relatively rare event), a live theme switch needed its own reconnect,
    not just a token swap, to actually update them without one."""
    view = IntroductionView()
    view.refresh_midi_availability([])  # every label starts "not checked"
    label = view._availability_labels["DDJ-XP2"]
    try:
        theme.apply_theme(QApplication.instance(), "light")
        assert theme.colors("light")["disabled_text"] in label.styleSheet()

        theme.apply_theme(QApplication.instance(), "dark")
        assert theme.colors("dark")["disabled_text"] in label.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_dashboard_content_is_wrapped_in_a_scroll_area():
    """Issue #19: below ~750px window height the Controller overview card's
    drill-down buttons fell off the bottom with no way to reach them. The
    whole tab is now inside a QScrollArea so every control stays reachable."""
    from PySide6.QtWidgets import QScrollArea

    view = IntroductionView()
    scrolls = view.findChildren(QScrollArea)
    assert scrolls, "Dashboard tab is not scrollable"
    scroll = scrolls[0]
    assert scroll.widgetResizable() is True
    # The drill-down buttons live inside the scrolled content, not the view's
    # own (empty) outer layout.
    assert scroll.widget() is not None
    channel_btn = next(
        b for b in view.findChildren(QPushButton) if b.text() == "Channel"
    )
    assert scroll.widget().isAncestorOf(channel_btn)


# ─── Loaded-software visual differentiation (issue #121) ────────────────────


def test_loaded_file_label_and_badge_show_the_software_name():
    view = IntroductionView()
    view.set_loaded_config_info("mymapping.xml", 42, software_id="serato", software_name="Serato DJ")
    assert "mymapping.xml" in view._loaded_file_label.text()
    assert "42 control(s)" in view._loaded_file_label.text()
    assert view._software_badge_label.text() == "Serato DJ"
    assert not view._software_badge_label.isHidden()
    assert "#e8792a" in view._software_badge_label.styleSheet()  # dark mode default


def test_badge_hidden_and_description_neutral_when_nothing_loaded():
    view = IntroductionView()
    assert view._loaded_file_label.isHidden()  # the Your files card already says nothing is open
    view.set_loaded_config_info("x.xml", 1, software_id="serato", software_name="Serato DJ")
    assert not view._loaded_file_label.isHidden()
    view.set_loaded_config_info(None)
    assert view._loaded_file_label.isHidden()
    assert view._software_badge_label.isHidden()
    assert "Serato or Traktor" in view._description_label.text()


def test_description_names_the_loaded_software():
    view = IntroductionView()
    view.set_loaded_config_info("x.nml", 2, software_id="traktor", software_name="Native Instruments Traktor")
    assert "your Native Instruments Traktor mapping" in view._description_label.text()
    assert view._software_badge_label.text() == "Native Instruments Traktor"


def test_unknown_software_id_falls_back_to_a_neutral_badge_color():
    view = IntroductionView()
    view.set_loaded_config_info("x.xml", 1, software_id="__future_plugin__", software_name="Future Software")
    assert not view._software_badge_label.isHidden()
    assert view._software_badge_label.text() == "Future Software"


def test_theme_change_restyles_a_visible_badge():
    view = IntroductionView()
    view.set_loaded_config_info("x.xml", 1, software_id="traktor", software_name="Native Instruments Traktor")
    dark_style = view._software_badge_label.styleSheet()
    theme.apply_theme(QApplication.instance(), "light")
    try:
        assert view._software_badge_label.styleSheet() != dark_style
        assert "#0a7fa0" in view._software_badge_label.styleSheet()
    finally:
        theme.apply_theme(QApplication.instance(), "dark")


def test_controller_card_photos_load_only_when_their_card_is_shown():
    """Issue #264: only the visible card's photo is loaded at startup."""
    view = IntroductionView()
    tabs = view._controller_tabs
    assert tabs.count() > 1
    first, second = tabs.widget(0), tabs.widget(1)
    assert not any(first.isAncestorOf(label) for label in view._pending_card_images)
    assert any(second.isAncestorOf(label) for label in view._pending_card_images)
    tabs.setCurrentIndex(1)
    assert not any(second.isAncestorOf(label) for label in view._pending_card_images)
    image = next(label for label in second.findChildren(QLabel) if label.minimumWidth() == 320)
    assert not image.pixmap().isNull() or image.text() == "Image unavailable"


def test_simple_mode_shows_only_the_plugged_in_controllers_cards():
    view = IntroductionView()
    view.refresh_midi_availability(["DDJ-XP2"])
    tabs = view._controller_tabs
    shown = [tabs.tabText(i) for i in range(tabs.count()) if tabs.isTabVisible(i)]
    assert shown == ["DDJ-XP2"]
    view.set_expert_mode(True)
    assert all(tabs.isTabVisible(i) for i in range(tabs.count()))
    view.set_expert_mode(False)
    view.refresh_controllers()  # cards rebuilt: no stale widget is touched
    view.set_expert_mode(True)


def test_expert_dashboard_next_to_a_docked_tool_has_no_sideways_scroll_and_stacks_its_cards():
    """A tool docked beside the Dashboard leaves ~760 px: the four cards stack instead of being
    squeezed, and nothing (Back to simple mode, See what's missing) is cut off."""
    view = IntroductionView()
    view.set_expert_mode(True)
    scroll = view.findChild(QScrollArea)
    for width, stacked in ((1100, False), (760, True)):
        view.resize(width, 900)
        view.show()
        QApplication.processEvents()
        QApplication.processEvents()
        assert not scroll.horizontalScrollBar().isVisible(), width
        assert view.findChild(ResponsiveRow).is_stacked() is stacked, width


def test_the_overview_says_its_models_are_not_the_djs_when_nothing_is_plugged_in():
    view = IntroductionView()
    view.refresh_midi_availability([])
    assert not view.overview_hint.isHidden()
    view.refresh_midi_availability(["DDJ-XP2"])
    assert view.overview_hint.isHidden()


def test_the_setup_card_draws_one_next_step_as_the_primary_button():
    view = IntroductionView()
    buttons = (view.setup_check_button, view.setup_controller_button, view.setup_set_button)

    def primary():
        return [button for button in buttons if button.property("primary")]

    view.set_setup_summary("Almost ready", "Plugged in: DDJ-XP2", "todo")
    assert primary() == [view.setup_check_button]
    view.set_setup_summary("All set", "No controller plugged in", "ok", plugged=False)
    assert primary() == [view.setup_controller_button]
    view.set_setup_summary("All set", "Plugged in: DDJ-XP2", "ok")
    assert primary() == [view.setup_set_button]


def test_with_nothing_plugged_in_the_setup_card_asks_for_the_controller(monkeypatch):
    from djmidi.gui import main_window as main_window_mod
    from djmidi.gui.main_window import MainWindow

    monkeypatch.setattr(main_window_mod, "list_input_ports", list)
    window = MainWindow()
    window.update_setup_summary(window.run_startup_check())
    view = window.introduction_view
    if view._setup_card.property("status") == "ok":  # nothing else needs the DJ
        assert view.setup_headline.text() == "Plug in your controller to start"
        assert view.setup_controller_button.property("primary")
    window.close()
