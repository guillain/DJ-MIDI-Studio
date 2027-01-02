"""Music Library → Set → Build a set from the library…: generates a brand
new set from every indexed track (not just the current draft) via the
mix-path engine, previewed before it replaces the draft (issue #404).
The filters (styles, words, a BPM range) and the duration are remembered
for the next time (real app only, `style_blend_dialog.app_settings`)."""

from __future__ import annotations

import json
from collections.abc import Collection, Sequence
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui.set_order_dialog import DIRECTIONS
from djmidi.gui.style_blend_dialog import app_settings
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.library import set_prep

_KEY = "generate_set/"  # + styles, contains, leave_out, bpm_min, bpm_max, half_double, minutes, direction


def _number(settings: Any, key: str) -> float | None:
    try:
        return float(settings.value(_KEY + key))
    except (TypeError, ValueError):
        return None


def _flag(value: object) -> bool:
    return value in (True, "true", "1", 1)


class GenerateSetDialog(QDialog):
    def __init__(
        self,
        candidates: Sequence[set_prep.SetTrack],
        exclude: Collection[str],
        tolerance: float,
        parent: QWidget | None = None,
        settings: Any = None,
    ) -> None:
        """`settings` is QSettings-like (`value`/`setValue`); None = the app's (None in tests)."""
        super().__init__(parent)
        self._settings = settings if settings is not None else app_settings()
        self.setWindowTitle(self.tr("Build a set from the library"))
        self._candidates = list(candidates)
        self._exclude = set(exclude)
        self._tolerance = tolerance
        self.generated: set_prep.GeneratedSet | None = None

        intro = QLabel(
            self.tr(
                "Chains compatible tracks from your whole library -- not just the current draft -- until the "
                "target duration is reached. Replaces the draft, but nothing changes until you accept."
            )
        )
        intro.setWordWrap(True)

        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(0.0, 600.0)
        self.duration_spin.setSingleStep(5.0)
        self.duration_spin.setValue(60.0)
        self.duration_spin.setSuffix(self.tr(" min"))
        self.duration_spin.setSpecialValueText(self.tr("No limit"))
        self.direction_combo = QComboBox()
        for label, key in DIRECTIONS:
            self.direction_combo.addItem(self.tr(label), key)
        options = QHBoxLayout()
        options.addWidget(QLabel(self.tr("Target duration")))
        options.addWidget(self.duration_spin)
        options.addWidget(self.direction_combo, 1)

        # Filters: which tracks the set may use (styles, words in the tags and comments, words to leave out).
        self.style_list = QListWidget()
        self.style_list.setToolTip(self.tr("Tick the styles the set may use; none ticked = every style"))
        for style, count in set_prep.style_counts(self._candidates):
            item = QListWidgetItem(self.tr("{style} ({count})").format(style=style, count=count))
            item.setData(Qt.ItemDataRole.UserRole, style)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.style_list.addItem(item)
        usable_minimum(self.style_list, 220, 90)
        self.style_list.setMaximumHeight(130)
        self.style_list.itemChanged.connect(self._update_match_count)
        self.contains_edit = QLineEdit()
        self.contains_edit.setPlaceholderText(self.tr("e.g. dub, vocal, warm-up"))
        self.contains_edit.setToolTip(
            self.tr("Only tracks with every word in their comment, genre, title, artist, album or file name")
        )
        self.contains_edit.setClearButtonEnabled(True)
        self.contains_edit.textChanged.connect(self._update_match_count)
        self.leave_out_edit = QLineEdit()
        self.leave_out_edit.setPlaceholderText(self.tr("e.g. remix, intro"))
        self.leave_out_edit.setToolTip(self.tr("Leaves out tracks with any of these words in the same places"))
        self.leave_out_edit.setClearButtonEnabled(True)
        self.leave_out_edit.textChanged.connect(self._update_match_count)
        # A BPM range, 0 = no limit; half or double counts too (a dub at 72 in a 140-150 set).
        self.bpm_min_spin = QDoubleSpinBox()
        self.bpm_max_spin = QDoubleSpinBox()
        for spin in (self.bpm_min_spin, self.bpm_max_spin):
            spin.setRange(0.0, 300.0)
            spin.setDecimals(0)
            spin.setSpecialValueText(self.tr("Any"))
            spin.valueChanged.connect(self._update_match_count)
        self.bpm_min_spin.setToolTip(self.tr("The slowest BPM the set may use"))
        self.bpm_max_spin.setToolTip(self.tr("The fastest BPM the set may use"))
        self.half_double_check = QCheckBox(self.tr("Half or double time counts too"))
        self.half_double_check.setToolTip(
            self.tr("A track at half or double a BPM of the range fits too: a dub at 72 in a set from 140 to 150")
        )
        self.half_double_check.toggled.connect(self._update_match_count)
        bpm_row = QHBoxLayout()
        bpm_row.addWidget(QLabel(self.tr("BPM from")))
        bpm_row.addWidget(self.bpm_min_spin)
        bpm_row.addWidget(QLabel(self.tr("to")))
        bpm_row.addWidget(self.bpm_max_spin)
        bpm_row.addWidget(self.half_double_check, 1)
        self.match_label = QLabel()
        filters_box = QGroupBox(self.tr("Filters"))
        filters = QGridLayout(filters_box)
        filters.addWidget(QLabel(self.tr("Styles")), 0, 0)
        filters.addWidget(self.style_list, 1, 0, 4, 1)
        filters.addWidget(QLabel(self.tr("Contains")), 0, 1)
        filters.addWidget(self.contains_edit, 1, 1)
        filters.addWidget(QLabel(self.tr("Leave out")), 2, 1)
        filters.addWidget(self.leave_out_edit, 3, 1)
        filters.addWidget(self.match_label, 4, 1, Qt.AlignmentFlag.AlignTop)
        filters.addLayout(bpm_row, 5, 0, 1, 2)
        filters.setColumnStretch(0, 1)
        filters.setColumnStretch(1, 1)

        self.generate_button = QPushButton(self.tr("Generate"))
        self.generate_button.clicked.connect(self.generate)

        self.preview_list = QListWidget()
        usable_minimum(self.preview_list, 320, 160)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self.tr("Use this set"))
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        from djmidi.gui import help_texts
        from djmidi.gui.help_button import help_button

        layout = QVBoxLayout(self)
        intro_row = QHBoxLayout()  # the ? beside the intro: no row of its own (the dialog stays short)
        intro_row.addWidget(intro, 1)
        intro_row.addWidget(help_button(self, *help_texts.GENERATE_SET), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(intro_row)
        layout.addLayout(options)
        layout.addWidget(filters_box)
        layout.addWidget(self.generate_button)
        layout.addWidget(self.preview_list, 1)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.buttons)

        fit_to_screen(self, 680, 620)
        keep_wrapped_text_visible(self)
        self._restore()
        self._update_match_count()

    def _restore(self) -> None:
        """The filters and duration used last time (styles no longer in the library are dropped)."""
        if self._settings is None:
            return
        try:
            styles = set(json.loads(str(self._settings.value(_KEY + "styles", "[]") or "[]")))
        except ValueError:
            styles = set()
        for row in range(self.style_list.count()):
            item = self.style_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) in styles:
                item.setCheckState(Qt.CheckState.Checked)
        self.contains_edit.setText(str(self._settings.value(_KEY + "contains", "") or ""))
        self.leave_out_edit.setText(str(self._settings.value(_KEY + "leave_out", "") or ""))
        for key, spin in (("bpm_min", self.bpm_min_spin), ("bpm_max", self.bpm_max_spin), ("minutes", self.duration_spin)):
            value = _number(self._settings, key)
            if value is not None:
                spin.setValue(value)
        self.half_double_check.setChecked(_flag(self._settings.value(_KEY + "half_double", False)))
        index = self.direction_combo.findData(self._settings.value(_KEY + "direction"))
        if index >= 0:
            self.direction_combo.setCurrentIndex(index)

    def _remember(self) -> None:
        if self._settings is None:
            return
        wanted = self.current_filter()
        self._settings.setValue(_KEY + "styles", json.dumps(sorted(wanted.styles)))
        self._settings.setValue(_KEY + "contains", wanted.contains)
        self._settings.setValue(_KEY + "leave_out", wanted.leave_out)
        self._settings.setValue(_KEY + "bpm_min", wanted.bpm_min)
        self._settings.setValue(_KEY + "bpm_max", wanted.bpm_max)
        self._settings.setValue(_KEY + "half_double", wanted.half_double)
        self._settings.setValue(_KEY + "minutes", self.duration_spin.value())
        self._settings.setValue(_KEY + "direction", self.direction_combo.currentData())

    def current_filter(self) -> set_prep.SetFilter:
        styles = frozenset(
            self.style_list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(self.style_list.count())
            if self.style_list.item(row).checkState() == Qt.CheckState.Checked
        )
        return set_prep.SetFilter(
            styles,
            self.contains_edit.text(),
            self.leave_out_edit.text(),
            self.bpm_min_spin.value(),
            self.bpm_max_spin.value(),
            self.half_double_check.isChecked(),
        )

    def filtered_candidates(self) -> list[set_prep.SetTrack]:
        return set_prep.filter_tracks(self._candidates, self.current_filter())

    def _update_match_count(self, *_args) -> None:
        count = len(self.filtered_candidates())
        self.match_label.setText(
            self.tr("{count} of {total} tracks match").format(count=count, total=len(self._candidates))
        )
        self.generate_button.setEnabled(count > 0)

    def generate(self) -> None:
        self._remember()
        minutes = self.duration_spin.value()
        target = minutes * 60.0 if minutes > 0 else None
        self.generated = set_prep.generate_set_from_library(
            self.filtered_candidates(), target, self._tolerance, self.direction_combo.currentData(), exclude=self._exclude
        )
        by_path = {track.path: track for track in self._candidates}
        self.preview_list.clear()
        for index, path in enumerate(self.generated.tracks, start=1):
            self.preview_list.addItem(f"{index}. {by_path[path].label}")
        count = len(self.generated.tracks)
        if count == 0:
            text = self.tr("No compatible tracks found -- every candidate needs a BPM and a key tag.")
        else:
            duration_text = set_prep.format_duration(self.generated.duration_seconds)
            if not self.generated.duration_known:
                duration_text += "+"
            text = self.tr("{count} track(s), {duration}.").format(count=count, duration=duration_text)
        self.summary_label.setText(text)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(count > 0)

    def tracks(self) -> list[str]:
        return list(self.generated.tracks) if self.generated else []


__all__ = ["GenerateSetDialog"]
