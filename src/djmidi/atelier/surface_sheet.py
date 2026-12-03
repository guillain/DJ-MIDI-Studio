"""A Designer surface as a printable cheat sheet (one HTML page). Qt-free.

One grid per layer that has functions (Normal, then SHIFT): each cell shows
the control's name and, per deck, the function set in the Designer, on the
colour the DJ gave it. Nothing else is said than what the surface holds.
"""

from __future__ import annotations

import html

from djmidi import function_names
from djmidi.atelier import surface as model
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_LAYER_TITLES = {
    "normal": QT_TRANSLATE_NOOP("SurfaceSheet", "Normal"),
    "shift": QT_TRANSLATE_NOOP("SurfaceSheet", "With SHIFT held"),
}
_DECK = QT_TRANSLATE_NOOP("SurfaceSheet", "Deck {deck}")
_NOTHING = QT_TRANSLATE_NOOP("SurfaceSheet", "No function set yet: give the controls a function in the Designer.")
_FOOTER = QT_TRANSLATE_NOOP("SurfaceSheet", "Made with DJ MIDI Studio · Designer")

_STYLE = """
body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;margin:16px;color:#111;background:#fff}
h1{font-size:20px;margin:0 0 12px}h2{font-size:15px;margin:18px 0 8px}
table{border-collapse:separate;border-spacing:6px;table-layout:fixed;width:100%}
td{border:1px solid #bbb;border-radius:8px;vertical-align:top;padding:6px;height:64px;font-size:11px;word-wrap:break-word}
td.empty{border:1px dashed #ddd}
.name{font-weight:600;font-size:10px;color:#555;margin-bottom:3px}
.fn{margin:1px 0}.deck{color:#666}
footer{margin-top:16px;font-size:10px;color:#888}
@media print{body{margin:0}h2{break-after:avoid}table{break-inside:avoid}}
"""


def _label(function: model.Function, translate: Translate) -> str:
    slot = str(function.slot) if function.slot or function.tag == "cue_point" else None
    return function_names.function_label(function.tag, slot, translate)


def _tint(colour: str) -> str:
    """The control's colour, light enough to print text on."""
    if not colour or colour.casefold() == "#ffffff":  # white: invisible on paper, keep the plain cell
        return ""
    return f"background:{colour}33;border-color:{colour}"


def layers_with_functions(surface: model.Surface) -> list[str]:
    return [
        layer
        for layer in model.LAYERS
        if any(control.function(layer, deck) for control in surface.controls for deck in model.DECKS)
    ]


def to_html(surface: model.Surface, translate: Translate = untranslated) -> str:
    """The whole page."""
    title = html.escape(surface.name)
    parts = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>{title}</title><style>{_STYLE}</style></head><body><h1>{title}</h1>",
    ]
    layers = layers_with_functions(surface)
    if not layers:
        parts.append(f"<p>{html.escape(translate(_NOTHING))}</p>")
    for layer in layers:
        parts.append(f"<h2>{html.escape(translate(_LAYER_TITLES[layer]))}</h2><table>")
        last_row = max(control.row for control in surface.controls)  # no empty rows at the bottom
        for row in range(last_row + 1):
            parts.append("<tr>")
            for column in range(surface.columns):
                control = surface.at(column, row)
                if control is None:
                    parts.append("<td class='empty'></td>")
                    continue
                lines = [
                    f"<div class='fn'><span class='deck'>{html.escape(translate(_DECK).format(deck=deck))}</span> "
                    f"{html.escape(_label(function, translate))}</div>"
                    for deck in model.DECKS
                    if (function := control.function(layer, deck)) is not None
                ]
                parts.append(
                    f"<td style='{_tint(control.colour)}'><div class='name'>{html.escape(control.name)}</div>"
                    + "".join(lines)
                    + "</td>"
                )
            parts.append("</tr>")
        parts.append("</table>")
    parts.append(f"<footer>{html.escape(translate(_FOOTER))}</footer></body></html>\n")
    return "".join(parts)


__all__ = ["layers_with_functions", "to_html"]
