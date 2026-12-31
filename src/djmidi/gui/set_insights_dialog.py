"""Insights on one recorded set (`set_insights`): an overview (styles, what to check, the audio file), the
timeline with its gaps and tempos, every track, and the set next to another. Read-only; the only file it
writes is the report the DJ exports."""

from __future__ import annotations

import html
from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from djmidi import set_insights, user_paths
from djmidi.gui import help_texts, theme
from djmidi.gui.help_button import help_button
from djmidi.gui.translation import translator
from djmidi.gui.window_size import (
    fit_to_screen,
    keep_tab_titles_whole,
    keep_wrapped_text_visible,
    usable_minimum,
)
from djmidi.library.background import BackgroundReads
from djmidi.set_analysis import SetAnalysis
from djmidi.set_catalogue import SetEntry
from djmidi.set_insights import Facts, Play, Timeline

_LANE_H = 30
_AXIS_H = 22
_BPM_H = 70
_LEFT = 46
_PX_PER_MINUTE = 9


def _minutes(seconds: float) -> str:
    total = round(seconds / 60)
    return f"{total // 60} h {total % 60:02d}" if total >= 60 else f"{total} min"


def _table(headers: list[str], rows: Sequence[Sequence[str]], right: Sequence[int] = ()) -> QTableWidget:
    table = QTableWidget(len(rows), len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.verticalHeader().setVisible(False)
    for row, values in enumerate(rows):
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            if column in right:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, column, item)
    header = table.horizontalHeader()
    for column in range(len(headers)):
        header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
    header.setStretchLastSection(True)
    usable_minimum(table, 360, 140)
    return table


def _full_analysis(path: Path) -> SetAnalysis:
    """Every control of the recording counted (no top-N cut)."""
    from djmidi import set_analysis

    return set_analysis.analyse(set_analysis.load_set(path), limit=10_000)


def style_colour(index: int) -> QColor:
    """A colour per style, in the order the styles fill the set; the same style keeps its colour."""
    return QColor.fromHsv((index * 47 + 190) % 360, 150, 215 if theme.current_mode() == "dark" else 190)


