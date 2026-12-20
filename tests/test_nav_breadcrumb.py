"""The "you are here" line above the main tabs (gui/nav_tabs.py)."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel

from djmidi.gui.nav_tabs import NavTabs


def _nav() -> NavTabs:
    nav = NavTabs()
    nav.animate = False
    nav.add_page("intro", QLabel("d"), "Dashboard")
    controller = nav.add_group("Controller")
    nav.add_page("studio", QLabel("s"), "Studio", controller)
    mapping = nav.add_group("Mapping", controller)
    nav.add_page("deck", QLabel("k"), "By Deck", mapping)
    nav.set_page_tooltip("deck", "Grouped by deck.")
    return nav


def test_a_top_level_page_has_no_breadcrumb() -> None:
    nav = _nav()
    nav.setCurrentIndex(nav.page_index("intro"))
    assert nav.breadcrumb()[0] == ["Dashboard"]
    assert nav.crumb.text().strip() == ""


def test_a_nested_page_shows_its_path_and_purpose() -> None:
    nav = _nav()
    nav.setCurrentIndex(nav.page_index("deck"))
    titles, purpose = nav.breadcrumb()
    assert titles == ["Controller", "Mapping", "By Deck"]
    assert purpose == "Grouped by deck."
    assert "Controller › Mapping › By Deck" in nav.crumb.text()
    assert "Grouped by deck." in nav.crumb.text()


def test_the_breadcrumb_follows_the_page_and_hides_again() -> None:
    nav = _nav()
    nav.setCurrentIndex(nav.page_index("studio"))
    assert nav.breadcrumb()[0] == ["Controller", "Studio"]
    nav.setCurrentIndex(nav.page_index("intro"))
    assert nav.crumb.text().strip() == ""


def test_the_purpose_is_escaped() -> None:
    nav = _nav()
    nav.set_page_tooltip("studio", "<b>x</b> & y")
    nav.setCurrentIndex(nav.page_index("studio"))
    assert "&lt;b&gt;" in nav.crumb.text()
