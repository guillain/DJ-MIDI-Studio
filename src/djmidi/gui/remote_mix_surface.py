"""Mix Together: a controller drawn in the Designer, shared by every DJ (Qt-free rules in
``remote_mix/shared_surface.py``).

One DJ picks a surface and clicks **Share with the others**: every DJ sees the same board. A click
on a button (or a drag on a knob or fader), or the DJ's own controller touching a control of the
board, is played on every computer: each sends the control's MIDI message to its own DJ software,
on the port picked here. **Play the others' moves here** off: the others' moves only light up.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi import live_overview, looks, midi_io, user_paths
from djmidi.atelier import surface as model
from djmidi.gui import machine
from djmidi.gui.action_groups import FlowLayout, chip
from djmidi.gui.surface_designer import FullScreenBoard, SurfaceCanvas
from djmidi.remote_mix import shared_surface
from djmidi.serato_learn import default_port

_LOGGER = logging.getLogger(__name__)
Opener = Callable[[str], object]  # a context manager yielding a sender (midi_io.open_midi_output)


class SharedSurfacePanel(QFrame):
    designerRequested = Signal()  # no surface yet: open Controller → Designer

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        surfaces_dir: Callable[[], Path] = user_paths.controllers_dir,
        outputs: Callable[[], list[str]] = midi_io.list_output_ports,
        opener: Opener = midi_io.open_midi_output,
        name_of: Callable[[int], str] = lambda dj: f"DJ {dj + 1}",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("remoteSharedSurface")
        self._surfaces_dir = surfaces_dir
        self._outputs = outputs
        self._opener = opener
        self._name_of = name_of
        self._send: Callable[[dict], None] | None = None
        self.shared: shared_surface.SharedSurface | None = None
        self._ports = ExitStack()
        self._port_name = ""
        self._port_send: Callable[..., None] | None = None
        self._ticks = 0
        self._full_screen_window: FullScreenBoard | None = None
        self._picked = ""  # a surface sent here from the Designer
        self._last_move: tuple[str, float] | None = None  # (what, when) for the Live Dashboard

        title = QLabel(self.tr("Shared controller"))
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        hint = QLabel(
            self.tr(
                "A controller drawn in the Designer, the same for every DJ: what one of you plays on it "
                "happens in every DJ software."
            )
        )
        hint.setWordWrap(True)
        hint.setProperty("hint", True)
        self.surface_combo = QComboBox()
        self.surface_combo.setMinimumContentsLength(12)
        self.surface_combo.setToolTip(self.tr("Your surfaces from Controller → Designer"))
        self.share_button = chip(QPushButton(self.tr("Share with the others")), "export")
        self.share_button.setToolTip(self.tr("Every DJ gets this controller; it replaces the one shared before"))
        self.share_button.clicked.connect(lambda: self.share())
        self.port_combo = QComboBox()
        self.port_combo.setMinimumContentsLength(12)
        self.port_combo.setToolTip(
            self.tr("The MIDI port your DJ software listens to (a virtual bus such as IAC), with this surface's mapping")
        )
        self.port_combo.currentTextChanged.connect(lambda _text: self._close_port())
        self.sync_checkbox = QCheckBox(self.tr("Play the others' moves here"))
        self.sync_checkbox.setChecked(True)
        self.sync_checkbox.setToolTip(
            self.tr("On: what another DJ plays on the shared controller is sent to your DJ software too")
        )
        self.full_screen_button = chip(QPushButton(self.tr("Full screen")), "image")
        self.full_screen_button.setCheckable(True)
        self.full_screen_button.setToolTip(self.tr("The shared controller alone on the whole screen (Esc to leave)"))
        self.full_screen_button.toggled.connect(self.set_full_screen)
        row = FlowLayout()
        row.addWidget(self.surface_combo)
        row.addWidget(self.share_button)
        row.addWidget(QLabel(self.tr("Send to:")))
        row.addWidget(self.port_combo)
        row.addWidget(self.sync_checkbox)
        row.addWidget(self.full_screen_button)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.designer_button = chip(QPushButton(self.tr("Open the Designer")), "edit")
        self.designer_button.setToolTip(self.tr("Draw a controller to share: Controller → Designer"))
        self.designer_button.clicked.connect(lambda: self.designerRequested.emit())
        row.addWidget(self.designer_button)
        # another DJ's own look on the board they share: theirs for now, kept with one click
        self.keep_look_button = chip(QPushButton(self.tr("Keep this look")), "save")
        self.keep_look_button.setToolTip(self.tr("Adds the look this controller wears to your own looks (Preferences → My looks…)"))
        self.keep_look_button.clicked.connect(self.keep_look)
        self.keep_look_button.hide()
        row.addWidget(self.keep_look_button)

        self.canvas = SurfaceCanvas()
        self.canvas.set_playing(True)
        self.canvas.played.connect(self._on_played)
        self.board = QScrollArea()
        self.board.setWidget(self.canvas)
        self.board.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.board.setMinimumHeight(220)
        self.board.viewport().setStyleSheet("background: #161a20;")
        self.canvas.boardColourChanged.connect(lambda colour: self.board.viewport().setStyleSheet(f"background: {colour};"))
        self.board.hide()

        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(0, 8, 0, 0)
        self._box.addWidget(title)
        self._box.addWidget(hint)
        self._box.addLayout(row)
        self._box.addWidget(self.status_label)
        self._box.addWidget(self.board, 1)
        self.reload()
        self._show_status()

    # --- the session --------------------------------------------------------------

    def reload(self) -> None:
        """The DJ's surfaces and MIDI outputs, again."""
        current = self.surface_combo.currentText()
        self.surface_combo.clear()
        for surface in model.load_all(self._surfaces_dir()):
            self.surface_combo.addItem(surface.name)
        if current:
            self.surface_combo.setCurrentText(current)
        self.share_button.setEnabled(self.surface_combo.count() > 0 and self._send is not None)
        self.designer_button.setVisible(self.surface_combo.count() == 0)
        port = self.port_combo.currentText()
        try:
            outputs = self._outputs()
        except Exception:  # noqa: BLE001 -- no MIDI: nothing to pick
            outputs = []
        self.port_combo.blockSignals(True)
        self.port_combo.clear()
        self.port_combo.addItems(outputs)
        self.port_combo.setCurrentText(port if port in outputs else default_port(outputs))
        self.port_combo.blockSignals(False)

    def pick(self, name: str) -> None:
        """`name` picked in the list, ready for Share with the others (from the Designer)."""
        self.reload()
        index = self.surface_combo.findText(name)
        if index >= 0:
            self.surface_combo.setCurrentIndex(index)
            self._picked = name
        self._show_status()

    def attach(self, me: int, send: Callable[[dict], None]) -> None:
        if self.shared is not None and self.shared.me == me:
            self._send = send
            return
        self.shared = shared_surface.SharedSurface(me)
        self._send = send
        self.reload()
        self._show_status()

    def detach(self) -> None:
        self.set_full_screen(False)
        self._send = None
        self.shared = None
        self._close_port()
        self.canvas.set_surface(model.Surface(""))
        self.board.hide()
        self.keep_look_button.hide()
        self.share_button.setEnabled(False)
        self._show_status()

    def _out(self, messages: list[dict]) -> None:
        if self._send is None:
            return
        for message in messages:
            self._send(message)

    def share(self, name: str | None = None) -> model.Surface | None:
        """The surface `name` (else the one picked) becomes every DJ's controller."""
        if self.shared is None:
            return None
        name = name or self.surface_combo.currentText()
        surface = next((s for s in model.load_all(self._surfaces_dir()) if s.name == name), None)
        if surface is None:
            return None
        worn = machine.LOOKS.get(surface.skin)
        own = worn.custom if worn is not None and worn.custom is not None and not worn.guest else None
        self._out(self.shared.share(surface, own))  # my own look goes with it: the others see my colours
        self._show_surface(surface)
        return surface

    def resend(self) -> None:
        """Called on each control-line tick: the layout again now and then (a packet can be lost)."""
        self._ticks += 1
        if self.shared is not None and self.shared.owner == self.shared.me and self._ticks % shared_surface.RESEND_EVERY == 0:
            self._out(self.shared.layout_messages())

    def receive(self, message: dict) -> None:
        if self.shared is None:
            return
        found = self.shared.receive(message)
        if isinstance(found, model.Surface):
            self._show_surface(found)
        elif isinstance(found, shared_surface.Move):
            self.canvas.show_move(found.control, found.value)
            self._note_move(found.control, found.value, found.sender)
            if self.sync_checkbox.isChecked():
                self._to_software(found.control, found.value)

    def _show_surface(self, surface: model.Surface) -> None:
        look = self.shared.look if self.shared is not None else None
        guest = look is not None and self.shared.owner != self.shared.me
        if guest and surface.skin.startswith(looks.PREFIX):
            surface.skin = machine.guest_look(look)  # the sharer's own look: their colours here too
        self.keep_look_button.setVisible(guest and surface.skin.startswith(machine.GUEST))
        if guest:
            self.keep_look_button.setText(self.tr("Keep the look {name}").format(name=look.name))
        self.canvas.set_surface(surface)
        self.canvas.values.clear()
        self.board.show()
        QTimer.singleShot(0, self.fit_board)
        self._show_status()

    def keep_look(self) -> looks.CustomLook | None:
        """The look another DJ's controller wears joins my own looks."""
        look = self.shared.look if self.shared is not None else None
        if look is None:
            return None
        saved = machine.keep_look(look)
        self.keep_look_button.hide()
        self.status_label.setText(
            self.tr("{name} is now one of your looks: Preferences → Look and the Designer's Skin list.").format(name=saved.name)
        )
        return saved

    def _show_status(self) -> None:
        shared = self.shared
        if shared is None:
            text = (
                self.tr("{name} is picked: connect with the other DJs, then click Share with the others.").format(
                    name=self._picked
                )
                if self._picked
                else self.tr("Connect with the other DJs first.")
            )
        elif shared.surface is None:
            text = (
                self.tr("Pick one of your surfaces and click Share with the others.")
                if self.surface_combo.count()
                else self.tr("Draw a surface in Controller → Designer first, then share it here.")
            )
        elif shared.owner == shared.me:
            text = self.tr("You share {name}: click or drag its controls, or play them on your controller.").format(
                name=shared.surface.name
            )
        else:
            text = self.tr("{dj} shares {name}: click or drag its controls, or play them on your controller.").format(
                dj=self._name_of(shared.owner), name=shared.surface.name
            )
        self.status_label.setText(text)

    # --- playing ------------------------------------------------------------------

    def _on_played(self, control: model.SurfaceControl, value: int) -> None:
        """A control clicked or dragged on the board: in my DJ software and the others'. A Pitch Bend
        fader is not played: the shared board sends 7-bit values only."""
        if control.event_type == model.PITCH_BEND:
            return
        self._to_software(control, value)
        if self.shared is not None:
            self._note_move(control, value, self.shared.me)
            self._out(self.shared.play(control, value))

    def feed_midi_event(self, event) -> bool:
        """My controller touched a control of the shared board: the others play it too (my DJ
        software already got it from the controller)."""
        shared = self.shared
        if shared is None or shared.surface is None or getattr(event, "direction", "in") != "in":
            return False
        if self._port_name and getattr(event, "port", "") == self._port_name:
            return False  # our own message, back through the virtual bus
        if event.event_type not in (model.NOTE, "Note Off", model.CC):
            return False
        try:
            control = shared.control_for(event.event_type, int(event.channel), int(event.data1))
            value = 0 if event.event_type == "Note Off" else int(event.data2)
        except (TypeError, ValueError):
            return False
        if control is None:
            return False
        self.canvas.show_move(control, value)
        self._note_move(control, value, shared.me)
        self._out(shared.play(control, value))
        return True

    def _note_move(self, control: model.SurfaceControl, value: int, sender: int) -> None:
        name = control.name or control.kind
        self._last_move = (f"{name} · {value} · {self._name_of(sender)}", time.monotonic())

    def dashboard_line(
        self, djs: tuple[str, ...] = (), now: float | None = None
    ) -> live_overview.VirtualControllerLine | None:
        """The shared controller for the Live Dashboard; None while nothing is shared."""
        shared = self.shared
        if shared is None or shared.surface is None:
            return None
        now = time.monotonic() if now is None else now
        move, at = self._last_move or ("", None)
        return live_overview.VirtualControllerLine(
            name=shared.surface.name,
            shared_by="" if shared.owner == shared.me else self._name_of(shared.owner),
            controls=len(shared.surface.controls),
            djs=djs,
            port=self.port_combo.currentText(),
            plays_others=self.sync_checkbox.isChecked(),
            last_move=move,
            seconds_ago=now - at if at is not None else float("inf"),
        )

    def _to_software(self, control: model.SurfaceControl, value: int) -> bool:
        port = self.port_combo.currentText()
        if not port:
            self.status_label.setText(self.tr("No MIDI port to send to: turn the IAC bus on in Audio MIDI Setup."))
            return False
        event_type, channel, number, value = shared_surface.midi_for(control, value)
        try:
            if self._port_send is None or self._port_name != port:
                self._close_port()
                self._port_send = self._ports.enter_context(self._opener(port))
                self._port_name = port
            self._port_send(event_type=event_type, channel_1_based=channel, data1=number, data2=value)
        except Exception as error:
            _LOGGER.warning("Shared controller: could not send to %r", port, exc_info=True)
            self._close_port()
            self.status_label.setText(self.tr("Could not send to {port}: {error}").format(port=port, error=error))
            return False
        return True

    def _close_port(self) -> None:
        self._port_send, self._port_name = None, ""
        try:
            self._ports.close()
        except Exception:
            _LOGGER.warning("Shared controller: closing the port failed", exc_info=True)
        self._ports = ExitStack()

    # --- zoom and full screen -----------------------------------------------------

    def fit_board(self) -> float:
        return self.canvas.fit_zoom(self.board.viewport().size() - QSize(4, 4))

    @property
    def full_screen(self) -> bool:
        return self._full_screen_window is not None

    def set_full_screen(self, on: bool) -> None:
        if on == self.full_screen:
            return
        if on:
            name = self.shared.surface.name if self.shared is not None and self.shared.surface is not None else ""
            window = FullScreenBoard(self.tr("Shared controller: {name}").format(name=name), lambda: self.set_full_screen(False))
            window.layout().addWidget(self.board, 1)
            self._full_screen_window = window
            window.showFullScreen()
            QTimer.singleShot(0, self.fit_board)
        else:
            window, self._full_screen_window = self._full_screen_window, None
            self._box.addWidget(self.board, 1)
            window.leaving = True
            window.close()
            window.deleteLater()
            QTimer.singleShot(0, self.fit_board)
        if self.full_screen_button.isChecked() != on:
            self.full_screen_button.setChecked(on)


__all__ = ["SharedSurfacePanel"]
