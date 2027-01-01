"""File → Controller Profile → Verify Profile with the Controller… (issues #364, #451).

Three tabs over one controller library (`atelier.library`):

- **Check**: press what is framed on the photo; pick the categories, say
  which DJ software is running (a controller may send other messages while
  a software drives it), resume only what isn't checked or only what to
  redo. Every verdict is kept (`atelier.captures`).
- **Lights**: the app lights one LED at a time and you say what lit; a
  light show replays them. Answers are LED data (`atelier.led_data`), the
  only way an LED counts as verified (a button's LED often answers another
  note than the button sends).
- **Audit**: every control, documented / verified / mismatch / never tested,
  per software, with its LED; copy or save it.

Thin: the logic is ``gui/profile_check.py`` and ``atelier/``. The dialog
opens no MIDI input: the main window passes ``ensure_listening`` (starts the
Live Monitor, like MIDI Learn) and routes every live event to
:meth:`feed_event` while the dialog is open. LEDs go out through ``sender``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from djmidi import catalog
from djmidi.atelier import captures as captures_mod
from djmidi.atelier import library as library_mod
from djmidi.atelier.features import features_for
from djmidi.atelier.led_data import (
    NOTE_LED,
    LedRecord,
    load_led_data,
    rings,
    save_led_record,
)
from djmidi.atelier.light_atlas import light_candidates
from djmidi.controller_sync import ControllerSyncSet, resolve_output_port
from djmidi.gui.compact import button_flow
from djmidi.gui.control_photo import ASKED, BAD, GOOD, ControlPhoto
from djmidi.gui.geometry import resolve_geometry_label
from djmidi.gui.help_button import help_button
from djmidi.gui.help_texts import PROFILE_CHECK
from djmidi.gui.layout import RIGHT_SUFFIX, is_definitively_right_side
from djmidi.gui.profile_check import (
    ALL,
    MISMATCH,
    NOT_CHECKED,
    ODD,
    OK,
    SKIPPED,
    TO_REDO,
    ProfileCheck,
    check_sections,
    press_from_event,
    report_issue_url,
    report_text,
    software_hint,
    trigger_text,
)
from djmidi.gui.translation import translator
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_tab_titles_whole,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.midi_io import send_midi_message
from djmidi.startup_check import CHECKED_BY_THE_PROJECT
from djmidi.update_check import current_version

_translate = translator("ProfileCheck")
_translate_captures = translator("ControllerCaptures")
_translate_library = translator("ControllerLibrary")
_MARKS = {OK: "✓", MISMATCH: "✗", SKIPPED: "–", ODD: "?"}
LONG_PRESS_MS = 3000
LIGHT_SHOW_STEP_MS = 350
SHOW_CHUNK, SHOW_CHUNK_MS = 4, 3  # lights sent together, then a short pause (a controller can drop a burst)
SHOW_RESEND_MS = 150  # a step of many lights is sent once more after this
# Values tried, one click each, when a light stays dark on its usual value. Real units do this: the CMD LC-1's
# pads light on 0 and go out on 127, its buttons light red on 0 and blue on 1, a palette starts at 1, and many
# controllers take 64 as "half"/dim.
LOOK_VALUES = (0, 1, 64, 2, 5)
SECTION_COLUMNS = 4


def _port_key(port: str) -> str:
    return " ".join(port.split()).casefold()


class ProfileCheckDialog(QDialog):
    # A capture or a light was recorded for this controller: the Atelier and
    # the Controller Emulators re-read its library.
    libraryChanged = Signal(str)

    def __init__(
        self,
        controllers: Sequence[str],
        ports: Sequence[str] = (),
        parent=None,
        ensure_listening: Callable[[], bool] | None = None,
        initial: str | None = None,
        open_url: Callable[[str], object] | None = None,
        reports_dir: str | Path = "",
        output_ports: Sequence[str] = (),
        judge_delay_ms: int = 0,
        sender: Callable[..., None] | None = None,
        open_probe: Callable[[QDialog], int] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Verify a controller profile"))
        self._open_probe = open_probe or (lambda dialog: dialog.exec())
        self._ensure_listening = ensure_listening
        self._open_url = open_url or (lambda url: QDesktopServices.openUrl(QUrl(url)))
        self._reports_dir = str(reports_dir)
        self._judge_delay_ms = judge_delay_ms
        self._sender = sender or send_midi_message
        self.check: ProfileCheck | None = None
        self._pending: list = []
        self._judge_timer = QTimer(self, singleShot=True, timeout=self._judge_pending)

        self.controller_combo = QComboBox()
        self.controller_combo.addItems(list(controllers))
        if initial:
            self.controller_combo.setCurrentText(initial)
        self.controller_combo.currentTextChanged.connect(self._controller_changed)

        self.tabs = QTabWidget()
        self.tabs.addTab(_scrolled(self._build_check_tab(ports)), self.tr("Check"))
        self.tabs.addTab(_scrolled(self._build_lights_tab(output_ports)), self.tr("Lights"))
        self.tabs.addTab(self._build_audit_tab(), self.tr("Audit"))
        self.tabs.currentChanged.connect(lambda index: index == 2 and self.refresh_audit())

        top = QFormLayout()
        top.addRow(self.tr("Controller"), self.controller_combo)
        close_button = QPushButton(self.tr("Close"))
        close_button.clicked.connect(self.reject)
        bottom = QHBoxLayout()
        bottom.addWidget(help_button(self, *PROFILE_CHECK))
        bottom.addStretch(1)
        bottom.addWidget(close_button)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.status)
        layout.addLayout(bottom)
        self._controller_changed(self.controller_combo.currentText())
        self._refresh()
        keep_tab_titles_whole(self.tabs)
        fit_to_screen(self, 760, 720)
        keep_wrapped_text_visible(self)

    # --- building ---------------------------------------------------------------

    def _build_check_tab(self, ports: Sequence[str]) -> QWidget:
        page = QWidget()
        intro = QLabel(
            self.tr(
                "Press what is framed on the photo: the app checks that your controller sends what its "
                "profile says. Skip what your unit doesn't have. Keep your DJ software as you use it: "
                "some controllers answer differently when it drives them."
            )
        )
        intro.setWordWrap(True)
        self.port_combo = QComboBox()
        self.port_combo.addItem(self.tr("Any input"), "")
        for port in ports:
            self.port_combo.addItem(port, port)
        self.software_combo = QComboBox()
        for key, label in captures_mod.SOFTWARE_CHOICES:
            self.software_combo.addItem(_translate_captures(label), key)
        self.scope_combo = QComboBox()
        self.scope_combo.addItem(self.tr("Every control"), ALL)
        self.scope_combo.addItem(self.tr("Only what isn't checked yet"), NOT_CHECKED)
        self.scope_combo.addItem(self.tr("Only mismatches and odd ones"), TO_REDO)
        self.sections_box = QWidget()
        self.sections_box.setToolTip(self.tr("The categories to check: untick the ones to leave out"))
        self._sections_grid = QGridLayout(self.sections_box)
        self._sections_grid.setContentsMargins(0, 0, 0, 0)
        self.section_checks: dict[str, QCheckBox] = {}
        form = QFormLayout()
        form.addRow(self.tr("Listen on"), self.port_combo)
        form.addRow(self.tr("DJ software running"), self.software_combo)
        form.addRow(self.tr("Ask"), self.scope_combo)
        form.addRow(self.tr("Categories"), self.sections_box)

        self.start_button = QPushButton(self.tr("Start"))
        self.start_button.setProperty("primary", True)
        self.start_button.clicked.connect(self.start)
        self.skip_button = QPushButton(self.tr("Skip (not on my unit)"))
        self.skip_button.clicked.connect(self.skip)
        self.back_button = QPushButton(self.tr("Back"))
        self.back_button.clicked.connect(self.back)
        self.odd_button = QPushButton(self.tr("That was odd"))
        self.odd_button.setToolTip(self.tr("Flags the last answer as odd, to look at it again later"))
        self.odd_button.clicked.connect(self.mark_odd)
        step_row = QHBoxLayout()
        for button in (self.start_button, self.skip_button, self.back_button, self.odd_button):
            step_row.addWidget(button)
        step_row.addStretch(1)

        self.prompt = QLabel(self.tr("Click Start, then press the controls one by one."))
        self.prompt.setWordWrap(True)
        self.prompt.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        font = self.prompt.font()
        font.setPointSize(font.pointSize() + 6)
        font.setBold(True)
        self.prompt.setFont(font)
        self.state_label = QLabel("")
        self.state_label.setWordWrap(True)
        self.state_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.photo = ControlPhoto()
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress = QLabel("")
        progress_row = QHBoxLayout()
        progress_row.addWidget(self.progress_bar, 1)
        progress_row.addWidget(self.progress)
        self.results = QListWidget()
        usable_minimum(self.results, 300, 90)

        self.copy_button = QPushButton(self.tr("Copy report"))
        self.copy_button.clicked.connect(self.copy_report)
        self.save_button = QPushButton(self.tr("Save report…"))
        self.save_button.clicked.connect(self.save_report)
        self.submit_button = QPushButton(self.tr("Submit to the project…"))
        self.submit_button.setToolTip(
            self.tr("Opens a pre-filled GitHub issue with the report; nothing is sent until you submit it there")
        )
        self.submit_button.clicked.connect(self.submit_report)
        report_row = QHBoxLayout()
        for button in (self.copy_button, self.save_button, self.submit_button):
            report_row.addWidget(button)
        report_row.addStretch(1)

        layout = QVBoxLayout(page)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addLayout(step_row)
        layout.addWidget(self.prompt)
        layout.addWidget(self.state_label)
        layout.addWidget(self.photo, 2)
        layout.addLayout(progress_row)
        layout.addWidget(self.results, 1)
        layout.addLayout(report_row)
        return page

    def _build_lights_tab(self, output_ports: Sequence[str]) -> QWidget:
        page = QWidget()
        intro = QLabel(
            self.tr(
                "The app lights one LED at a time: say what lit. That is the only way an LED counts as "
                "verified, because a button's light often answers another message than the button sends. "
                "Then play the light show and check that every framed control lights in turn."
            )
        )
        intro.setWordWrap(True)
        self.output_combo = QComboBox()
        self.output_combo.addItems(list(output_ports))
        self.light_section_combo = QComboBox()
        self.light_section_combo.currentIndexChanged.connect(self._reset_lights)
        self.upper_decks_box = QCheckBox(self.tr("Decks 3 and 4 too"))
        self.upper_decks_box.setToolTip(
            self.tr("Decks 3 and 4 usually light the same buttons as decks 1 and 2, once switched to them")
        )
        self.upper_decks_box.toggled.connect(self._reset_lights)
        self.dark_box = QCheckBox(self.tr("Lights marked as none too"))
        self.dark_box.setToolTip(self.tr("Ask again the controls answered Nothing lit, to look for their light"))
        self.dark_box.toggled.connect(self._reset_lights)
        self.unanswered_box = QCheckBox(self.tr("Only the lights without an answer"))
        self.unanswered_box.setToolTip(
            self.tr("Skip the lights already found or marked as none: ask only the ones never answered, and the ones left as not found")
        )
        self.unanswered_box.toggled.connect(self._reset_lights)
        form = QFormLayout()
        form.addRow(self.tr("Send to"), self.output_combo)
        form.addRow(self.tr("Category"), self.light_section_combo)
        # The three filters side by side (wrapping when narrow), and the two tools on one row: less height
        # above the photo, which is what the DJ looks at (2027-01-01).
        form.addRow(self.tr("Ask"), button_flow([self.unanswered_box, self.upper_decks_box, self.dark_box]))
        self.chart_button = QPushButton(self.tr("Colour chart…"))
        self.chart_button.setToolTip(
            self.tr("Light the whole category at once, each light on another value, and name the colours you see")
        )
        self.chart_button.clicked.connect(lambda: self.open_colour_chart())
        self.rings_button = QPushButton(self.tr("Rings of LEDs…"))
        self.rings_button.setToolTip(self.tr("Turn a knob with LEDs around it: the app finds its ring and saves it"))
        self.rings_button.clicked.connect(lambda: self.open_ring_finder())
        self._ring_finder = None
        form.addRow(self.tr("Tools"), button_flow([self.chart_button, self.rings_button]))
        self.light_prompt = QLabel(self.tr("Click Light the next one."))
        self.light_prompt.setWordWrap(True)
        font = self.light_prompt.font()
        font.setPointSize(font.pointSize() + 4)
        font.setBold(True)
        self.light_prompt.setFont(font)
        self.light_photo = ControlPhoto()
        # How far through the lights: a bar that fills, and a cheer at the end.
        self.light_progress = QProgressBar()
        self.light_progress.setTextVisible(True)
        self.light_progress.setFormat("%v / %m")
        self.light_progress.setValue(0)
        self.light_next_button = QPushButton(self.tr("Light the next one"))
        self.light_next_button.clicked.connect(self.light_next)
        self.light_previous_button = QPushButton(self.tr("◀ Previous"))
        self.light_previous_button.setToolTip(self.tr("Go back to the light before and answer it again"))
        self.light_previous_button.clicked.connect(lambda: self.light_previous())
        self.lit_here_button = QPushButton(self.tr("✓ It lit there"))
        self.lit_here_button.setToolTip(self.tr("The framed control lit"))
        self.lit_here_button.clicked.connect(self.lit_here)
        self.nothing_lit_button = QPushButton(self.tr("✗ Nothing lit"))
        self.nothing_lit_button.setToolTip(self.tr("No light came on"))
        self.nothing_lit_button.clicked.connect(self.nothing_lit)
        self.no_light_button = QPushButton(self.tr("No light at all"))
        self.no_light_button.setToolTip(self.tr("Stop trying other values: this control has no light"))
        self.no_light_button.clicked.connect(self.no_light)
        self.no_light_button.hide()
        self.unfound_button = QPushButton(self.tr("It has a light, not found"))
        self.unfound_button.setToolTip(
            self.tr("This control has a light but none of the values lit it: keep it to look for again later")
        )
        self.unfound_button.clicked.connect(self.unfound)
        self.unfound_button.hide()
        self.display_button = QPushButton(self.tr("It shows on the DJ software"))
        self.display_button.setToolTip(
            self.tr("No light on the controller: what it does shows on the DJ software's screen (Serato) instead")
        )
        self.display_button.clicked.connect(self.shows_on_software)
        self.lit_other_combo = QComboBox()
        self.lit_other_combo.setToolTip(self.tr("The control that lit instead"))
        self.lit_other_button = QPushButton(self.tr("Another one lit"))
        self.lit_other_button.clicked.connect(self.lit_other)
        self.probe_light_button = QPushButton(self.tr("Colours or other channel…"))
        self.probe_light_button.setToolTip(
            self.tr("Try every value on this light to name its colours, or every channel when nothing lit")
        )
        self.probe_light_button.clicked.connect(lambda: self.probe_light())
        answer_row = button_flow([  # eight answers: they wrap instead of widening the window
            self.light_previous_button, self.light_next_button, self.lit_here_button, self.nothing_lit_button,
            self.no_light_button, self.unfound_button, self.display_button, self.probe_light_button,
        ])
        other_row = QHBoxLayout()
        other_row.addWidget(self.lit_other_combo, 1)
        other_row.addWidget(self.lit_other_button)
        self.show_button = QPushButton(self.tr("▶ Play the light show"))
        self.show_button.setToolTip(self.tr("Lights every LED of the category in turn"))
        self.show_button.clicked.connect(self.play_light_show)
        self.show_yes_button = QPushButton(self.tr("Each one lit"))
        self.show_yes_button.clicked.connect(lambda: self._light_show_answer(True))
        self.show_no_button = QPushButton(self.tr("Some didn't"))
        self.show_no_button.clicked.connect(lambda: self._light_show_answer(False))
        show_row = QHBoxLayout()
        for button in (self.show_button, self.show_yes_button, self.show_no_button):
            show_row.addWidget(button)
        show_row.addStretch(1)
        self._light_features: list = []
        self._light_index = -1
        self._lights_done = False  # every light asked once: Previous goes back to the last one
        self._looked: list[int] = []  # values already tried on the light asked, after its own one
        # (on, off) found on this unit per category: tried first on the next lights of that category
        # (the CMD LC-1's buttons all light on 0; one found, the others light at the first try).
        self._learned: dict[str, tuple[int, int]] = {}
        self._first: tuple[int, int] | None = None
        self._show_timer = QTimer(self, timeout=self._light_show_step)
        self._show_index = -1
        self._show_steps: list[list[ShowLight]] = []

        layout = QVBoxLayout(page)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(self.light_prompt)
        layout.addWidget(self.light_progress)
        layout.addWidget(self.light_photo, 1)
        layout.addWidget(answer_row)
        layout.addLayout(other_row)
        layout.addLayout(show_row)
        return page

    def _build_audit_tab(self) -> QWidget:
        page = QWidget()
        self.audit_summary = QLabel("")
        self.audit_summary.setWordWrap(True)
        self.audit_summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # Status and Light are set by hand too (2026-12-28): a light check that took a pad for dark, a verdict to
        # correct. Each is a combo box in its cell.
        self.audit_table = QTableWidget(0, 6)
        self.audit_table.setHorizontalHeaderLabels(
            [
                self.tr("Control"),
                self.tr("Category"),
                self.tr("Status"),
                self.tr("Light"),
                self.tr("LEDs verified"),
                self.tr("Captured with"),
            ]
        )
        header = self.audit_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.audit_hint = QLabel(
            self.tr(
                "Correct a line by hand: choose its Status or whether it has a Light. A control set to No light "
                "is never lit by the app; set it back to Has a light when it does light."
            )
        )
        self.audit_hint.setWordWrap(True)
        self.audit_table.verticalHeader().setVisible(False)
        self.audit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        usable_minimum(self.audit_table, 300, 120)
        copy_button = QPushButton(self.tr("Copy audit"))
        copy_button.clicked.connect(self.copy_audit)
        save_button = QPushButton(self.tr("Save audit…"))
        save_button.clicked.connect(self.save_audit)
        row = QHBoxLayout()
        row.addWidget(copy_button)
        row.addWidget(save_button)
        row.addStretch(1)
        layout = QVBoxLayout(page)
        layout.addWidget(self.audit_summary)
        layout.addWidget(self.audit_hint)
        layout.addWidget(self.audit_table, 1)
        layout.addLayout(row)
        return page

    # --- controller and categories ---------------------------------------------------

    @property
    def controller(self) -> str:
        return self.controller_combo.currentText()

    def _controller_changed(self, controller: str) -> None:
        if controller not in catalog.CONTROLLER_NAMES:
            return
        for box in self.section_checks.values():
            self._sections_grid.removeWidget(box)
            box.deleteLater()
        self.section_checks = {}
        self.light_section_combo.blockSignals(True)
        self.light_section_combo.clear()
        self.light_section_combo.addItem(self.tr("All categories"), "")
        for index, section in enumerate(check_sections(controller)):
            box = QCheckBox(section)
            box.setChecked(True)
            self._sections_grid.addWidget(box, index // SECTION_COLUMNS, index % SECTION_COLUMNS)
            self.section_checks[section] = box
            self.light_section_combo.addItem(section, section)
        self.light_section_combo.blockSignals(False)
        port = controller_output(controller, self._output_ports())
        if port:
            self.output_combo.setCurrentText(port)  # the controller's own output, not the first port listed
        self.photo.set_controller(controller)
        self.light_photo.set_controller(controller)
        self.photo.clear()
        self.lit_other_combo.clear()
        for feature in features_for(controller):
            self.lit_other_combo.addItem(feature.label, feature.id)
        self._reset_lights()

    def selected_sections(self) -> set[str]:
        return {section for section, box in self.section_checks.items() if box.isChecked()}

    @property
    def software(self) -> str:
        return self.software_combo.currentData() or captures_mod.NO_SOFTWARE

    # --- the check ------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self.check is not None and not self.check.done

    def start(self) -> bool:
        if self._ensure_listening is not None and not self._ensure_listening():
            self.status.setText(self.tr("No MIDI input is open: connect a controller, or pick one in Live Monitor."))
            return False
        controller = self.controller
        if controller not in catalog.CONTROLLER_NAMES:
            return False
        only = None
        scope = self.scope_combo.currentData()
        if scope != ALL:
            checked = captures_mod.checked_items(captures_mod.load_captures(controller), self.software)
            if scope == NOT_CHECKED:
                only = {key for key in _all_keys(controller) if key not in checked}
            else:
                only = {key for key, status in checked.items() if status in (MISMATCH, ODD)}
        self.check = ProfileCheck.start(controller, self.selected_sections(), only, self.software)
        self._pending = []
        hint = software_hint(controller, self.software, _translate)
        self.status.setText(hint if self.check.items else self.tr("Nothing to ask: every control here is done."))
        self._refresh()
        return True

    def feed_event(self, event) -> bool:
        """Every live event while the dialog is open; True when the check
        consumed it (a press from the chosen input)."""
        if self._ring_finder is not None and self._ring_finder.feed_event(event):
            return True
        if not self.running:
            return False
        wanted = self.port_combo.currentData()
        if wanted and _port_key(wanted) != _port_key(event.port):
            return False
        trigger = press_from_event(event)
        if trigger is None:
            return False
        self._show_state(trigger)
        if self.check.ignores(trigger):
            return True  # a held SHIFT: wait for the control itself
        self._pending.append(trigger)
        if self._judge_delay_ms <= 0:
            self._judge_pending()
        else:
            # Counted from the last press: both clicks of a double press
            # belong to the same attempt.
            item = self.check.current
            self._judge_timer.start(LONG_PRESS_MS if item is not None and item.long_press else self._judge_delay_ms)
        return True

    def judge_now(self) -> None:
        """Judges the presses of the current attempt without waiting."""
        self._judge_timer.stop()
        self._judge_pending()

    def _judge_pending(self) -> None:
        presses, self._pending = self._pending, []
        if self.check is None:
            return
        item = self.check.current
        result = self.check.judge(presses)
        if result is None or item is None:
            return
        self._save_verdict(item, result.status, result.got, presses)
        if result.status == MISMATCH:
            self.photo.recolour(BAD)
            self.status.setText(result.detail(_translate))
        else:
            self.photo.recolour(GOOD)
            self.status.setText(self.tr("✓ Well done: {trigger}").format(trigger=trigger_text(result.got)))
        if self._judge_delay_ms:
            QTimer.singleShot(350, self._refresh)  # let the green / red frame show a moment
        else:
            self._refresh()

    def _save_verdict(self, item, status: str, got, presses) -> None:
        feature = _feature_for(self.controller, got)
        captures_mod.record_capture(
            self.controller,
            captures_mod.CaptureRecord(
                item=item.key,
                status=status,
                got=got,
                presses=tuple(presses),
                software=self.software,
                day=captures_mod.today(),
                deck=feature.deck if feature else None,
                bank=(feature.bank or "") if feature else "",
            ),
        )
        self.libraryChanged.emit(self.controller)

    def _show_state(self, trigger) -> None:
        feature = _feature_for(self.controller, trigger)
        if feature is None:
            self.state_label.setText(self.tr("Heard {trigger} (not in the profile)").format(trigger=trigger_text(trigger)))
            return
        parts = [self.tr("Deck {deck}").format(deck=feature.deck)] if feature.deck else []
        if feature.bank:
            parts.append(feature.bank)
        parts.append(feature.name)
        self.state_label.setText(self.tr("Heard: {what}").format(what=" · ".join(parts)))

    def skip(self) -> None:
        if self.running:
            item = self.check.current
            self.check.skip()
            self._save_verdict(item, SKIPPED, None, ())
            self._refresh()

    def back(self) -> None:
        if self.check is not None:
            self.check.back()
            self._refresh()

    def mark_odd(self) -> None:
        if self.check is None or not self.check.mark_odd():
            return
        index = self.check.index - 1
        result = self.check.results[index]
        self._save_verdict(self.check.items[index], ODD, result.got, (result.got,) if result.got else ())
        self.status.setText(self.tr("Flagged as odd: it will be asked again with Only mismatches and odd ones."))
        self._refresh()

    def _refresh(self) -> None:
        check = self.check
        self.skip_button.setEnabled(self.running)
        self.back_button.setEnabled(check is not None and check.index > 0)
        self.odd_button.setEnabled(check is not None and check.index > 0)
        has_results = check is not None and bool(check.results)
        for button in (self.copy_button, self.save_button, self.submit_button):
            button.setEnabled(has_results)
        self.start_button.setText(self.tr("Restart") if check is not None else self.tr("Start"))
        # Before the check, Start is the one thing to press: drawn as the primary button.
        if bool(self.start_button.property("primary")) != (check is None):
            self.start_button.setProperty("primary", check is None)
            self.start_button.style().unpolish(self.start_button)
            self.start_button.style().polish(self.start_button)
        self.results.clear()
        if check is None:
            self.progress.setText("")
            self.progress_bar.setValue(0)
            return
        for index, result in sorted(check.results.items()):
            item = check.items[index]
            detail = result.detail(_translate)
            self.results.addItem(f"{_MARKS[result.status]} {item.title}" + (f" — {detail}" if detail else ""))
        self.results.scrollToBottom()
        counts = check.counts()
        self.progress_bar.setMaximum(max(1, len(check.items)))
        self.progress_bar.setValue(len(check.results))
        self.progress.setText(
            self.tr("{done}/{total} · {ok} ok · {bad} mismatch").format(
                done=len(check.results), total=len(check.items), ok=counts[OK], bad=counts[MISMATCH]
            )
        )
        current = check.current
        if current is not None:
            self.prompt.setText(current.prompt(_translate) + f"  ({current.section})")
            if not self.photo.frame(current.names, ASKED):
                self.state_label.setText(self.tr("This one isn't marked on the photo: find it by its name."))
        else:
            self.photo.clear()
            if counts[MISMATCH] or counts[ODD]:
                self.prompt.setText(self.tr("Done! A few answers differ from the profile: see the list and the Audit tab."))
            else:
                self.prompt.setText(self.tr("Done, everything matches. Bravo!"))
            if self.controller not in CHECKED_BY_THE_PROJECT:
                # nobody on the project has this unit: this report is what makes its profile right
                self.prompt.setText(
                    self.prompt.text()
                    + " "
                    + self.tr("Nobody on the project has this controller: click Submit to the project… to send this report.")
                )
                self.submit_button.setDefault(True)

    # --- lights -------------------------------------------------------------------

    def _reset_lights(self) -> None:
        self._light_off()
        section = self.light_section_combo.currentData() or ""
        controller = self.controller
        features = features_for(controller) if controller in catalog.CONTROLLER_NAMES else ()
        if self.dark_box.isChecked():
            features = with_dark_lights(controller, features)
        self._light_features = light_candidates(
            [feature for feature in features if not section or feature.section == section],
            upper_decks=self.upper_decks_box.isChecked(),
        )
        if self.unanswered_box.isChecked() and controller in catalog.CONTROLLER_NAMES:
            answered = {key for key, record in load_led_data(controller).items() if not record.unfound}
            self._light_features = [feature for feature in self._light_features if feature.id not in answered]
        self._light_index = -1
        self._lights_done = False
        self._learned = learned_values(controller, features)
        self.light_progress.setMaximum(max(1, len(self._light_features)))
        self.light_progress.setValue(0)
        self._show_timer.stop()
        self._update_light_buttons(asking=False)
        self.light_prompt.setText(
            self.tr("{count} lights to check. Click Light the next one.").format(count=len(self._light_features))
        )

    def _update_light_buttons(self, asking: bool) -> None:
        for widget in (
            self.lit_here_button,
            self.nothing_lit_button,
            self.display_button,
            self.lit_other_button,
            self.lit_other_combo,
            self.probe_light_button,
        ):
            widget.setEnabled(asking)
        self.no_light_button.setVisible(asking and bool(self._looked))
        self.unfound_button.setVisible(asking and bool(self._looked))
        self.light_next_button.setEnabled(bool(self._light_features))
        self.light_previous_button.setEnabled(self._light_index > 0 or (self._light_index < 0 and self._lights_done))
        self.show_button.setEnabled(bool(self._light_features))
        self.chart_button.setEnabled(len(self.chart_features()) > 1)
        self.show_yes_button.setEnabled(False)
        self.show_no_button.setEnabled(False)

    def _send(self, channel: int, note: int, value: int, event_type: str = "Note On") -> bool:
        port = self.output_combo.currentText().strip()
        if not port:
            self.status.setText(self.tr("Pick the controller's output port first."))
            return False
        try:
            self._sender(
                output_port_name=port, event_type=event_type, channel_1_based=channel, data1=note, data2=value
            )
        except Exception as exc:  # noqa: BLE001 - a light must never crash the dialog
            self.status.setText(self.tr("Could not send: {error}").format(error=exc))
            return False
        return True

    def _light_off(self) -> None:
        if 0 <= self._light_index < len(self._light_features):
            led = self._light_features[self._light_index].led
            self._send(led.channel, led.note, self._values()[1])

    def _values(self) -> tuple[int, int]:
        """(on, off) of the light asked: its own, or the value tried last, going out on its own on value
        (which showed nothing from dark)."""
        on_value, off_value = self._start()
        if self._looked:
            return self._looked[-1], on_value
        return on_value, off_value

    def _start(self) -> tuple[int, int]:
        """The first (on, off) tried, fixed when the light is asked: what this category answered on this
        unit, else the light's own."""
        feature = self._light_features[self._light_index]
        if self._first is None:
            self._first = self._learned.get(feature.section, (feature.led.on_value, feature.led.off_value))
        return self._first

    def _next_look_value(self) -> int | None:
        first = self._start()[0]
        candidates = (self._light_features[self._light_index].led.on_value, *LOOK_VALUES)
        return next((v for v in candidates if v != first and v not in self._looked), None)

    def light_previous(self) -> bool:
        """Back to the light before the one asked (or to the last one once all were asked), lit again."""
        if self._light_index > 0:
            target = self._light_index - 1
        elif self._light_index < 0 and self._lights_done and self._light_features:
            target = len(self._light_features) - 1
        else:
            return False
        self._light_off()
        # light_next puts out the light at index (already dark: with its own values) and asks the next one.
        self._light_index, self._first, self._looked = target - 1, None, []
        return self.light_next()

    def light_next(self) -> bool:
        self._light_off()
        if self._light_index + 1 >= len(self._light_features):
            self._lights_done = True
            self._light_index = -1
            self.light_photo.clear()
            self.light_progress.setValue(self.light_progress.maximum())
            lit, dark = self.light_tally()
            self.light_prompt.setText(
                self.tr("🎉 Done! {lit} light(s) found, {dark} with no light. Play the light show to see them all.").format(
                    lit=lit, dark=dark
                )
            )
            self._update_light_buttons(asking=False)
            return False
        self._light_index += 1
        self._looked = []
        self._first = None
        feature = self._light_features[self._light_index]
        if not self._send(feature.led.channel, feature.led.note, self._start()[0]):
            self._light_index -= 1
            return False
        framed = self.light_photo.frame(photo_names(feature, self.software), ASKED)
        self.light_progress.setMaximum(max(1, len(self._light_features)))
        self.light_progress.setValue(self._light_index)
        question = (
            self.tr("{done}/{total} · Is the framed control lit: {name}?")
            if framed
            else self.tr("{done}/{total} · Is {name} lit? (not marked on the photo: find it by its name)")
        )
        self.light_prompt.setText(
            question.format(done=self._light_index + 1, total=len(self._light_features), name=feature.label)
        )
        if feature.section in self._learned:
            self.status.setText(
                self.tr("Value {value} sent first: the other {section} lights answered it.").format(
                    value=self._start()[0], section=feature.section
                )
            )
        self._update_light_buttons(asking=True)
        index = self.lit_other_combo.findData(feature.id)
        if index >= 0:
            self.lit_other_combo.setCurrentIndex(index)
        return True

    def light_tally(self) -> tuple[int, int]:
        """(lights seen lit, lights saved as none) among the lights of this check."""
        saved = load_led_data(self.controller) if self.controller in catalog.CONTROLLER_NAMES else {}
        ids = {feature.id for feature in self._light_features}
        records = [record for key, record in saved.items() if key in ids]
        dark = sum(1 for record in records if record.dark)
        unfound = sum(1 for record in records if record.unfound)
        return len(records) - dark - unfound, dark

    def _record_light(self, feature_id: str) -> None:
        sent = self._light_features[self._light_index].led
        on_value, off_value = self._values()
        if self._looked or self._light_features[self._light_index].section in self._learned:
            self._learned[self._light_features[self._light_index].section] = (on_value, off_value)
        source = f"light check {captures_mod.today()}"
        save_led_record(self.controller, LedRecord(feature_id, sent.channel, sent.note, on_value, off_value, source=source))
        self.libraryChanged.emit(self.controller)

    def lit_here(self) -> None:
        if self._light_index >= 0:
            self._record_light(self._light_features[self._light_index].id)
            self.light_photo.recolour(GOOD)
            self.status.setText(self.tr("✓ Light recorded."))
            self.light_next()

    def lit_other(self) -> None:
        if self._light_index >= 0 and self.lit_other_combo.currentData():
            self._record_light(self.lit_other_combo.currentData())
            self.status.setText(
                self.tr("Recorded: this light belongs to {name}.").format(name=self.lit_other_combo.currentText())
            )
            self.light_next()

    def probe_light(self) -> bool:
        """The LED probe on the light asked: its colours (every value) or the channel it answers on."""
        if not 0 <= self._light_index < len(self._light_features):
            return False
        from djmidi.gui.led_probe_dialog import LedProbeDialog

        feature = self._light_features[self._light_index]
        port = self.output_combo.currentText().strip()
        probe = LedProbeDialog(feature, [port] if port else [], sender=self._sender, parent=self)
        if self._looked:
            probe.on_spin.setValue(self._values()[0])
            probe.off_spin.setValue(self._values()[1])
        accepted = self._open_probe(probe) == QDialog.DialogCode.Accepted
        if accepted:
            save_led_record(self.controller, probe.record())
            self.libraryChanged.emit(self.controller)
            self.light_photo.recolour(GOOD)
            self.status.setText(self.tr("✓ Light recorded, with {count} colours.").format(count=len(probe.colours())))
        probe.deleteLater()
        if accepted:
            self.light_next()
        return accepted

    def chart_features(self, controller: str | None = None) -> list:
        """The lights of the colour chart: the category picked in the Lights tab, else the biggest one
        (the pad grid). Lights answered Nothing lit come too: the chart is where hidden lights show."""
        controller = controller or self.controller
        if controller not in catalog.CONTROLLER_NAMES:
            return []
        section = (self.light_section_combo.currentData() or "") if controller == self.controller else ""
        lights = light_candidates(
            [f for f in with_dark_lights(controller, features_for(controller)) if not section or f.section == section]
        )
        by_section: dict[str, list] = {}
        for feature in lights:
            by_section.setdefault(feature.section, []).append(feature)
        return max(by_section.values(), key=len, default=[])

    def _output_ports(self) -> list[str]:
        return [self.output_combo.itemText(i) for i in range(self.output_combo.count())]

    def show_lights(self) -> None:
        """The Lights tab in front (Tests → Name a Controller's Colours)."""
        self.tabs.setCurrentIndex(1)

    def open_colour_chart(self) -> bool:
        from djmidi.gui.colour_chart_dialog import ColourChartDialog

        features = self.chart_features()
        if len(features) < 2:
            return False
        self._light_off()
        self._light_index = -1
        self._show_timer.stop()
        self._update_light_buttons(asking=False)
        ports = self._output_ports()
        chart = ColourChartDialog(
            self.controller, features, ports, sender=self._sender, parent=self,
            controllers=[self.controller_combo.itemText(i) for i in range(self.controller_combo.count())],
            features_of=self.chart_features,
            columns_of=lambda name: catalog.get_definition(name).pad_columns or 4,
            port_of=lambda name: controller_output(name, ports),
        )
        chart.show_page(0)
        accepted = self._open_probe(chart) == QDialog.DialogCode.Accepted
        if accepted:
            if chart.controller != self.controller:
                self.controller_combo.setCurrentText(chart.controller)  # the light show is about that one now
            self.libraryChanged.emit(chart.controller)
            self.status.setText(
                self.tr("✓ {count} colours saved for {lights} lights. Play the light show to see them.").format(
                    count=len(chart.colours()), lights=len(chart.features)
                )
            )
        chart.deleteLater()
        return accepted

    def open_ring_finder(self) -> bool:
        """Rings of LEDs…: turn a knob, watch one LED go round, save the ring (and the knobs next to it)."""
        from djmidi.gui.ring_finder_dialog import RingFinderDialog

        self._light_off()
        self._light_index = -1
        self._show_timer.stop()
        self._update_light_buttons(asking=False)
        ports = self._output_ports()
        finder = RingFinderDialog(
            ports, sender=self._sender, port=self.output_combo.currentText() or None, parent=self
        )
        self._ring_finder = finder
        try:
            accepted = self._open_probe(finder) == QDialog.DialogCode.Accepted
        finally:
            self._ring_finder = None
        if accepted:
            records = finder.records()
            for record in records:
                save_led_record(self.controller, record)
            self.libraryChanged.emit(self.controller)
            self.status.setText(
                self.tr("✓ {count} rings of LEDs saved. Play the light show to see them go round.").format(
                    count=len(records)
                )
            )
        finder.deleteLater()
        return accepted

    def nothing_lit(self) -> None:
        """Nothing lit: the app first tries a few other values (LOOK_VALUES), one click each, because many
        lights stay dark on 127 and answer 0 or 1. Once all tried, saved as "no light"."""
        if self._light_index < 0:
            return
        value = self._next_look_value()
        if value is None:
            self.no_light()
            return
        feature = self._light_features[self._light_index]
        tried = self._values()[0]
        self._looked.append(value)
        if not self._send(feature.led.channel, feature.led.note, value):
            self._looked.pop()
            return
        self.light_photo.frame(photo_names(feature, self.software), ASKED)
        self.light_prompt.setText(
            self.tr("Nothing on value {tried}. Now value {value} sent: is {name} lit?").format(
                tried=tried, value=value, name=feature.label
            )
        )
        left = sum(1 for v in LOOK_VALUES if v != feature.led.on_value and v not in self._looked)
        self.status.setText(
            self.tr("Many lights stay dark on 127 and answer 0 or 1. {count} more values to try, one click each.")
            .format(count=left)
        )
        self._update_light_buttons(asking=True)

    def no_light(self) -> None:
        """No light: saved as "no light", so the light show and the next checks leave it out."""
        if self._light_index >= 0:
            feature = self._light_features[self._light_index]
            led = feature.led
            save_led_record(
                self.controller,
                LedRecord(
                    feature.id, led.channel, led.note, led.on_value, led.off_value,
                    source=f"light check {captures_mod.today()}", dark=True,
                ),
            )
            self.libraryChanged.emit(self.controller)
            self.light_photo.recolour(BAD)
            self.status.setText(
                self.tr("Saved: {name} has no light. The light show leaves it out.").format(name=feature.label)
            )
            self.light_next()

    def shows_on_software(self) -> None:
        """No light on the unit, its effect shows on the DJ software's screen: saved as no light (never lit, left out
        of the light show), noted as a display."""
        if self._light_index >= 0:
            feature = self._light_features[self._light_index]
            led = feature.led
            save_led_record(
                self.controller,
                LedRecord(
                    feature.id, led.channel, led.note, led.on_value, led.off_value,
                    source=f"light check {captures_mod.today()}", dark=True, display=True,
                ),
            )
            self.libraryChanged.emit(self.controller)
            self.light_photo.recolour(BAD)
            self.status.setText(
                self.tr("Saved: {name} shows on the DJ software, it has no light.").format(name=feature.label)
            )
            self.light_next()

    def unfound(self) -> None:
        """It has a light, not found: saved as such, so the next check asks it again (and the light show and
        the audit never count it as verified, or as having none)."""
        if self._light_index >= 0:
            feature = self._light_features[self._light_index]
            led = feature.led
            save_led_record(
                self.controller,
                LedRecord(
                    feature.id, led.channel, led.note, led.on_value, led.off_value,
                    source=f"light check {captures_mod.today()}", unfound=True,
                ),
            )
            self.libraryChanged.emit(self.controller)
            self.light_photo.recolour(BAD)
            self.status.setText(
                self.tr("Saved: {name} has a light that wasn't found. It will be asked again.").format(name=feature.label)
            )
            self.light_next()

    def play_light_show(self) -> None:
        self._light_off()
        self._light_index = -1
        self._update_light_buttons(asking=False)
        self._show_index = -1
        self._show_steps = self._light_show_steps()
        coloured = any(len(step) > 1 for step in self._show_steps)
        self.light_prompt.setText(
            self.tr("Watch the controller: each framed control lights in turn, then all of them in each colour named.")
            if coloured
            else self.tr("Watch the controller: each framed control should light in turn.")
        )
        self._show_timer.start(LIGHT_SHOW_STEP_MS)

    def _light_show_steps(self) -> list[list[ShowLight]]:
        """Steps of lights lit together: each light alone, then, when colours were named (as saved now),
        every light that has a colour in that colour at once, each colour once; then the rings of LEDs
        recorded, one LED going round all of them."""
        current = {feature.id: feature for feature in features_for(self.controller)}
        lights = []
        unfound = {key for key, record in load_led_data(self.controller).items() if record.unfound} \
            if self.controller in catalog.CONTROLLER_NAMES else set()
        for asked in self._light_features:
            feature = current.get(asked.id, asked)
            if feature.led is not None and feature.id not in unfound:  # None: checked dark since the list was made
                lights.append(feature)
        steps: list[list[ShowLight]] = [[ShowLight.of(feature, feature.led.on_value, self.software)] for feature in lights]
        names: list[str] = []
        for feature in lights:
            for _value, name in feature.led.colours:
                if name not in names:
                    names.append(name)
        for name in names:
            together = []
            for feature in lights:
                value = next((v for v, n in feature.led.colours if n == name), None)
                if value is not None:
                    together.append(ShowLight.of(feature, value, self.software))
            steps.append(together)
        section = self.light_section_combo.currentData() or ""
        recorded = rings(self.controller) if self.controller in catalog.CONTROLLER_NAMES else []
        if recorded and not section:
            longest = max(ring.positions for ring in recorded)
            for position in range(1, longest + 1):
                steps.append([ShowLight.ring(ring, min(position, ring.positions)) for ring in recorded])
        return steps

    def _light_show_step(self) -> None:
        steps = self._show_steps
        if 0 <= self._show_index < len(steps):
            following = {light.key for light in steps[self._show_index + 1]} if self._show_index + 1 < len(steps) else set()
            for light in steps[self._show_index]:
                if light.key not in following:  # still lit in the next step: no need to switch it off
                    self._send(light.channel, light.number, light.off, light.event_type)
        self._show_index += 1
        if self._show_index >= len(steps):
            self._show_timer.stop()
            self.light_photo.clear()
            self.light_prompt.setText(self.tr("Did each framed control light in turn?"))
            self.show_yes_button.setEnabled(True)
            self.show_no_button.setEnabled(True)
            return
        step = steps[self._show_index]
        self.light_photo.frame(tuple(light.name for light in step if light.name), ASKED)
        if len(step) == 1:
            if not self._send(step[0].channel, step[0].number, step[0].value, step[0].event_type):
                self._show_timer.stop()
            return
        # Many lights at once: a controller can drop a message in a burst (seen on a CMD LC-1 pad), so
        # they go out in small paced chunks, and the whole step once more a little later.
        index = self._show_index
        self._send_paced(step)
        QTimer.singleShot(SHOW_RESEND_MS, lambda: self._show_index == index and self._send_paced(step))

    def _send_paced(self, lights: list[ShowLight], start: int = 0) -> None:
        chunk = lights[start : start + SHOW_CHUNK]
        for light in chunk:
            if not self._send(light.channel, light.number, light.value, light.event_type):
                self._show_timer.stop()
                return
        if start + SHOW_CHUNK < len(lights):
            QTimer.singleShot(SHOW_CHUNK_MS, lambda: self._send_paced(lights, start + SHOW_CHUNK))

    def _light_show_answer(self, every_one: bool) -> None:
        self.show_yes_button.setEnabled(False)
        self.show_no_button.setEnabled(False)
        self.light_prompt.setText(
            self.tr("Bravo, the lights are right!")
            if every_one
            else self.tr("Check the wrong ones one by one with Light the next one.")
        )

    # --- audit ------------------------------------------------------------------

    def refresh_audit(self) -> list:
        controller = self.controller
        if controller not in catalog.CONTROLLER_NAMES:
            return []
        rows = library_mod.audit_controls(controller)
        counts = library_mod.audit_counts(rows)
        self.audit_summary.setText(
            self.tr(
                "{total} controls · {verified} verified · {mismatch} to look at · {untested} never tested · "
                "{leds} with a verified LED"
            ).format(
                total=counts["total"],
                verified=counts[library_mod.VERIFIED],
                mismatch=counts[library_mod.MISMATCH] + counts[library_mod.ODD],
                untested=counts[library_mod.UNTESTED],
                leds=counts["led-verified"],
            )
            + (
                self.tr(" · {count} rings of LEDs").format(count=len(rings(controller)))
                if rings(controller)
                else ""
            )
        )
        softwares = dict(captures_mod.SOFTWARE_CHOICES)
        colours = {library_mod.VERIFIED: GOOD, library_mod.MISMATCH: BAD, library_mod.ODD: ASKED}
        self.audit_table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            status = _translate_library(library_mod.STATUS_LABELS[row.status])
            if row.got is not None:
                status += f" ({trigger_text(row.got)})"
            captured = ", ".join(
                f"{_translate_captures(softwares.get(software, software))}: "
                f"{_translate_library(library_mod.STATUS_LABELS[verdict])}"
                for software, verdict in row.per_software
            )
            light = f"{row.leds_verified}/{row.leds}" if row.leds else self.tr("none (checked)") if row.dark else "–"
            values = (row.title, row.section, status, _translate_library(library_mod.LIGHT_LABELS[row.light]), light, captured)
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 2 and row.status in colours:
                    cell.setForeground(QColor(colours[row.status]))
                self.audit_table.setItem(index, column, cell)
            self.audit_table.setCellWidget(index, 2, self._status_box(row, status))
            self.audit_table.setCellWidget(index, 3, self._light_box(row))
        return rows

    def _status_box(self, row, shown: str) -> QComboBox:
        """The row's status, set by hand: saved for the DJ software chosen on the Check tab."""
        box = QComboBox()
        for status in library_mod.HAND_STATUSES:
            box.addItem(_translate_library(library_mod.STATUS_LABELS[status]), status)
        if row.status not in library_mod.HAND_STATUSES:  # control verified on another deck, kept as it is
            box.insertItem(0, shown, row.status)
        else:
            box.setItemText(box.findData(row.status), shown)
        box.setCurrentIndex(box.findData(row.status))
        box.setToolTip(self.tr("Set by hand, for {software}").format(software=self.software_combo.currentText()))
        box.currentIndexChanged.connect(lambda _index, item=row.item, box=box: self.set_status_by_hand(item, box.currentData()))
        return box

    def _light_box(self, row) -> QComboBox:
        box = QComboBox()
        for state in library_mod.LIGHT_STATES:
            box.addItem(_translate_library(library_mod.LIGHT_LABELS[state]), state)
        box.setCurrentIndex(box.findData(row.light))
        box.setToolTip(self.tr("Does this control have a light? Set it by hand."))
        box.currentIndexChanged.connect(lambda _index, item=row.item, box=box: self.set_light_by_hand(item, box.currentData()))
        return box

    def set_status_by_hand(self, item: str, status: str) -> None:
        if status not in library_mod.HAND_STATUSES:
            return
        library_mod.set_status_by_hand(self.controller, item, status, self.software)
        self.status.setText(self.tr("Status set by hand."))
        self.libraryChanged.emit(self.controller)
        QTimer.singleShot(0, self.refresh_audit)

    def set_light_by_hand(self, item: str, state: str) -> None:
        library_mod.set_light_by_hand(self.controller, item, state)
        self.status.setText(self.tr("Light set by hand."))
        self.libraryChanged.emit(self.controller)
        QTimer.singleShot(0, self.refresh_audit)

    def audit(self) -> str:
        if self.controller not in catalog.CONTROLLER_NAMES:
            return ""
        return library_mod.audit_text(self.controller, app_version=current_version())

    def copy_audit(self) -> None:
        QGuiApplication.clipboard().setText(self.audit())
        self.status.setText(self.tr("Audit copied to the clipboard."))

    def save_audit(self, path: str | None = None) -> None:
        if path is None:
            name = f"controller-audit-{self.controller}.md"
            path, _ = QFileDialog.getSaveFileName(
                self, self.tr("Save audit"), str(Path(self._reports_dir) / name), self.tr("Markdown (*.md)")
            )
        if path:
            Path(path).write_text(self.audit() + "\n", encoding="utf-8")
            self.status.setText(self.tr("Audit saved to {path}").format(path=path))

    # --- the report -------------------------------------------------------------

    def report(self) -> str:
        if self.check is None:
            return ""
        return report_text(
            self.check,
            current_version(),
            self.port_combo.currentData() or "",
            software=dict(captures_mod.SOFTWARE_CHOICES).get(self.software, self.software),
        )

    def copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self.report())
        self.status.setText(self.tr("Report copied to the clipboard."))

    def save_report(self, path: str | None = None) -> None:
        if path is None:
            name = f"profile-check-{self.check.controller if self.check else 'controller'}.md"
            path, _ = QFileDialog.getSaveFileName(
                self, self.tr("Save report"), str(Path(self._reports_dir) / name), self.tr("Markdown (*.md)")
            )
        if path:
            Path(path).write_text(self.report() + "\n", encoding="utf-8")
            self.status.setText(self.tr("Report saved to {path}").format(path=path))

    def submit_report(self) -> str:
        if self.check is None:
            return ""
        body = self.report()
        QGuiApplication.clipboard().setText(body)
        url, inlined = report_issue_url(self.check, body)
        self._open_url(url)
        self.status.setText(
            self.tr("Issue opened in your browser.")
            if inlined
            else self.tr("Issue opened in your browser: paste the report (already copied) into it.")
        )
        return url

    def done(self, result: int) -> None:
        self._show_timer.stop()
        self._light_off()
        super().done(result)


