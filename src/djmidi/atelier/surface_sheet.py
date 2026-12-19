"""A Designer surface as a printable cheat sheet (one HTML page). Qt-free.

One section per layer that has functions (Normal, then SHIFT), one grid per
matrix of the surface (a control over several cells spans them): each cell shows
the control's name and, per deck, the function set in the Designer, on the
colour the DJ gave it; on the plain layer, a pad's sound and its colour when
pressed, with what a press does. Nothing else is said than what the surface holds.
"""

from __future__ import annotations

import html

from djmidi import function_names, sampler
from djmidi.atelier import surface as model
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_LAYER_TITLES = {
    "normal": QT_TRANSLATE_NOOP("SurfaceSheet", "Normal"),
    "shift": QT_TRANSLATE_NOOP("SurfaceSheet", "With SHIFT held"),
}
_DECK = QT_TRANSLATE_NOOP("SurfaceSheet", "Deck {deck}")
_NOTHING = QT_TRANSLATE_NOOP("SurfaceSheet", "No function set yet: give the controls a function in the Designer.")
_MATRIX = QT_TRANSLATE_NOOP("SurfaceSheet", "Matrix {number}")
_FOOTER = QT_TRANSLATE_NOOP("SurfaceSheet", "Made with DJ MIDI Studio · Designer")
_SOUND = QT_TRANSLATE_NOOP("SurfaceSheet", "♪ {name} · {mode}")
_PRESSED = QT_TRANSLATE_NOOP("SurfaceSheet", "When pressed · {mode}")
_MODES = {
    sampler.ONE_SHOT: QT_TRANSLATE_NOOP("SurfaceSheet", "Once"),
    sampler.LOOP: QT_TRANSLATE_NOOP("SurfaceSheet", "Until pressed again"),
    sampler.HOLD: QT_TRANSLATE_NOOP("SurfaceSheet", "While held"),
}

_STYLE = """
body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;margin:16px;color:#111;background:#fff}
h1{font-size:20px;margin:0 0 12px}h2{font-size:15px;margin:18px 0 8px}h3{font-size:12px;margin:12px 0 4px;color:#444}
table{border-collapse:separate;border-spacing:6px;table-layout:fixed;width:100%}
td{border:1px solid #bbb;border-radius:8px;vertical-align:top;padding:6px;height:64px;font-size:11px;word-wrap:break-word}
td.empty{border:1px dashed #ddd}
.name{font-weight:600;font-size:10px;color:#555;margin-bottom:3px}
.fn{margin:1px 0}.deck{color:#666}.press{margin:1px 0;color:#333}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;border:1px solid #888;vertical-align:-1px;margin-right:3px}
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


def _plays(control: model.SurfaceControl) -> bool:
    return control.lit and (control.sound is not None or bool(control.pressed_colour))


def layers_with_functions(surface: model.Surface) -> list[str]:
    """The layers to print: those with a function, and the plain one when pads play a sound or a pressed colour."""
    return [
        layer
        for layer in model.LAYERS
        if any(control.function(layer, deck) for control in surface.controls for deck in model.DECKS)
        or (layer == model.LAYERS[0] and any(_plays(control) for control in surface.controls))
    ]


def _press_lines(control: model.SurfaceControl, translate: Translate) -> list[str]:
    """Its sound and its colour when pressed, with what a press does (one mode for both)."""
    if not _plays(control):
        return []
    mode = translate(_MODES.get(control.mode, _MODES[sampler.HOLD]))
    lines = []
    if control.sound is not None:
        lines.append(f"<div class='press'>{html.escape(translate(_SOUND).format(name=control.sound.name, mode=mode))}</div>")
    if control.pressed_colour:
        lines.append(
            f"<div class='press'><span class='dot' style='background:{html.escape(control.pressed_colour)}'></span>"
            f"{html.escape(translate(_PRESSED).format(mode=mode))}</div>"
        )
    return lines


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
    titled = len(surface.panels) > 1
    for layer in layers:
        parts.append(f"<h2>{html.escape(translate(_LAYER_TITLES[layer]))}</h2>")
        for panel in surface.panels:
            controls = surface.controls_of(panel.id)
            if not controls:
                continue
            if titled:
                parts.append(f"<h3>{html.escape(panel.name or translate(_MATRIX).format(number=surface.panels.index(panel) + 1))}</h3>")
            parts.append("<table>")
            last_row = max(c.row + c.height - 1 for c in controls)  # no empty rows at the bottom
            covered: set[tuple[int, int]] = set()
            for row in range(last_row + 1):
                parts.append("<tr>")
                for column in range(panel.columns):
                    if (column, row) in covered:
                        continue
                    control = surface.at(column, row, panel.id)
                    if control is None:
                        parts.append("<td class='empty'></td>")
                        continue
                    covered |= control.cells()
                    lines = [
                        f"<div class='fn'><span class='deck'>{html.escape(translate(_DECK).format(deck=deck))}</span> "
                        f"{html.escape(_label(function, translate))}</div>"
                        for deck in model.DECKS
                        if (function := control.function(layer, deck)) is not None
                    ]
                    if layer == model.LAYERS[0]:
                        lines += _press_lines(control, translate)
                    span = (f" colspan='{control.width}'" if control.width > 1 else "") + (
                        f" rowspan='{control.height}'" if control.height > 1 else ""
                    )
                    parts.append(
                        f"<td{span} style='{_tint(control.colour)}'><div class='name'>{html.escape(control.name)}</div>"
                        + "".join(lines)
                        + "</td>"
                    )
                parts.append("</tr>")
            parts.append("</table>")
    parts.append(f"<footer>{html.escape(translate(_FOOTER))}</footer></body></html>\n")
    return "".join(parts)


__all__ = ["layers_with_functions", "to_html"]
