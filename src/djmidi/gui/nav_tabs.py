"""The main window's navigation: three top tabs -- Dashboard, Controller,
Music -- the Controller tab holding Setup, Images, Studio and By… (By
Channel / By Deck / By Controller).

`NavTabs` keeps the flat API the rest of the window used on the former
single tab bar: every page has an index in display order (`page_index`),
and `setCurrentIndex`, `currentIndex`, `count`, `tabText`, `widget`,
`currentWidget` and `currentChanged(int)` work on those page indexes, so
callers address a page without knowing in which nested tab it sits.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QLabel,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui import machine, theme
from djmidi.gui.window_size import keep_tab_titles_whole

CRUMB_SEPARATOR = " \u203a "


@dataclass
class _Page:
    key: str
    widget: QWidget
    title: str
    path: tuple[QTabWidget, ...]  # the tab widgets from the top down to the page
    tab: QWidget | None = None  # what its tab holds: the page on its faceplate (machine.enclose)

    @property
    def held(self) -> QWidget:
        return self.tab if self.tab is not None else self.widget


class NavTabs(QWidget):
    currentChanged = Signal(int)  # page index

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.top = self._tabs()
        self.top.setObjectName("navTop")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        # "You are here": the path of the page shown (Controller > Mapping > By Deck) and what it is for.
        self.crumb = QLabel()
        self.crumb.setObjectName("navCrumb")
        self.crumb.setTextFormat(Qt.TextFormat.RichText)
        self.crumb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.crumb.setMinimumWidth(0)
        layout.addWidget(self.crumb)  # always there, empty on the main pages: the tabs below never jump
        layout.addWidget(self.top)
        theme.signals.themeChanged.connect(self._restyle_crumb)
        self._restyle_crumb()
        self._pages: list[_Page] = []
        self._last = -1
        self._sections: list[str] = []  # per top tab: its colour section (theme.py)
        self.animate = True
        self._fade: QPropertyAnimation | None = None

    def _tabs(self) -> QTabWidget:
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        # No native base: macOS paints a grey gradient band under document-mode
        # tabs, out of place on the light theme (theme.py styles the bar).
        tabs.tabBar().setDrawBase(False)
        keep_tab_titles_whole(tabs)
        tabs.currentChanged.connect(self._on_changed)
        return tabs

    def set_sections(self, sections: list[str]) -> None:
        """One name per top tab, in display order: the selected top tab's
        name goes on the ``section`` property, which colours it."""
        self._sections = list(sections)
        self._apply_section()

    def _apply_section(self) -> None:
        index = self.top.currentIndex()
        section = self._sections[index] if 0 <= index < len(self._sections) else ""
        if self.top.property("section") != section:
            self.top.setProperty("section", section)
            self.top.style().unpolish(self.top)
            self.top.style().polish(self.top)

    def _fade_in(self, widget: QWidget) -> None:
        """A short fade on the page just shown; the effect is removed after
        (an opacity effect makes every repaint offscreen)."""
        if not self.animate or not widget.isVisible():
            return
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", self)
        fade.setDuration(160)
        fade.setStartValue(0.35)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        fade.finished.connect(lambda: widget.setGraphicsEffect(None))
        self._fade = fade
        fade.start()

    def add_group(self, title: str, parent: QTabWidget | None = None) -> QTabWidget:
        """A tab holding its own tabs."""
        group = self._tabs()
        # Each level has its own look (theme.py): main tabs, sub-tabs, pills.
        group.setObjectName("navSub" if parent is None or parent is self.top else "navPills")
        (parent or self.top).addTab(group, title)
        return group

    def add_page(
        self, key: str, widget: QWidget, title: str, parent: QTabWidget | None = None, component: str = ""
    ) -> int:
        holder = parent or self.top
        # a component (the Studio, the Designer) on a faceplate while the DJ shows it as hardware
        tab = machine.enclose(widget, title, component) if component else None
        holder.addTab(tab or widget, title)
        path = []
        tabs: QWidget | None = holder
        while isinstance(tabs, QTabWidget):
            path.insert(0, tabs)
            tabs = tabs.parentWidget()
            while tabs is not None and not isinstance(tabs, QTabWidget) and tabs is not self:
                tabs = tabs.parentWidget()
        self._pages.append(_Page(key, widget, title, tuple(path), tab))
        return len(self._pages) - 1

    def set_page_visible(self, key: str, visible: bool) -> None:
        """Shows or hides a page's tab (simple mode); a group whose pages are
        all hidden hides too. Selecting a hidden page shows it again."""
        page = self._pages[self.page_index(key)]
        holder = page.path[-1]
        holder.setTabVisible(holder.indexOf(page.held), visible)
        for depth in range(len(page.path) - 1, 0, -1):
            group, parent = page.path[depth], page.path[depth - 1]
            any_shown = any(group.isTabVisible(i) for i in range(group.count()))
            parent.setTabVisible(parent.indexOf(group), any_shown)
        for group in page.path[1:]:
            # A group left with one page needs no tab row of its own.
            shown = sum(group.isTabVisible(i) for i in range(group.count()))
            group.tabBar().setVisible(shown > 1)

    def set_page_tooltip(self, key: str, text: str) -> None:
        """What the page is for, in plain words, on its tab."""
        page = self._pages[self.page_index(key)]
        holder = page.path[-1]
        holder.setTabToolTip(holder.indexOf(page.held), text)

    def breadcrumb(self, index: int | None = None) -> tuple[list[str], str]:
        """The titles from the top tab down to a page (the current one by default) and the page's
        purpose (its tab tooltip). A page straight under the top tabs has no sub-tabs: one title."""
        index = self.currentIndex() if index is None else index
        if not 0 <= index < len(self._pages):
            return [], ""
        page = self._pages[index]
        chain: list[QWidget] = [*page.path, page.held]
        titles = [parent.tabText(parent.indexOf(child)) for parent, child in pairwise(chain)]
        holder = page.path[-1]
        return titles, holder.tabToolTip(holder.indexOf(page.held))

    def _update_crumb(self) -> None:
        titles, purpose = self.breadcrumb()
        if len(titles) < 2:
            self.crumb.setText("\u00a0")  # keeps the line's height
            self.crumb.setToolTip("")
            self.crumb.setAccessibleName("")
            return
        from html import escape

        path = escape(CRUMB_SEPARATOR.join(titles))
        text = f"<b>{path}</b>" + (f" \u2014 {escape(purpose)}" if purpose else "")
        self.crumb.setText(text)
        self.crumb.setToolTip(" > ".join(titles) + (f"\n{purpose}" if purpose else ""))
        self.crumb.setAccessibleName(" > ".join(titles))

    def _restyle_crumb(self) -> None:
        c = theme.colors()
        self.crumb.setStyleSheet(
            f"QLabel#navCrumb {{ color: {c['hint_text']}; padding: 2px 8px 4px 8px; }}"
        )

    def is_page_visible(self, key: str) -> bool:
        page = self._pages[self.page_index(key)]
        child: QWidget = page.held
        for tabs in reversed(page.path):
            if not tabs.isTabVisible(tabs.indexOf(child)):
                return False
            child = tabs
        return True

    # -- the flat API ---------------------------------------------------------

    def page_index(self, key: str) -> int:
        return next(index for index, page in enumerate(self._pages) if page.key == key)

    def count(self) -> int:
        return len(self._pages)

    def tabText(self, index: int) -> str:
        return self._pages[index].title

    def widget(self, index: int) -> QWidget:
        return self._pages[index].widget

    def currentWidget(self) -> QWidget:
        return self._pages[self.currentIndex()].widget

    def usesScrollButtons(self) -> bool:
        return self.top.usesScrollButtons()

    def currentIndex(self) -> int:
        widget: QWidget = self.top.currentWidget()
        while isinstance(widget, QTabWidget):
            widget = widget.currentWidget()
        return next((index for index, page in enumerate(self._pages) if page.held is widget), -1)

    def setCurrentIndex(self, index: int) -> None:
        if not 0 <= index < len(self._pages):
            return
        page = self._pages[index]
        if not self.is_page_visible(page.key):
            self.set_page_visible(page.key, True)  # asked for by a button: show it
        child: QWidget = page.held
        for tabs in reversed(page.path):
            tabs.blockSignals(True)
            tabs.setCurrentWidget(child)
            tabs.blockSignals(False)
            child = tabs
        self._on_changed()

    def _on_changed(self, *_args) -> None:
        index = self.currentIndex()
        self._apply_section()
        self._update_crumb()
        if index != self._last:
            first = self._last < 0
            self._last = index
            if not first and index >= 0:
                self._fade_in(self._pages[index].held)
            self.currentChanged.emit(index)


__all__ = ["NavTabs"]