class TimelineWidget(QWidget):
    """The set as lanes (one per deck) of coloured tracks, the gaps shaded and the tempo as a line under."""

    def __init__(self, line: Timeline, styles: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.line = line
        self.styles = list(styles)
        self.decks = sorted({s.deck for s in line.segments if s.deck is not None}) or [0]
        if any(s.deck is None for s in line.segments) and 0 not in self.decks:
            self.decks.insert(0, 0)
        self._has_bpm = any(s.bpm for s in line.segments)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(self._height())

    def _height(self) -> int:
        return _AXIS_H + len(self.decks) * _LANE_H + (_BPM_H if self._has_bpm else 0) + 8

    def sizeHint(self) -> QSize:
        return QSize(_LEFT + max(int(self.line.length_s / 60 * _PX_PER_MINUTE), 600) + 12, self._height())

    def _x(self, seconds: float) -> float:
        usable = max(self.width() - _LEFT - 12, 1)
        return _LEFT + usable * seconds / max(self.line.length_s, 1.0)

    def _lane(self, deck: int | None) -> int:
        return self.decks.index(deck if deck in self.decks else 0)

    def _segment_rect(self, segment) -> QRectF:
        top = _AXIS_H + self._lane(segment.deck) * _LANE_H + 3
        left, right = self._x(segment.start_s), self._x(segment.end_s)
        return QRectF(left, top, max(right - left, 2.0), _LANE_H - 6)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colours = theme.colors()
        muted = QColor(colours["hint_text"])
        small = QFont(self.font())
        small.setPointSizeF(max(small.pointSizeF() - 1.5, 7.0))
        painter.setFont(small)
        painter.setPen(muted)
        step = 10 if self.line.length_s <= 3 * 3600 else 30
        for minute in range(0, int(self.line.length_s / 60) + 1, step):
            x = self._x(minute * 60)
            painter.drawLine(int(x), _AXIS_H - 5, int(x), self.height() - 4)
            painter.drawText(int(x) + 3, 13, f"{minute}'")
        painter.setPen(Qt.PenStyle.NoPen)
        gap_colour = QColor(colours["accent"])
        gap_colour.setAlpha(40)
        for gap in self.line.gaps:
            painter.setBrush(gap_colour)
            painter.drawRect(QRectF(self._x(gap.start_s), _AXIS_H, self._x(gap.end_s) - self._x(gap.start_s), len(self.decks) * _LANE_H))
        for deck in self.decks:
            painter.setPen(muted)
            painter.drawText(4, _AXIS_H + self._lane(deck) * _LANE_H + 19, f"D{deck}" if deck else "?")
        painter.setPen(Qt.PenStyle.NoPen)
        for segment in self.line.segments:
            index = self.styles.index(segment.style) if segment.style in self.styles else len(self.styles)
            painter.setBrush(style_colour(index) if segment.style else QColor(colours["scroll_handle"]))
            rect = self._segment_rect(segment)
            painter.drawRoundedRect(rect, 4, 4)
            if rect.width() > 60:
                painter.setPen(QColor("#10151c"))
                painter.drawText(
                    rect.adjusted(4, 0, -2, 0),
                    int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                    self.fontMetrics().elidedText(segment.label, Qt.TextElideMode.ElideRight, int(rect.width()) - 8),
                )
                painter.setPen(Qt.PenStyle.NoPen)
        if self._has_bpm:
            self._paint_tempo(painter, QColor(colours["accent2"]), muted)

    def _paint_tempo(self, painter: QPainter, line_colour: QColor, muted: QColor) -> None:
        bpms = [(s, s.bpm) for s in self.line.segments if s.bpm]
        low, high = min(b for _, b in bpms), max(b for _, b in bpms)
        span = max(high - low, 10.0)
        top = _AXIS_H + len(self.decks) * _LANE_H + 12
        room = _BPM_H - 24

        def y(bpm: float) -> float:
            return top + room * (1 - (bpm - low) / span)

        painter.setPen(muted)
        painter.drawText(4, int(top) + 4, f"{high:.0f}")
        painter.drawText(4, int(top + room) + 4, f"{low:.0f}")
        pen = QPen(line_colour, 2)
        painter.setPen(pen)
        previous: tuple[float, float] | None = None
        for segment, bpm in bpms:
            point = ((self._x(segment.start_s) + self._x(segment.end_s)) / 2, y(bpm))
            if previous is not None:
                painter.drawLine(int(previous[0]), int(previous[1]), int(point[0]), int(point[1]))
            painter.drawEllipse(QPoint(int(point[0]), int(point[1])), 3, 3)
            previous = point

    def segment_at(self, pos: QPoint):
        for segment in self.line.segments:
            if self._segment_rect(segment).contains(pos.x(), pos.y()):
                return segment
        return None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        segment = self.segment_at(event.position().toPoint())
        if segment is None:
            QToolTip.hideText()
            return
        parts = [segment.label, f"{_minutes(segment.start_s)} → {_minutes(segment.end_s)}"]
        if segment.bpm:
            parts.append(f"{segment.bpm:.0f} BPM")
        if segment.style:
            parts.append(segment.style)
        QToolTip.showText(event.globalPosition().toPoint(), "\n".join(parts), self)


class SetInsightsDialog(QDialog):
    def __init__(
        self,
        entry: SetEntry,
        plays: Sequence[Play],
        events: Sequence[dict[str, object]],
        facts: Facts,
        previous: SetEntry | None = None,
        audio: Sequence[set_insights.AudioMatch] = (),
        others: Sequence[SetEntry] = (),
        facts_for: Callable[[Sequence[Play]], Facts] | None = None,
        parent: QWidget | None = None,
        analyse: Callable[[Path], SetAnalysis] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Set insights"))
        fit_to_screen(self, 980, 640)
        self.entry, self.plays, self.facts, self.audio = entry, list(plays), facts, list(audio)
        # The sets worth comparing with (a tracklist, not this one), the closest in time first.
        near = entry.started.timestamp() if entry.started else 0.0
        self._others = sorted(
            (o for o in others if o.name != entry.name and o.tracks != 0),
            key=lambda o: abs((o.started.timestamp() if o.started else 0.0) - near),
        )
        self._facts_for = facts_for
        self._analyse = analyse or _full_analysis
        self._analyses: dict[Path, SetAnalysis] = {}  # each recording read once
        self._controls_read: BackgroundReads[Path, SetAnalysis | None] | None = None
        self._controls_timer = QTimer(self)
        self._controls_timer.setInterval(200)
        self._controls_timer.timeout.connect(self._take_controls)
        self.finished.connect(self._stop_controls)
        self.alert_lines = set_insights.alerts(
            entry, previous, events, plays, facts, translator("SetInsights")
        )
        self.line = set_insights.timeline(plays, facts)
        self.shares = set_insights.style_shares(plays, facts)
        box = QVBoxLayout(self)

        top = QHBoxLayout()
        self.summary_label = QLabel(
            f"<b>{html.escape(entry.title)}</b><br>"
            + self.tr("{minutes} · {tracks} track(s)").format(
                minutes=_minutes(entry.duration_s) if entry.duration_s else "—", tracks=len(plays)
            )
        )
        self.summary_label.setWordWrap(True)
        top.addWidget(self.summary_label, 1)
        top.addWidget(help_button(self, *help_texts.SET_INSIGHTS), 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._overview_tab(), self.tr("Overview"))
        self.tabs.addTab(self._timeline_tab(), self.tr("Timeline"))
        self.tabs.addTab(self._tracks_tab(), self.tr("Tracks"))
        self.tabs.addTab(self._compare_tab(), self.tr("Compare"))
        keep_tab_titles_whole(self.tabs)
        box.addWidget(self.tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        self.report_button = QPushButton(self.tr("Export the report…"))
        self.report_button.setToolTip(self.tr("Writes this set on one page, as a Markdown file you choose."))
        self.report_button.clicked.connect(self.export_report)
        buttons.addButton(self.report_button, QDialogButtonBox.ButtonRole.ActionRole)
        box.addWidget(buttons)
        self.report_label = QLabel()
        self.report_label.setWordWrap(True)
        self.report_label.hide()
        box.addWidget(self.report_label)
        keep_wrapped_text_visible(self)

    # --- tabs ------------------------------------------------------------------

    def _scrolling(self, widget: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(widget)
        area.setFrameShape(QScrollArea.Shape.NoFrame)
        return area

    def _overview_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        lines: list[str] = []
        if self.shares:
            lines.append("<b>" + html.escape(self.tr("Styles")) + "</b>")
            lines += [f"• {html.escape(style)}: {round(share * 100)} %" for style, share in self.shares[:6]]
            lines.append(
                "<i>" + html.escape(self.tr("From the genre tag of each file, else the folder it is in.")) + "</i>"
            )
        else:
            lines.append(html.escape(self.tr("No style to show: the set has no track with a known folder or genre.")))
        lines += ["", "<b>" + html.escape(self.tr("To check")) + "</b>"]
        lines += [f"⚠ {html.escape(text)}" for text in self.alert_lines] or [
            "✓ " + html.escape(self.tr("Nothing to report."))
        ]
        lines += ["", "<b>" + html.escape(self.tr("Audio recording")) + "</b>"]
        lines += [
            "• "
            + html.escape(
                self.tr("{file}, {length}, starts at minute {at} of the recording").format(
                    file=match.path.name, length=_minutes(match.duration_s), at=round(match.offset_s / 60)
                )
            )
            for match in self.audio
        ] or [html.escape(self.tr("No audio recording of the DJ software found for this set."))]
        self.overview_label = QLabel("<br>".join(lines))
        self.overview_label.setWordWrap(True)
        self.overview_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.overview_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.overview_label)
        layout.addStretch(1)
        return self._scrolling(page)

    def _timeline_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        if not self.line.segments:
            layout.addWidget(QLabel(self.tr("This set has no track to draw.")))
            return page
        self.timeline_widget = TimelineWidget(self.line, [style for style, _ in self.shares])
        layout.addWidget(self._scrolling_horizontal(self.timeline_widget))
        legend = "  ".join(
            f'<span style="color:{style_colour(i).name()}">■</span> {html.escape(style)}'
            for i, (style, _) in enumerate(self.shares[:8])
        )
        if legend:
            label = QLabel(legend)
            label.setWordWrap(True)
            layout.addWidget(label)
        if self.line.gaps:
            gaps = _table(
                [self.tr("At minute"), self.tr("Nothing playing for")],
                [[str(round(gap.start_s / 60)), _minutes(gap.length_s)] for gap in self.line.gaps],
                right=(0, 1),
            )
            gaps.setMaximumHeight(34 + 30 * min(len(self.line.gaps), 8))
            self.gaps_table = gaps
            layout.addWidget(QLabel(self.tr("Gaps in the mix")))
            layout.addWidget(gaps)
            layout.addStretch(1)
        else:
            layout.addWidget(QLabel(self.tr("No gap: a track was playing the whole set.")))
            layout.addStretch(1)
        return page

    def _scrolling_horizontal(self, widget: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidget(widget)
        area.setWidgetResizable(True)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFixedHeight(widget.minimumHeight() + 24)
        return area

    def _tracks_tab(self) -> QWidget:
        rows = []
        for play, segment in zip(self.plays, self.line.segments, strict=True):  # one segment per play, in order
            facts = self.facts(play.path) if play.path else None
            rows.append(
                [
                    str(round(segment.start_s / 60)),
                    str(segment.deck) if segment.deck is not None else "—",
                    segment.label,
                    f"{segment.bpm:.0f}" if segment.bpm else "—",
                    (facts.key if facts and facts.key else "—"),
                    segment.style or "—",
                ]
            )
        self.tracks_table = _table(
            [self.tr("Minute"), self.tr("Deck"), self.tr("Track"), self.tr("BPM"), self.tr("Key"), self.tr("Style")],
            rows,
            right=(0, 1, 3),
        )
        if not rows:
            page = QWidget()
            QVBoxLayout(page).addWidget(QLabel(self.tr("This set has no track recorded.")))
            return page
        return self.tracks_table

    def _compare_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel(self.tr("Compare with:")))
        self.compare_combo = QComboBox()
        for other in self._others:
            self.compare_combo.addItem(f"{other.title} ({other.started:%Y-%m-%d})" if other.started else other.title, other.name)
        row.addWidget(self.compare_combo, 1)
        layout.addLayout(row)
        self.compare_host = QVBoxLayout()
        layout.addLayout(self.compare_host, 1)
        if not self._others:
            layout.addWidget(QLabel(self.tr("There is no other set to compare with yet.")))
        else:
            self.compare_combo.currentIndexChanged.connect(self._show_comparison)
            self._show_comparison()
        return page

    def _show_comparison(self, *_ignored: object) -> None:
        while self.compare_host.count():
            item = self.compare_host.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        other = next((o for o in self._others if o.name == self.compare_combo.currentData()), None)
        if other is None:
            return
        other_plays = set_insights.load_plays(other.path)
        other_facts = self._facts_for(other_plays) if self._facts_for else set_insights.no_facts
        result = set_insights.compare(
            (self.entry.title, self.plays, self.entry.duration_s), (other.title, other_plays, other.duration_s), self.facts
        )
        # the other set's tempo needs its own facts: summarise it again with them
        b = set_insights.summarise(other.title, other_plays, other_facts, other.duration_s)

        def minutes(value: float | None) -> str:
            return f"{value:.1f} min" if value else "—"

        def bpm(value: float | None) -> str:
            return f"{value:.0f}" if value else "—"

        def styles(summary: set_insights.SetSummary) -> str:
            return ", ".join(f"{style} {round(share * 100)} %" for style, share in summary.styles[:3]) or "—"

        a = result.a
        rows = [
            [self.tr("Length"), _minutes(a.duration_s) if a.duration_s else "—", _minutes(b.duration_s) if b.duration_s else "—"],
            [self.tr("Tracks"), str(a.tracks), str(b.tracks)],
            [self.tr("Time per track"), minutes(a.minutes_per_track), minutes(b.minutes_per_track)],
            [self.tr("Average tempo"), bpm(a.mean_bpm), bpm(b.mean_bpm)],
            [self.tr("Gaps in the mix"), str(a.gaps), str(b.gaps)],
            [self.tr("Main styles"), styles(a), styles(b)],
        ]
        self.compare_table = _table(["", self.entry.title, other.title], rows)
        self.compare_host.addWidget(self.compare_table, 1)
        self.compare_label = QLabel(
            self.tr("{common} track(s) in both sets, {only_a} only in this one, {only_b} only in the other.").format(
                common=len(result.common), only_a=result.only_a, only_b=result.only_b
            )
        )
        self.compare_label.setWordWrap(True)
        self.compare_host.addWidget(self.compare_label)
        if result.common:
            self.common_table = _table(
                [self.tr("Track in both"), self.tr("Plays here"), self.tr("Plays in the other")],
                [[label, str(x), str(y)] for label, x, y in result.common[:50]],
                right=(1, 2),
            )
            self.compare_host.addWidget(self.common_table, 1)
        controls_row = QHBoxLayout()
        self.controls_button = QPushButton(self.tr("Compare the controls used"))
        self.controls_button.setToolTip(
            self.tr("Reads both recordings in full (a few seconds each) and lists each control with how often it was used.")
        )
        self.controls_button.clicked.connect(lambda: self.compare_controls(other))
        self.controls_label = QLabel()
        self.controls_label.setWordWrap(True)
        controls_row.addWidget(self.controls_button)
        controls_row.addWidget(self.controls_label, 1)
        holder = QWidget()
        holder.setLayout(controls_row)
        self.compare_host.addWidget(holder)
        self.controls_table: QTableWidget | None = None
        if self.entry.path in self._analyses and other.path in self._analyses:
            self.compare_controls(other)

    # --- the controls used, from both recordings read in full --------------------------------------

    def compare_controls(self, other: SetEntry) -> None:
        """Reads what isn't read yet on a background thread, then shows the table."""
        self._stop_controls()
        self._controls_other = other
        missing = [path for path in (self.entry.path, other.path) if path not in self._analyses]
        if not missing:
            self._show_controls()
            return
        self.controls_button.setEnabled(False)
        self.controls_label.setText(self.tr("Reading both recordings…"))

        def read(path: Path) -> SetAnalysis | None:
            try:
                return self._analyse(path)
            except (OSError, ValueError):
                return None

        self._controls_read = BackgroundReads(missing, read).start()
        self._controls_timer.start()

    def _take_controls(self) -> None:
        reads = self._controls_read
        if reads is None:
            return
        while (found := reads.next_result(0)) is not None:
            path, analysis = found
            if analysis is not None:
                self._analyses[path] = analysis
        if reads.finished:
            self._controls_timer.stop()
            self._controls_read = None
            self._show_controls()

    def _stop_controls(self, *_ignored: object) -> None:
        if self._controls_read is not None:
            self._controls_read.stop()
            self._controls_read = None
        self._controls_timer.stop()

    def _show_controls(self) -> None:
        other = self._controls_other
        here, there = self._analyses.get(self.entry.path), self._analyses.get(other.path)
        self.controls_button.setEnabled(True)
        if here is None or there is None:
            self.controls_label.setText(self.tr("A recording couldn't be read."))
            return
        rows = set_insights.compare_controls(here, there)
        if not rows:
            self.controls_label.setText(self.tr("No control was used in either set."))
            return
        only_here = sum(1 for row in rows if not row.there)
        only_there = sum(1 for row in rows if not row.here)
        self.controls_label.setText(
            self.tr("{only_here} control(s) used only in this set, {only_there} only in the other.").format(
                only_here=only_here, only_there=only_there
            )
        )
        if self.controls_table is not None:
            self.controls_table.deleteLater()
        self.controls_table = _table(
            [self.tr("Control"), self.tr("Uses here"), self.tr("Uses in the other")],
            [[row.name, str(row.here), str(row.there)] for row in rows],
            right=(1, 2),
        )
        self.compare_host.addWidget(self.controls_table, 1)

    # --- the report ----------------------------------------------------------------

    def report_text(self) -> str:
        return set_insights.report_markdown(
            self.entry, self.plays, self.facts, self.alert_lines, self.audio, translator("SetReport")
        )

    def export_report(self, path: Path | None = None) -> Path | None:
        if path is None:
            start = user_paths.subfolder(user_paths.EXPORTS) / f"{self.entry.name}.md"
            chosen, _filter = QFileDialog.getSaveFileName(
                self, self.tr("Export the set report"), str(start), self.tr("Markdown files (*.md)")
            )
            if not chosen:
                return None
            path = Path(chosen)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.report_text(), encoding="utf-8")
        except OSError as exc:
            self.report_label.setText(self.tr("Couldn't write the report: {error}").format(error=exc))
            self.report_label.show()
            return None
        self.report_label.setText(self.tr("Report written to {path}").format(path=str(path)))
        self.report_label.show()
        return path


__all__ = ["SetInsightsDialog", "TimelineWidget", "style_colour"]
