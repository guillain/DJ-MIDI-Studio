"""My looks: the DJ makes their own look for the live tools and the virtual controllers (`djmidi.looks`).

Six colours, a preview that is a small machine drawn with them, Save. A saved look joins Preferences → Look →
Live tools and the Designer's Skin list at once (`machine.set_custom_looks`)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QCoreApplication, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from djmidi import looks, user_paths
from djmidi.gui import help_texts, machine
from djmidi.gui.action_groups import FlowLayout
from djmidi.gui.help_button import help_button
from djmidi.gui.window_size import fit_to_screen, keep_wrapped_text_visible


def _folder():
    return user_paths.subfolder(looks.FOLDER)


class LookPreview(QWidget):
    """A small machine drawn with a look's colours: a faceplate, its name, a screen and three keys."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.colours: dict[str, str] = looks.tokens(looks.STARTS[0][1])
        self.name = ""
        self.setMinimumSize(240, 132)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_look(self, look: looks.CustomLook) -> None:
        self.colours = looks.tokens(look)
        self.name = look.name
        self.update()

    def sizeHint(self):
        size = super().sizeHint()
        size.setWidth(360)
        size.setHeight(150)
        return size

    def paintEvent(self, _event) -> None:
        c = self.colours
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        machine.paint_plate(painter, rect, c, True)
        font = QFont(self.font())
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        painter.setFont(font)
        painter.setPen(QColor(c["engrave"]))
        title = (self.name or QCoreApplication.translate("LookEditor", "My look")).upper()
        painter.drawText(QRectF(22, 8, rect.width() - 44, 22), Qt.AlignmentFlag.AlignVCenter, title)
        screen = QRectF(22, 36, rect.width() - 44, 52)
        glass = QLinearGradient(0, screen.top(), 0, screen.bottom())
        glass.setColorAt(0, QColor(c["lcd_bg2"]))
        glass.setColorAt(1, QColor(c["lcd_bg"]))
        painter.setPen(QPen(QColor(c["face_edge"]), 1.5))
        painter.setBrush(glass)
        painter.drawRoundedRect(screen, 6, 6)
        digits = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        digits.setPointSize(18)
        digits.setBold(True)
        painter.setFont(digits)
        painter.setPen(QColor(c["lcd_text"]))
        painter.drawText(screen.adjusted(12, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter, "124.0 BPM")
        painter.setPen(QColor(c["lcd_dim"]))
        painter.setFont(self.font())
        painter.drawText(screen.adjusted(12, 0, -12, -4), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, "● 1 2 3 4")
        width = (rect.width() - 44 - 16) / 3
        labels = (
            QCoreApplication.translate("LookEditor", "PLAY"),
            QCoreApplication.translate("LookEditor", "REC"),
            QCoreApplication.translate("LookEditor", "MUTE"),
        )
        key_font = QFont(self.font())  # every word whole on its key: smaller on a small preview
        while key_font.pointSizeF() > 6 and max(
            QFontMetricsF(key_font).horizontalAdvance(text) for text in labels
        ) > width - 8:
            key_font.setPointSizeF(key_font.pointSizeF() - 0.5)
        painter.setFont(key_font)
        for index, text in enumerate(labels):
            key = QRectF(22 + index * (width + 8), 98, width, 28)
            side = QLinearGradient(0, key.top(), 0, key.bottom())
            side.setColorAt(0, QColor(c["key_top"]))
            side.setColorAt(1, QColor(c["key_bottom"]))
            painter.setPen(QPen(QColor(c["key_edge"]), 1.2))
            painter.setBrush(side)
            painter.drawRoundedRect(key, 6, 6)
            painter.setPen(QColor(c["key_text"]))
            painter.drawText(key, Qt.AlignmentFlag.AlignCenter, text)
        painter.end()


class LookEditor(QDialog):
    """Make, change or delete the DJ's own looks. `saved(look_id)` after a save, `deleted()` after a delete."""

    saved = Signal(str)
    deleted = Signal()

    def __init__(self, parent: QWidget | None = None, look_id: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("My looks"))
        intro = QLabel(
            self.tr(
                "Pick six colours and your live tools and virtual controllers wear them. "
                "Start from a ready-made look, then change what you like."
            )
        )
        intro.setWordWrap(True)
        self.looks = QComboBox()
        self.looks.setToolTip(self.tr("A new look, or one of yours to change"))
        self.start = QComboBox()
        for label, start in looks.STARTS:
            self.start.addItem(QCoreApplication.translate("Looks", label), start)
        self.start.insertSeparator(self.start.count())  # the library: finishes seen on DJ gear
        for _slug, label, start in looks.LIBRARY:
            self.start.addItem(QCoreApplication.translate("Looks", label), start)
        self.start.setToolTip(self.tr("The colours a new look starts with"))
        self.start.currentIndexChanged.connect(self._on_start)
        self.name = QLineEdit()
        self.name.setPlaceholderText(self.tr("Its name, e.g. My red sampler"))
        self.name.textChanged.connect(self._on_name)
        self.swatches: dict[str, QPushButton] = {}
        form = QFormLayout()
        form.addRow(self.tr("Look:"), self.looks)
        form.addRow(self.tr("Start from:"), self.start)
        form.addRow(self.tr("Name:"), self.name)
        colours = FlowLayout()
        for key in looks.COLOURS:
            swatch = self.swatches[key] = QPushButton(QCoreApplication.translate("Looks", looks.COLOUR_LABELS[key]))
            swatch.setToolTip(self.tr("Choose this colour"))
            swatch.clicked.connect(lambda _checked=False, k=key: self._pick(k))
            colours.addWidget(swatch)
        self.preview = LookPreview()
        self.save_button = QPushButton(self.tr("Save this look"))
        self.save_button.setDefault(True)
        self.save_button.setToolTip(self.tr("Keeps it in your Looks folder and offers it in Preferences and the Designer"))
        self.save_button.clicked.connect(self.save)
        self.delete_button = QPushButton(self.tr("Delete this look"))
        self.delete_button.setToolTip(self.tr("Removes this look; what wore it goes back to Machines"))
        self.delete_button.clicked.connect(self.delete)
        self.export_button = QPushButton(self.tr("Export this look…"))
        self.export_button.setToolTip(self.tr("Saves a copy of this look as a file, to give to another DJ"))
        self.export_button.clicked.connect(lambda: self.export_look())
        self.import_button = QPushButton(self.tr("Import a look…"))
        self.import_button.setToolTip(self.tr("Adds a look another DJ gave you (a .json file)"))
        self.import_button.clicked.connect(lambda: self.import_look())
        self.propose_button = QPushButton(self.tr("Propose for the library…"))
        self.propose_button.setToolTip(
            self.tr("Opens a pre-filled issue on the project's page with this look: nothing is sent until you submit it")
        )
        self.propose_button.clicked.connect(lambda: self.propose_look())
        close = QPushButton(self.tr("Close"))
        close.clicked.connect(self.accept)
        self.status = QLabel()
        self.status.setWordWrap(True)
        buttons = FlowLayout()
        for button in (
            self.save_button, self.delete_button, self.export_button, self.import_button, self.propose_button, close
        ):
            buttons.addWidget(button)

        content = QWidget()
        layout = QVBoxLayout(content)
        top = QHBoxLayout()
        top.addWidget(intro, 1)
        top.addWidget(help_button(self, *help_texts.MY_LOOKS), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        layout.addLayout(form)
        layout.addLayout(colours)
        layout.addWidget(self.preview)
        layout.addWidget(self.status)
        layout.addLayout(buttons)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.draft = looks.STARTS[0][1]
        self._fill_looks(look_id)
        self.looks.currentIndexChanged.connect(self._on_look)
        self._on_look()
        fit_to_screen(self, 520, 520)
        keep_wrapped_text_visible(self)

    # --- which look ---------------------------------------------------------------

    def _fill_looks(self, look_id: str = "") -> None:
        self.looks.blockSignals(True)
        self.looks.clear()
        self.looks.addItem(self.tr("New look"), None)
        for custom in machine.custom_looks():
            self.looks.addItem(custom.name, custom)
        for index in range(1, self.looks.count()):
            if self.looks.itemData(index).id == look_id:
                self.looks.setCurrentIndex(index)
        self.looks.blockSignals(False)

    def _on_look(self, _index: int = 0) -> None:
        custom = self.looks.currentData()
        self.start.setEnabled(custom is None)
        self.delete_button.setEnabled(custom is not None)
        self.export_button.setEnabled(custom is not None)
        self.propose_button.setEnabled(custom is not None)
        if custom is None:
            self.draft = self.start.currentData()
            self.name.setText("")
        else:
            self.draft = custom
            self.name.setText(custom.name)
        self._show()

    def _on_start(self, _index: int) -> None:
        if self.looks.currentData() is None:
            self.draft = looks.CustomLook(self.name.text(), *(self.start.currentData().colour(k) for k in looks.COLOURS))
            self._show()

    def _on_name(self, text: str) -> None:
        self.draft = self.draft.with_colour("name", text)
        self.save_button.setEnabled(bool(text.strip()))
        self.preview.set_look(self.draft)

    # --- colours ------------------------------------------------------------------

    def _pick(self, key: str) -> None:
        colour = QColorDialog.getColor(QColor(self.draft.colour(key)), self, self.tr("Choose a colour"))
        if colour.isValid():
            self.set_colour(key, colour.name())

    def set_colour(self, key: str, value: str) -> None:
        self.draft = self.draft.with_colour(key, value.lower())
        self._show()

    def _show(self) -> None:
        for key, swatch in self.swatches.items():
            colour = QColor(self.draft.colour(key))
            ink = "#000000" if looks.lightness(colour.name()) > 0.55 else "#ffffff"
            swatch.setStyleSheet(
                f"QPushButton {{ background: {colour.name()}; color: {ink}; border: 1px solid #808080; }}"
            )
        self.save_button.setEnabled(bool(self.name.text().strip()))
        self.preview.set_look(self.draft.with_colour("name", self.name.text()))

    # --- save, delete -------------------------------------------------------------

    def save(self) -> None:
        name = self.name.text().strip()
        if not name:
            return
        saved = looks.save(_folder(), self.draft.with_colour("name", name))
        machine.load_custom_looks()
        self._fill_looks(saved.id)
        self._on_look()
        self.status.setText(self.tr("Saved: {name} is in Preferences → Look and the Designer's Look list.").format(name=name))
        self.saved.emit(saved.id)

    def export_look(self, path: Path | None = None) -> Path | None:
        """Export the look picked (the file dialog opens in Exports when no `path` is given)."""
        custom = self.looks.currentData()
        if custom is None:
            return None
        if path is None:
            default = user_paths.subfolder(user_paths.EXPORTS) / f"{custom.file or 'look'}.json"
            chosen, _ = QFileDialog.getSaveFileName(self, self.tr("Export this look"), str(default), self.tr("Looks (*.json)"))
            if not chosen:
                return None
            path = Path(chosen)
        try:
            looks.export(custom, path)
        except OSError as exc:
            self.status.setText(self.tr("Could not export: {error}").format(error=exc))
            return None
        self.status.setText(self.tr("Exported to {path}: give this file to another DJ.").format(path=path))
        return path

    def propose_look(self, open_url=None) -> str:
        """The look picked proposed for the library: a pre-filled issue in the browser (the DJ submits it)."""
        custom = self.looks.currentData()
        if custom is None:
            return ""
        url = looks.library_issue_url(custom)
        if open_url is None:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            open_url = lambda link: QDesktopServices.openUrl(QUrl(link))
        open_url(url)
        self.status.setText(
            self.tr("Your browser opens the proposal for {name}: say what inspired it, then submit it.").format(
                name=custom.name
            )
        )
        return url

    def import_look(self, path: Path | None = None) -> looks.CustomLook | None:
        """Import a look from a file another DJ gave (the file dialog when no `path` is given)."""
        if path is None:
            chosen, _ = QFileDialog.getOpenFileName(
                self, self.tr("Import a look"), str(user_paths.workspace_dir()), self.tr("Looks (*.json)")
            )
            if not chosen:
                return None
            path = Path(chosen)
        added = looks.import_file(_folder(), path)
        if added is None:
            self.status.setText(self.tr("This file is not a look."))
            return None
        machine.load_custom_looks()
        self._fill_looks(added.id)
        self._on_look()
        self.status.setText(self.tr("Imported: {name} is now one of your looks.").format(name=added.name))
        self.saved.emit(added.id)
        return added

    def delete(self) -> None:
        custom = self.looks.currentData()
        if custom is None:
            return
        looks.delete(_folder(), custom)
        machine.load_custom_looks()
        self._fill_looks()
        self._on_look()
        self.status.setText(self.tr("Deleted: {name}.").format(name=custom.name))
        self.deleted.emit()


# the usual board's colours (machine.USUAL_BOARD), drawn as a machine for the gallery's first card
_USUAL = looks.CustomLook("", "#1d2128", "#aab3bf", "#161a20", "#e9edf2", "#2a2f38", "#e9edf2")


class LookGallery(QDialog):
    """The library of looks as pictures: each finish drawn as a small machine with its name, one click to use
    it (`picked(look id)`); the DJ's own looks follow, then the usual one when the caller offers it."""

    picked = Signal(str)

    def __init__(
        self, parent: QWidget | None = None, current: str = "", usual: str = "", offer_controllers: bool = False
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Library of looks"))
        # the live tools' look, offered to the controllers drawn in the Designer too: one look everywhere
        self.dress_controllers = QCheckBox(self.tr("Also dress my drawn controllers (Designer)"))
        self.dress_controllers.setToolTip(self.tr("Every controller drawn in the Designer wears the look you click"))
        self.dress_controllers.setVisible(offer_controllers)
        intro = QLabel(self.tr("Looks inspired by the finishes of DJ gear, and yours: click one to use it."))
        intro.setWordWrap(True)
        cards = QWidget()
        flow = FlowLayout(cards)
        self.cards: dict[str, QPushButton] = {}
        entries: list[tuple[str, str, looks.CustomLook | None]] = []
        if usual:
            entries.append(("", usual, None))
        for look in machine.library_looks() + [
            machine.LOOKS[custom.id] for custom in machine.custom_looks() if custom.id in machine.LOOKS
        ]:
            entries.append((look.id, look.shown_label(), look.custom))
        for look_id, label, custom in entries:
            card = QPushButton()
            card.setCheckable(True)
            card.setChecked(look_id == current)
            card.setToolTip(self.tr("Use {name}").format(name=label))
            card.setAccessibleName(label)
            box = QVBoxLayout(card)
            box.setContentsMargins(6, 6, 6, 6)
            preview = LookPreview()
            preview.setFixedSize(212, 134)
            preview.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            preview.set_look(custom if custom is not None else _USUAL)
            preview.name = "DJ MIDI Studio"  # its own name goes under it, whole
            box.addWidget(preview)
            name = QLabel(label)
            name.setWordWrap(True)
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            box.addWidget(name)
            card.setFixedSize(228, 194)
            card.setObjectName("lookCard")
            card.clicked.connect(lambda _checked=False, look_id=look_id: self._pick(look_id))
            flow.addWidget(card)
            self.cards[look_id] = card
        accent = machine.look_colours()["accent"]
        cards.setStyleSheet(  # the look in use: framed in the accent colour
            f"QPushButton#lookCard:checked {{ border: 3px solid {accent}; border-radius: 10px; }}"
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(cards)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(intro, 1)
        top.addWidget(help_button(self, *help_texts.LOOK_LIBRARY), 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        layout.addWidget(self.dress_controllers)
        layout.addWidget(scroll, 1)
        fit_to_screen(self, 760, 620)
        keep_wrapped_text_visible(self)

    def _pick(self, look_id: str) -> None:
        for key, card in self.cards.items():
            card.setChecked(key == look_id)
        self.picked.emit(look_id)
        self.accept()
