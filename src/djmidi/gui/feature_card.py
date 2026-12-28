"""The Atelier's feature card (issue #413, step 2): what the Controller
Emulator shows for the control you click -- the feature as an object (its
stable id, kind, deck, layer) with the raw MIDI it sends and the LED message
underneath. Read-only.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QT_TRANSLATE_NOOP, Qt
from PySide6.QtWidgets import QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from djmidi.atelier import library
from djmidi.atelier.actions import VERB_LABELS, verbs_for
from djmidi.atelier.features import NOTE, Feature, feature_by_id
from djmidi.atelier.function_map import FunctionRoles
from djmidi.gui.translation import translator

_KINDS = {
    "button": QT_TRANSLATE_NOOP("FeatureCard", "Button"),
    "pad": QT_TRANSLATE_NOOP("FeatureCard", "Pad"),
    "knob": QT_TRANSLATE_NOOP("FeatureCard", "Knob"),
    "fader": QT_TRANSLATE_NOOP("FeatureCard", "Fader"),
    "jog": QT_TRANSLATE_NOOP("FeatureCard", "Jog"),
}
_verb_translate = translator("FeatureActions")
_library_translate = translator("ControllerLibrary")


class FeatureCard(QGroupBox):
    """Shows one `atelier.Feature`, or a prompt when there is none."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(self.tr("Feature"), parent)
        self.feature: Feature | None = None
        self._prompt = QLabel(self.tr("Click a control to see it as a feature."))
        self._prompt.setWordWrap(True)
        self._fields = QWidget()
        # A grid, not a QFormLayout: the form misjudged its wrapped rows' height at some widths and cut them
        # to one line (seen at 1500 px wide, 2026-12-28).
        form = _Rows(self._fields)
        self.id_label = self._value_label(selectable=True)
        self.control_label = self._value_label()
        self.kind_label = self._value_label()
        self.layer_label = self._value_label()
        self.sends_label = self._value_label(selectable=True)
        self.led_label = self._value_label(selectable=True)
        self.actions_label = self._value_label()
        self.checked_label = self._value_label()
        # What the control does (#804): on the unit itself, in the DJ software, in this app.
        self.roles_provider: Callable[[Feature], FunctionRoles | None] | None = None
        self.unit_role_label = self._value_label()
        self.software_role_label = self._value_label(selectable=True)
        self.app_role_label = self._value_label()
        self.free_label = self._value_label()
        form.addRow(self.tr("Id"), self.id_label)
        form.addRow(self.tr("Control"), self.control_label)
        form.addRow(self.tr("Kind"), self.kind_label)
        form.addRow(self.tr("Layer"), self.layer_label)
        form.addRow(self.tr("Sends"), self.sends_label)
        form.addRow(self.tr("LED"), self.led_label)
        form.addRow(self.tr("Actions"), self.actions_label)
        form.addRow(self.tr("On the unit"), self.checked_label)
        self._role_rows = (
            (self.tr("The controller does"), self.unit_role_label),
            (self.tr("Your DJ software does"), self.software_role_label),
            (self.tr("This app does"), self.app_role_label),
        )
        for title, label in self._role_rows:
            form.addRow(title, label)
        form.addRow(self.free_label)
        form.finish()
        self._form = form
        layout = QVBoxLayout(self)
        layout.addWidget(self._prompt)
        layout.addWidget(self._fields)
        self.set_feature(None)

    @staticmethod
    def _value_label(selectable: bool = False) -> QLabel:
        label = QLabel()
        label.setWordWrap(True)
        if selectable:
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    def refresh(self) -> None:
        """Re-reads the feature on show (its LED data or checks changed)."""
        if self.feature is not None:
            self.set_feature(feature_by_id(self.feature.controller, self.feature.id) or self.feature)

    def set_feature(self, feature: Feature | None, *, unresolved: str | None = None) -> None:
        """`unresolved`: a control was clicked but matches no feature (the
        prompt then says so instead of asking for a click)."""
        self.feature = feature
        self._fields.setVisible(feature is not None)
        self._prompt.setVisible(feature is None)
        if feature is None:
            self._prompt.setText(
                self.tr("{control}: no feature (no raw MIDI trigger known for it).").format(control=unresolved)
                if unresolved
                else self.tr("Click a control to see it as a feature.")
            )
            return
        self.id_label.setText(feature.id)
        self.control_label.setText(feature.name)
        kind = self.tr(_KINDS[feature.kind]) if feature.kind in _KINDS else feature.kind
        self.kind_label.setText(
            self.tr("{kind}, deck {deck}").format(kind=kind, deck=feature.deck) if feature.deck else kind
        )
        layer = self.tr("SHIFT") if feature.shift else self.tr("plain")
        self.layer_label.setText(
            self.tr("{layer}, pad mode {bank}").format(layer=layer, bank=feature.bank) if feature.bank else layer
        )
        source = feature.input
        if source.kind == NOTE:
            self.sends_label.setText(
                self.tr("Note On / Off · ch {channel} · note {number}").format(
                    channel=source.channel, number=source.number
                )
            )
        else:
            self.sends_label.setText(
                self.tr("Control Change · ch {channel} · CC {number}").format(
                    channel=source.channel, number=source.number
                )
            )
        led = feature.led
        if led is None:
            self.led_label.setText(self.tr("none"))
        else:
            text = self.tr("Note On · ch {channel} · note {note} · on {on} / off {off}").format(
                channel=led.channel, note=led.note, on=led.on_value, off=led.off_value
            )
            if not led.verified:
                text += " — " + self.tr("assumed (same note as the button), not verified on the hardware")
            else:
                text += " — " + self.tr("verified ({source})").format(source=led.source)
            if led.colours:
                text += "\n" + self.tr("Colours: {colours}").format(
                    colours=", ".join(f"{value} {name}" for value, name in led.colours)
                )
            self.led_label.setText(text)
        self.actions_label.setText(
            ", ".join(_verb_translate(VERB_LABELS.get(verb, verb)) for verb in verbs_for(feature))
        )
        # What the guided check saw this control send (the controller library).
        self.checked_label.setText(library.describe_knowledge(library.knowledge_of(feature), _library_translate))
        self._show_roles(feature)

    def _show_roles(self, feature: Feature) -> None:
        roles = self.roles_provider(feature) if self.roles_provider is not None else None
        for (_title, label), lines in zip(
            self._role_rows,
            (roles.controller, roles.software, roles.app) if roles is not None else ((), (), ()),
            strict=True,
        ):
            label.setText("\n".join(lines) if lines else self.tr("nothing known"))
            self._form.setRowVisible(label, roles is not None)
        if roles is not None and roles.software_file:
            self.software_role_label.setToolTip(self.tr("From your Serato mapping {file} (read only).").format(
                file=roles.software_file))
        self.free_label.setText(
            self.tr("Free: nothing uses it yet. Give it a macro, a pad sound or a function in your DJ software.")
            if roles is not None and roles.free else ""
        )
        self.free_label.setVisible(roles is not None and roles.free)


__all__ = ["FeatureCard"]


class _Rows:
    """Title | value rows in a grid (titles right-aligned, values wrapping), with rows shown or hidden."""

    def __init__(self, parent: QWidget) -> None:
        self._grid = QGridLayout(parent)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        self._titles: dict[QWidget, QLabel] = {}

    def addRow(self, title, field: QWidget | None = None) -> None:
        row = self._grid.rowCount()
        if field is None:  # a field alone, across both columns
            self._grid.addWidget(title, row, 0, 1, 2)
            return
        label = QLabel(title)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self._grid.addWidget(label, row, 0)
        self._grid.addWidget(field, row, 1)
        self._titles[field] = label

    def finish(self) -> None:
        self._grid.setRowStretch(self._grid.rowCount(), 1)

    def setRowVisible(self, field: QWidget, visible: bool) -> None:
        field.setVisible(visible)
        if field in self._titles:
            self._titles[field].setVisible(visible)
