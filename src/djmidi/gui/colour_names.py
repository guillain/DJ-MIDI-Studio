"""Colour names a DJ types in the colour chart ("vert clignotant", "bleu")
-> the colour shown for them in the app: a hex for drawings, a round icon for chips."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

# Colour words a DJ types in the colour chart (English, French, German) -> a swatch for the chip.
_SWATCHES = (
    (("red", "rouge", "rot"), "#e0342b"),
    (("orange",), "#f08a24"),
    (("amber", "ambre", "bernstein"), "#f5b31b"),
    (("yellow", "jaune", "gelb"), "#f2d22e"),
    (("green", "vert", "verte", "grün", "grun"), "#2fb350"),
    (("cyan", "turquoise", "türkis"), "#22c4d6"),
    (("blue", "bleu", "bleue", "blau"), "#2f6fe0"),
    (("purple", "violet", "violette", "lila", "mauve"), "#9147d9"),
    (("pink", "rose", "magenta"), "#e44fa8"),
    (("white", "blanc", "blanche", "weiß", "weiss"), "#f4f4f4"),
)


def swatch_hex(name: str) -> str | None:
    """The colour drawn for a colour name typed on the unit, or None when no word is known."""
    words = set(re.findall(r"[a-zà-ÿß]+", name.casefold()))
    return next((hex_colour for keys, hex_colour in _SWATCHES if words & set(keys)), None)


LIT = "#f5b31b"  # a light whose colour has no name yet: the emulator's amber


def light_colour(name: str | None) -> str:
    """The colour a lit control is drawn in: its named colour, else amber."""
    return (swatch_hex(name) if name else None) or LIT


def colour_swatch(name: str) -> QIcon | None:
    """A round swatch for a colour name typed on the unit ("vert clignotant" -> green), or None."""
    hex_colour = swatch_hex(name)
    if hex_colour is not None:
        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#555555"))
        painter.setBrush(QColor(hex_colour))
        painter.drawEllipse(1, 1, 12, 12)
        painter.end()
        return QIcon(pixmap)
    return None
