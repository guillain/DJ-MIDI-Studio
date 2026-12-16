"""Music Library → Set → Mix styles…: a set that alternates blocks of two
groups of styles from the library (e.g. reggae / dub with psytrance, drum &
bass, tribe, hardcore), mixed by BPM — half or double time at each switch —
with compatible keys preferred. Previewed before it replaces the draft."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from PySide6.QtCore import QCoreApplication, QSettings, Qt
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui import help_texts, theme
from djmidi.gui.help_button import help_row
from djmidi.gui.window_size import (
    ResponsiveRow,
    fit_to_screen,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.library import set_prep, style_blend
from djmidi.library.workspace import LibraryRow

STYLE_ROLE = Qt.ItemDataRole.UserRole
# Ticked at first in each list (the maintainer's own crates name them so);
# the DJ re-ticks freely.
_ROOTS = re.compile(r"reggae|ragga|dub|roots|dancehall|ska", re.IGNORECASE)
_TEK = re.compile(r"tek|psy|trance|drum|bass|dnb|jungle|tribe|core|hard", re.IGNORECASE)
# Remembered between uses: the ticked styles of each side, block length, duration.
_SIDES_KEY = "style_blend/sides"
_BLOCK_KEY = "style_blend/block"
_MINUTES_KEY = "style_blend/minutes"
_ROTATE_KEY = "style_blend/rotate"
_RISING_KEY = "style_blend/rising"
_FRESH_KEY = "style_blend/fresh"
_OTHER_BLOCK_KEY = "style_blend/other_block"
_CURVE_KEY = "style_blend/curve"
_STRENGTH_KEY = "style_blend/curve_strength"
_FRESH_DAYS_KEY = "style_blend/fresh_days"
_FRESH_WEIGHT_KEY = "style_blend/fresh_weight"
# Tempo curve strengths (the curve's weight against BPM gaps and keys).
STRENGTHS = (("loose", 0.4), ("medium", 1.0), ("strict", 2.5))
# What to do with the tracks played lately: their extra cost (None = never).
FRESH_CHOICES = (("any", 0.0), ("fewer", 0.4), ("last", 3.0), ("never", None))
# Played this recently = left aside by Fresh tracks first.
FRESH_DAYS = 30
_SOURCE_KEY = "style_blend/source"
# A known length outside this range is a DJ mix, an intro or a sample, not a
# track to mix (seconds).
MIN_TRACK_SECONDS = 60.0
MAX_TRACK_SECONDS = 20 * 60.0
#: Where a track's style comes from (combo data, English keys).
FROM_CATEGORY = "category"
FROM_GENRE = "genre"


def app_settings() -> QSettings | None:
    """The real app's settings; None in tests and screenshot helpers."""
    if QCoreApplication.applicationName() != "DJ MIDI Studio":
        return None
    return QSettings("DJ MIDI Studio", "DJ MIDI Studio")


def _saved_sides(settings: Any) -> list[set[str]] | None:
    try:
        sides = json.loads(str(settings.value(_SIDES_KEY, "") or ""))
    except ValueError:
        return None
    if not isinstance(sides, list) or len(sides) != 2 or not all(isinstance(side, list) for side in sides):
        return None
    return [{str(style) for style in side} for side in sides]


def _select_data(combo: QComboBox, data: object) -> None:
    index = combo.findData(data)
    if index >= 0:
        combo.setCurrentIndex(index)


def _saved_number(settings: Any, key: str) -> float | None:
    try:
        return float(settings.value(key))
    except (TypeError, ValueError):
        return None


def style_of(row: LibraryRow, source: str = FROM_CATEGORY) -> str | None:
    """The style a track mixes as: its taxonomy category, else its genre tag
    (or the genre tag alone, `FROM_GENRE`)."""
    if source == FROM_CATEGORY and row.category:
        return row.category
    genre = row.metadata.genre.strip() if row.metadata and row.metadata.genre else ""
    return genre or None