def photo_names(feature, software: str = captures_mod.NO_SOFTWARE) -> tuple[str, ...]:
    """The photo markers to frame for a light: a control of the right deck (DDJ-XP2 / XDJ-XZ decks 2 and 4,
    told by its channel) first tries its " (R)" marker, or deck 2's light was framed on deck 1. A pad of a
    grid whose notes run from the bottom row up under `software` frames the pad really there."""
    flipped = flipped_pad_label(feature, software)
    hit = SimpleNamespace(name=feature.name, channels=(str(feature.input.channel),))
    if not is_definitively_right_side(feature.controller, feature.section, hit):
        return (flipped,) if flipped else (feature.name,)
    label = flipped or resolve_geometry_label(feature.controller, feature.name) or feature.name
    right = label if label.endswith(RIGHT_SUFFIX) else f"{label}{RIGHT_SUFFIX}"
    return (right, feature.name)


def flipped_pad_label(feature, software: str) -> str:
    """"Pad N" of the row read upside down when the controller's pad notes run from the bottom row up under
    `software` (`ControllerDefinition.pad_rows_from_bottom_with`); "" otherwise."""
    if feature.controller not in catalog.CONTROLLER_NAMES:
        return ""
    definition = catalog.get_definition(feature.controller)
    if software not in definition.pad_rows_from_bottom_with or not definition.pad_count:
        return ""
    label = (resolve_geometry_label(feature.controller, feature.name) or "").removesuffix(RIGHT_SUFFIX)
    match = re.fullmatch(r"Pad (\d+)", label)
    if match is None:
        return ""
    columns = definition.pad_columns or 4
    rows = -(-definition.pad_count // columns)
    row, column = divmod(int(match.group(1)) - 1, columns)
    return f"Pad {(rows - 1 - row) * columns + column + 1}"


class ShowLight(NamedTuple):
    """One light of a light show step: what to send to light it and to put it out."""

    key: str
    name: str  # the control framed on the photo ("" when it has no place there)
    channel: int
    number: int
    value: int
    off: int
    event_type: str = "Note On"

    @classmethod
    def of(cls, feature, value: int, software: str = captures_mod.NO_SOFTWARE) -> ShowLight:
        led = feature.led
        return cls(feature.id, photo_names(feature, software)[0], led.channel, led.note, value, led.off_value)

    @classmethod
    def ring(cls, record, position: int) -> ShowLight:
        return cls(record.feature_id, "", record.channel, record.note, position, record.off_value, "Control Change")


def learned_values(controller: str, features) -> dict[str, tuple[int, int]]:
    """(on, off) per category from the lights already seen lit on this unit whose values differ from what
    the app assumed (127 / 0): the next lights of that category are tried with them first."""
    section_of = {feature.id: feature.section for feature in features}
    learned: dict[str, tuple[int, int]] = {}
    if controller not in catalog.CONTROLLER_NAMES:
        return learned
    for record in load_led_data(controller).values():
        section = section_of.get(record.feature_id)
        if section and not record.dark and record.kind == NOTE_LED and (record.on_value, record.off_value) != (127, 0):
            learned[section] = (record.on_value, record.off_value)
    return learned


def with_dark_lights(controller: str, features) -> list:
    """`features`, those checked dark given back the address that was tried, to look for their light again."""
    import dataclasses

    from djmidi.atelier.features import LedOutput
    from djmidi.atelier.led_data import load_led_data

    dark = {record.feature_id: record for record in load_led_data(controller).values() if record.dark}
    return [
        dataclasses.replace(
            feature,
            led=LedOutput(channel=dark[feature.id].channel, note=dark[feature.id].note,
                          on_value=dark[feature.id].on_value, off_value=dark[feature.id].off_value),
        )
        if feature.led is None and feature.id in dark
        else feature
        for feature in features
    ]


def controller_output(controller: str, ports) -> str | None:
    """The MIDI output of `controller` among `ports` (its port names, then its sync-set guess)."""
    for port in ports:
        if any(match.controller.name == controller for match in catalog.detect_controller(port)):
            return port
    return resolve_output_port(ControllerSyncSet(controller), list(ports))


def _scrolled(page: QWidget) -> QScrollArea:
    """A tab that scrolls instead of squeezing on a small screen (issue #19)."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(page)
    return area


def _all_keys(controller: str) -> set[str]:
    from djmidi.gui.profile_check import check_items

    return {item.key for item in check_items(controller)}


def _feature_for(controller: str, trigger):
    if trigger is None or controller not in catalog.CONTROLLER_NAMES:
        return None
    channel, kind, data1 = trigger
    return next(
        (
            feature
            for feature in features_for(controller)
            if feature.input.kind == kind and str(feature.input.channel) == channel and str(feature.input.number) == data1
        ),
        None,
    )