def _identity(row: LibraryRow) -> tuple[str, str] | None:
    """Artist and title, to play one copy of a track only."""
    metadata = row.metadata
    if metadata is None or not (metadata.title or "").strip():
        return None
    return ((metadata.artist or "").strip().lower(), metadata.title.strip().lower())


def genre_key(genre: str) -> str:
    """One key for the spellings of a genre tag: Drum & Bass, Drum and Bass,
    Drum'n'Bass and drum n bass; DubStep and Dubstep."""
    text = genre.lower().replace("&", " and ")
    text = re.sub(r"\s*'?\bn\b'?\s*", " and ", text)
    return re.sub(r"[^0-9a-z]", "", text) or genre


def style_label(style: str) -> str:
    return style.split("%%")[-1]


def default_side(style: str) -> int | None:
    """0 for a reggae / ragga / dub style, 1 for a tek or bass style."""
    family, _sep, name = style.rpartition("%%")
    if "tek" in name.lower():  # RaggaTek is tek, not ragga
        return 1
    if _ROOTS.search(name) and "step" not in name.lower() and family != "Tek" and "jungle" not in name.lower():
        return 0
    if family == "Tek" or _TEK.search(name):
        return 1
    return None


class StyleBlendDialog(QDialog):
    def __init__(
        self,
        rows: Sequence[LibraryRow],
        tolerance: float,
        parent: QWidget | None = None,
        settings: Any = None,
        played: Mapping[str, datetime | None] | None = None,
        now: datetime | None = None,
    ) -> None:
        """`settings` is QSettings-like (`value`/`setValue`); None = the app's
        own in the real app, nothing remembered in tests. `played` = each
        played track's last play (from the DJ history), for Fresh tracks first."""
        super().__init__(parent)
        self.setWindowTitle(self.tr("Mix styles"))
        self._settings = settings if settings is not None else app_settings()
        self._tolerance = tolerance
        self._tracks: list[style_blend.BlendTrack] = []
        self._rows = {row.path: row for row in rows}
        self.blend: style_blend.StyleBlend | None = None
        self._blend_groups: list[set[str]] = []
        self._swapped_out: set[str] = set()
        self._version = 0

        intro = QLabel(
            self.tr(
                "Alternates blocks of two groups of styles from your library, e.g. reggae / dub and tek. Inside "
                "a block the BPMs stay close; at each switch they may also go by half or double time (dub at 72 "
                "into psytrance at 144). Compatible keys are preferred. Nothing changes until you use the set."
            )
        )
        intro.setWordWrap(True)

        # Categories come from crates, folders and aliases; when those lump
        # styles together, the genre tags may tell them apart.
        self.source_combo = QComboBox()
        self.source_combo.addItem(self.tr("Genre categories"), FROM_CATEGORY)
        self.source_combo.addItem(self.tr("Genre tags"), FROM_GENRE)
        self.source_combo.setToolTip(
            self.tr(
                "Genre categories group tracks by your crates, folders and genre aliases. Genre tags use each "
                "file's own genre (spellings such as Drum & Bass and Drum and Bass count as one)."
            )
        )
        source_row = QHBoxLayout()
        source_row.addWidget(QLabel(self.tr("Styles from")))
        source_row.addWidget(self.source_combo)
        source_row.addStretch(1)

        self.side_lists = [QListWidget(), QListWidget()]
        boxes = []
        for side, title in enumerate((self.tr("Start with"), self.tr("Alternate with"))):
            listing = self.side_lists[side]
            usable_minimum(listing, 220, 140)
            listing.itemChanged.connect(self._on_ticked)
            box = QGroupBox(title)
            box_layout = QVBoxLayout(box)
            box_layout.addWidget(listing)
            if side == 1:
                # dub → psy → dub → drum & bass → dub → tribe…
                self.rotate_check = QCheckBox(self.tr("One style per block, in turn"))
                self.rotate_check.setToolTip(
                    self.tr(
                        "Each block of this side plays one of its styles, the next block the next one, with a "
                        "block of the first side between them."
                    )
                )
                box_layout.addWidget(self.rotate_check)
            boxes.append(box)
        sides = ResponsiveRow([(box, 1) for box in boxes])
        if self._settings is not None and self._settings.value(_SOURCE_KEY, FROM_CATEGORY) == FROM_GENRE:
            self.source_combo.setCurrentIndex(1)
        self._fill_lists(remembered=True)
        self.source_combo.currentIndexChanged.connect(lambda _index: self._on_source_changed())

        self.block_spin = QSpinBox()
        self.block_spin.setRange(1, 12)
        self.block_spin.setValue(style_blend.DEFAULT_BLOCK_LENGTH)
        self.other_block_spin = QSpinBox()
        self.other_block_spin.setRange(0, 12)
        self.other_block_spin.setSpecialValueText(self.tr("same"))
        self.other_block_spin.setToolTip(self.tr("How many tracks of the other side per block: their weight in the mix."))
        self.block_spin.setToolTip(self.tr("How many tracks of the first side per block: their weight in the mix."))
        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(0.0, 600.0)
        self.duration_spin.setSingleStep(15.0)
        self.duration_spin.setValue(90.0)
        self.duration_spin.setSuffix(self.tr(" min"))
        self.duration_spin.setSpecialValueText(self.tr("No limit"))
        self.curve_combo = QComboBox()
        for curve, text in (
            (style_blend.STEADY, self.tr("Steady")),
            (style_blend.RISE, self.tr("Climbs through the set")),
            (style_blend.FALL, self.tr("Falls through the set")),
            (style_blend.PEAK, self.tr("Climbs, then comes back down")),
        ):
            self.curve_combo.addItem(text, curve)
        self.curve_combo.setToolTip(
            self.tr("The tempo across the set, from the first side's slow tracks to its fast ones (half or double "
                    "time count as the same tempo).")
        )
        self.strength_combo = QComboBox()
        for key, text in zip(
            (key for key, _weight in STRENGTHS), (self.tr("Loose"), self.tr("Medium"), self.tr("Strict")), strict=True
        ):
            self.strength_combo.addItem(text, key)
        self.strength_combo.setCurrentIndex(1)
        self.strength_combo.setToolTip(
            self.tr("Loose: smooth mixes and keys first. Strict: the curve first, even over keys.")
        )
        self.curve_combo.currentIndexChanged.connect(
            lambda _index: self.strength_combo.setEnabled(self.curve() != style_blend.STEADY)
        )
        self.fresh_days_spin = QSpinBox()
        self.fresh_days_spin.setRange(1, 365)
        self.fresh_days_spin.setValue(FRESH_DAYS)
        self.fresh_days_spin.setSuffix(self.tr(" days"))
        self.fresh_combo = QComboBox()
        for key, text in zip(
            (key for key, _cost in FRESH_CHOICES),
            (self.tr("like any other"), self.tr("less often"), self.tr("only when nothing else mixes in"),
             self.tr("never")),
            strict=True,
        ):
            self.fresh_combo.addItem(text, key)
        self._played = played or {}
        self._now = now
        if not played:
            for widget in (self.fresh_days_spin, self.fresh_combo):
                widget.setEnabled(False)
                widget.setToolTip(
                    self.tr("Needs your DJ history: Music → History reads it (Serato, Traktor or rekordbox).")
                )
        if self._settings is not None:
            block = _saved_number(self._settings, _BLOCK_KEY)
            minutes = _saved_number(self._settings, _MINUTES_KEY)
            if block is not None:
                self.block_spin.setValue(int(block))
            other = _saved_number(self._settings, _OTHER_BLOCK_KEY)
            if other is not None:
                self.other_block_spin.setValue(int(other))
            if minutes is not None:
                self.duration_spin.setValue(minutes)
            rotate = self._settings.value(_ROTATE_KEY, False)
            self.rotate_check.setChecked(rotate is True or str(rotate).lower() == "true")
            rising = self._settings.value(_RISING_KEY, False)  # before curves: a tick
            curve = self._settings.value(_CURVE_KEY, None) or (
                style_blend.RISE if rising is True or str(rising).lower() == "true" else style_blend.STEADY
            )
            _select_data(self.curve_combo, curve)
            _select_data(self.strength_combo, self._settings.value(_STRENGTH_KEY, "medium"))
            days = _saved_number(self._settings, _FRESH_DAYS_KEY)
            if days is not None:
                self.fresh_days_spin.setValue(int(days))
            fresh = self._settings.value(_FRESH_KEY, False)  # before choices: a tick
            weight = self._settings.value(_FRESH_WEIGHT_KEY, None) or (
                "last" if fresh is True or str(fresh).lower() == "true" else "any"
            )
            if played:
                _select_data(self.fresh_combo, weight)
        self.strength_combo.setEnabled(self.curve() != style_blend.STEADY)
        # One row per setting, so each stays readable in every language.
        options = QHBoxLayout()
        options.addWidget(QLabel(self.tr("Tracks per block:")))
        options.addWidget(QLabel(self.tr("first side")))
        options.addWidget(self.block_spin)
        options.addWidget(QLabel(self.tr("other side")))
        options.addWidget(self.other_block_spin)
        options.addWidget(QLabel(self.tr("Target duration")))
        options.addWidget(self.duration_spin)
        options.addStretch(1)
        tempo_row = QHBoxLayout()
        tempo_row.addWidget(QLabel(self.tr("Tempo")))
        tempo_row.addWidget(self.curve_combo)
        tempo_row.addWidget(QLabel(self.tr("Strength")))
        tempo_row.addWidget(self.strength_combo)
        tempo_row.addStretch(1)
        fresh_row = QHBoxLayout()
        fresh_row.addWidget(QLabel(self.tr("Tracks played in the last")))
        fresh_row.addWidget(self.fresh_days_spin)
        fresh_row.addWidget(self.fresh_combo)
        fresh_row.addStretch(1)

        self.generate_button = QPushButton(self.tr("Build the mix"))
        self.generate_button.setDefault(True)
        self.generate_button.clicked.connect(self.generate)
        self.another_button = QPushButton(self.tr("Another version"))
        self.another_button.setToolTip(
            self.tr("Build the mix again from other tracks, still in tempo and with keys preferred.")
        )
        self.another_button.setEnabled(False)
        self.another_button.clicked.connect(self.another_version)

        self.preview = QTableWidget(0, 5)
        self.preview.setHorizontalHeaderLabels(
            [self.tr("Style"), self.tr("Track"), self.tr("BPM"), self.tr("Key"), self.tr("Mix in")]
        )
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.preview.horizontalHeader()
        for column in (0, 2, 3, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # the track takes what is left
        usable_minimum(self.preview, 360, 200)
        self.preview.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.preview.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.swap_button = QPushButton(self.tr("Another track here"))
        self.swap_button.setToolTip(
            self.tr("Lists the tracks of its style that mix from the track before and into the one after: "
                    "pick the one to put in place of the selected track.")
        )
        self.swap_button.setEnabled(False)
        self.swap_button.clicked.connect(lambda _checked=False: self._open_swap_menu())
        self.preview.itemSelectionChanged.connect(
            lambda: self.swap_button.setEnabled(self.blend is not None and self.preview.currentRow() >= 0)
        )
        self.preview.itemDoubleClicked.connect(lambda _item: self._open_swap_menu(QCursor.pos()))
        build_row = QHBoxLayout()
        build_row.addWidget(self.generate_button, 1)
        build_row.addWidget(self.another_button)
        build_row.addWidget(self.swap_button)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.use_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.use_button.setText(self.tr("Use this set"))
        self.use_button.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        # The body scrolls on a small screen (issue #19); the buttons stay.
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.addLayout(help_row(self, *help_texts.STYLE_BLEND))
        body_layout.addWidget(intro)
        body_layout.addLayout(source_row)
        body_layout.addWidget(sides)
        body_layout.addLayout(options)
        body_layout.addLayout(tempo_row)
        body_layout.addLayout(fresh_row)
        body_layout.addLayout(build_row)
        body_layout.addWidget(self.preview, 1)
        body_layout.addWidget(self.summary_label)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll, 1)
        layout.addWidget(self.buttons)

        fit_to_screen(self, 760, 680)
        keep_wrapped_text_visible(self)
        self._on_ticked()

    def groups(self) -> list[set[str]]:
        return [
            {
                listing.item(row).data(STYLE_ROLE)
                for row in range(listing.count())
                if listing.item(row).checkState() == Qt.CheckState.Checked
            }
            for listing in self.side_lists
        ]

    def source(self) -> str:
        return self.source_combo.currentData()

    def _fill_lists(self, remembered: bool = False) -> None:
        """Lists every style with a BPM'd track on both sides, ticked by name
        (or as remembered)."""
        source = self.source()
        self._tracks = []
        counts: dict[str, list[float]] = {}
        spellings: dict[str, Counter[str]] = {}
        seen: set[tuple[str, str]] = set()
        for row in self._rows.values():
            style = style_of(row, source)
            if style is None or not row.bpm or row.missing:
                continue
            if row.duration is not None and not MIN_TRACK_SECONDS <= row.duration <= MAX_TRACK_SECONDS:
                continue
            identity = _identity(row)
            if identity is not None:
                if identity in seen:
                    continue  # another copy of a track already listed
                seen.add(identity)
            if source == FROM_GENRE:
                spellings.setdefault(genre_key(style), Counter())[style] += 1
            self._tracks.append(style_blend.BlendTrack(row.path, row.bpm, style, row.camelot_key, row.duration))
        if spellings:
            # One style per spelling family, named by its commonest spelling.
            names = {key: counter.most_common(1)[0][0] for key, counter in spellings.items()}
            self._tracks = [replace(track, style=names[genre_key(track.style)]) for track in self._tracks]
        for track in self._tracks:
            counts.setdefault(track.style, []).append(track.bpm)
        saved = _saved_sides(self._settings) if remembered and self._settings is not None else None
        use_saved = bool(saved and all(saved[side] & set(counts) for side in (0, 1)))
        for side, listing in enumerate(self.side_lists):
            listing.blockSignals(True)
            listing.clear()
            for style, bpms in sorted(counts.items(), key=lambda entry: (-len(entry[1]), entry[0])):
                item = QListWidgetItem(
                    self.tr("{style} · {count} track(s), {low:g}-{high:g} BPM").format(
                        style=style_label(style), count=len(bpms), low=round(min(bpms)), high=round(max(bpms))
                    )
                )
                item.setData(STYLE_ROLE, style)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                ticked = style in saved[side] if use_saved and saved else default_side(style) == side
                item.setCheckState(Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
                listing.addItem(item)
            listing.blockSignals(False)

    def _on_source_changed(self) -> None:
        self._fill_lists()
        self.blend = None
        self.preview.setRowCount(0)
        self.use_button.setEnabled(False)
        self.another_button.setEnabled(False)
        self._on_ticked()

    def rounds(self) -> tuple[list[set[str]], list[int] | None]:
        """The groups and their round: the two sides in turn, or, with One
        style per block, the first side between each style of the other
        (in the list's order)."""
        start, other = self.groups()
        listing = self.side_lists[1]
        ticked = [
            listing.item(row).data(STYLE_ROLE)
            for row in range(listing.count())
            if listing.item(row).checkState() == Qt.CheckState.Checked
        ]
        if not self.rotate_check.isChecked() or len(ticked) < 2:
            return [start, other], None
        order: list[int] = []
        for index in range(1, len(ticked) + 1):
            order += [0, index]
        return [start, *({style} for style in ticked)], order

    def _on_ticked(self, *_args: object) -> None:
        start, other = self.groups()
        both = start & other
        if not self._tracks:
            text = self.tr("No track has both a BPM and a genre yet: tag them, or estimate the BPMs first.")
        elif not start or not other:
            text = self.tr("Tick at least one style on each side.")
        elif both:
            text = self.tr("A style can be on one side only: {styles}.").format(
                styles=", ".join(sorted(style_label(style) for style in both))
            )
        else:
            text = self.tr("Click Build the mix.")
        ready = bool(self._tracks and start and other and not both)
        self.generate_button.setEnabled(ready)
        self.another_button.setEnabled(ready and self.blend is not None)
        self.summary_label.setText(text)

    def generate(self) -> None:
        """The best mix for the ticked styles (always the same one)."""
        self._version = 0
        self._build()

    def another_version(self) -> None:
        """Another mix as good as it gets, from other openers and picks."""
        self._version += 1
        self._build()

    def _build(self) -> None:
        minutes = self.duration_spin.value()
        self._remember()
        groups, order = self.rounds()
        self.blend = style_blend.blend_styles(
            self._tracks,
            groups,
            block_length=(self.block_spin.value(), self.other_block_spin.value() or self.block_spin.value()),
            target_duration_seconds=minutes * 60.0 if minutes > 0 else None,
            tolerance_pct=self._tolerance,
            order=order,
            seed=self._version or None,
            curve=self.curve(),
            curve_weight=dict(STRENGTHS)[self.strength_combo.currentData()],
            avoid=self.recent() if self.fresh_choice() != "any" else frozenset(),
            avoid_cost=dict(FRESH_CHOICES)[self.fresh_choice()],
        )
        self._blend_groups = groups
        self._swapped_out: set[str] = set()
        self._show_blend()

    def curve(self) -> str:
        return self.curve_combo.currentData()

    def fresh_choice(self) -> str:
        return self.fresh_combo.currentData() if self.fresh_combo.isEnabled() else "any"

    def recent(self) -> frozenset[str]:
        """The tracks played in the last `fresh_days_spin` days."""
        since = (self._now or datetime.now().astimezone()) - timedelta(days=self.fresh_days_spin.value())
        return frozenset(path for path, last in self._played.items() if last is not None and last >= since)

    def swap_options(self) -> list[style_blend.SwapOption]:
        """The tracks that can take the selected row's place, best first."""
        row = self.preview.currentRow()
        if self.blend is None or row < 0:
            return []
        return style_blend.swap_options(
            self.blend, row, self._tracks, self._blend_groups, self._tolerance, self._swapped_out
        )

    def swap_menu(self) -> QMenu:
        """The candidates for the selected row, to pick one: track, BPM, key,
        how it mixes in and out; the ones played lately are marked."""
        menu = QMenu(self)
        options = self.swap_options()
        if not options:
            action = menu.addAction(self.tr("No other track mixes in here, from the one before and into the one after."))
            action.setEnabled(False)
        recent = self.recent()
        for option in options:
            label = set_prep.set_track_from_row(self._rows[option.track.path]).label
            parts = [label, f"{option.track.bpm:g} BPM"]
            if option.track.camelot_key:
                parts.append(option.track.camelot_key)
            parts.append(self._describe(option.into) if option.into else self.tr("Opens the set"))
            if option.track.path in recent:
                parts.append(self.tr("played lately"))
            action = menu.addAction(" · ".join(parts))
            action.triggered.connect(lambda _checked=False, path=option.track.path: self.swap_selected(path))
        return menu

    def _open_swap_menu(self, position=None) -> None:
        menu = self.swap_menu()
        menu.popup(position if position is not None else self.swap_button.mapToGlobal(self.swap_button.rect().bottomLeft()))

    def swap_selected(self, path: str | None = None) -> bool:
        """Another track in the selected row's place: `path` (one of
        `swap_options`), else the best one of the same style group that mixes
        from the track before and into the one after. The tracks swapped out
        are not offered again."""
        row = self.preview.currentRow()
        if self.blend is None or row < 0:
            return False
        old = self.blend.steps[row].path
        swapped = style_blend.swap_step(
            self.blend, row, self._tracks, self._blend_groups, self._tolerance, self._swapped_out, path
        )
        if swapped is None:
            self.summary_label.setText(
                self.tr("No other track mixes in here, from the one before and into the one after.")
            )
            return False
        self._swapped_out.add(old)
        self.blend = swapped
        self._show_blend()
        self.preview.selectRow(row)
        return True

    def _show_blend(self) -> None:
        assert self.blend is not None
        by_path = {track.path: track for track in self._tracks}
        self.preview.setRowCount(0)
        colours = theme.colors()
        previous: int | None = None
        for step in self.blend.steps:
            track = by_path[step.path]
            row = self.preview.rowCount()
            self.preview.insertRow(row)
            label = set_prep.set_track_from_row(self._rows[step.path]).label
            cells = [style_label(track.style), label, f"{track.bpm:g}", track.camelot_key or "", self._mix_in(step)]
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.preview.setItem(row, column, item)
            # Each block shows at a glance: its style in the side's colour, bold where it starts.
            style_item = self.preview.item(row, 0)
            style_item.setForeground(QColor(colours["accent" if step.group == 0 else "title"]))
            if step.group != previous:
                font = style_item.font()
                font.setBold(True)
                style_item.setFont(font)
            previous = step.group
        self._summarise()

    def _remember(self) -> None:
        if self._settings is None:
            return
        self._settings.setValue(_SIDES_KEY, json.dumps([sorted(side) for side in self.groups()]))
        self._settings.setValue(_BLOCK_KEY, self.block_spin.value())
        self._settings.setValue(_MINUTES_KEY, self.duration_spin.value())
        self._settings.setValue(_ROTATE_KEY, self.rotate_check.isChecked())
        self._settings.setValue(_OTHER_BLOCK_KEY, self.other_block_spin.value())
        self._settings.setValue(_CURVE_KEY, self.curve())
        self._settings.setValue(_STRENGTH_KEY, self.strength_combo.currentData())
        if self.fresh_combo.isEnabled():
            self._settings.setValue(_FRESH_DAYS_KEY, self.fresh_days_spin.value())
            self._settings.setValue(_FRESH_WEIGHT_KEY, self.fresh_choice())
        self._settings.setValue(_SOURCE_KEY, self.source())

    def _mix_in(self, step: style_blend.BlendStep) -> str:
        return self._describe(step.link) if step.link is not None else self.tr("Opens the set")

    def _describe(self, found: style_blend.Link) -> str:
        parts = []
        if found.ratio == 2.0:
            parts.append(self.tr("Double time"))
        elif found.ratio == 0.5:
            parts.append(self.tr("Half time"))
        if found.key_ok is True:
            parts.append(self.tr("keys match"))
        elif found.key_ok is False:
            parts.append(self.tr("⚠ key clash"))
        else:
            parts.append(self.tr("key unknown"))
        text = ", ".join(parts)
        return text[:1].upper() + text[1:]

    def _summarise(self) -> None:
        blend = self.blend
        assert blend is not None
        count = len(blend.steps)
        self.use_button.setEnabled(count > 0)
        self.another_button.setEnabled(count > 0)
        if count == 0:
            self.summary_label.setText(self.tr("No track of the first side has a BPM to start from."))
            return
        duration = set_prep.format_duration(blend.duration_seconds) + ("" if blend.duration_known else "+")
        text = self.tr("{count} track(s), {duration}, {switches} style switch(es).").format(
            count=count, duration=duration, switches=blend.switches
        )
        if self.fresh_choice() != "any":
            recent = self.recent()
            days = self.fresh_days_spin.value()
            again = sum(1 for path in blend.paths if path in recent)
            text += " " + (
                self.tr("{count} played in the last {days} days.").format(count=again, days=days)
                if again
                else self.tr("None played in the last {days} days.").format(days=days)
            )
        if len(blend.groups_used) < 2:
            text += " " + self.tr(
                "No track of the other side is within reach (same, half or double BPM): widen the BPM tolerance "
                "or tick more styles."
            )
        self.summary_label.setText(text)

    def tracks(self) -> list[str]:
        return self.blend.paths if self.blend else []


__all__ = ["StyleBlendDialog", "default_side", "style_label", "style_of"]
