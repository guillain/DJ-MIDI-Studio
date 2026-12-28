"""What one control does, from three sources (Studio phase 2, #804), Qt-free and read-only.

- **The controller itself**: what the unit does with the control whatever the software (its deck switch from
  `deck_layers.SWITCH_MESSAGES`, its SHIFT button). Only what a capture or the maker's list shows.
- **The DJ software**: the functions the DJ's Serato DJ Pro mapping (the preset Serato has loaded, else the files
  named after the controller) binds to the control's message, with the layer (SHIFT case) they sit in.
- **This app**: the macros its press fires.

Nothing is guessed: a source that says nothing about the control gives no line.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from djmidi.atelier.features import NOTE, Feature
from djmidi.deck_layers import SWITCH_MESSAGES
from djmidi.function_names import function_label
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated
from djmidi.model import iter_bindings
from djmidi.parser import parse_file

DECK_SWITCH = QT_TRANSLATE_NOOP("FunctionMap", "Switches this side to deck {deck}")
SHIFT = QT_TRANSLATE_NOOP("FunctionMap", "Held: the other controls send their SHIFT layer")
ON_DECK = QT_TRANSLATE_NOOP("FunctionMap", "{function} · deck {deck}")
IN_LAYER = QT_TRANSLATE_NOOP("FunctionMap", "{function} (with {layer})")
MACRO = QT_TRANSLATE_NOOP("FunctionMap", "Fires the macro {macro}")
BUILT_IN = QT_TRANSLATE_NOOP(
    "FunctionMap", "Not in your mapping file; Serato's own support for the {controller} may still use it (not readable)."
)

_PARSED: dict[Path, tuple[float, object]] = {}  # a 16,000-line mapping is read once per change


@dataclass
class FunctionRoles:
    controller: list[str] = field(default_factory=list)
    software: list[str] = field(default_factory=list)
    software_file: str = ""  # the mapping the software lines come from
    app: list[str] = field(default_factory=list)
    # The DJ software drives this controller with its own built-in mapping, which no file shows (Serato DJ Pro
    # and the XDJ-XZ: CUE and PLAY work without a line in the XML): a control can't be called free.
    built_in: bool = False

    @property
    def free(self) -> bool:
        """Nothing does anything with the control: free for a macro, a sound or a function."""
        return not (self.controller or self.software or self.app or self.built_in)


def _event_type(feature: Feature) -> str:
    return "Note On" if feature.input.kind == NOTE else "Control Change"


def controller_roles(feature: Feature, translate: Translate = untranslated) -> list[str]:
    roles = []
    switch = SWITCH_MESSAGES.get(feature.controller)
    if switch == (_event_type(feature), feature.input.number) and 1 <= feature.input.channel <= 4:
        roles.append(translate(DECK_SWITCH).format(deck=feature.input.channel))
    if feature.kind in ("button", "pad") and feature.name.strip().upper() == "SHIFT":
        roles.append(translate(SHIFT))
    return roles


def _parsed(path: Path):
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return None
    cached = _PARSED.get(path)
    if cached is None or cached[0] != stamp:
        try:
            cached = _PARSED[path] = (stamp, parse_file(path))
        except Exception:  # noqa: BLE001 - an unreadable mapping says nothing
            return None
    return cached[1]


def software_roles(feature: Feature, mapping: Path | None, translate: Translate = untranslated) -> list[str]:
    """The Serato functions `mapping` binds to the control's message (clicks only; lights are outputs)."""
    config = _parsed(mapping) if mapping is not None else None
    if config is None:
        return []
    channel, number, event_type = str(feature.input.channel), str(feature.input.number), _event_type(feature)
    roles: list[str] = []
    for control in config.controls:
        if (control.channel, control.event_type, control.control) != (channel, event_type, number):
            continue
        for userio, case in iter_bindings(control):
            if userio.event != "click":
                continue
            layer = case.describe() if case is not None else ""
            for mapping_element in userio.mappings:
                text = function_label(mapping_element.tag, mapping_element.slot_id, translate)
                if mapping_element.deck_id and mapping_element.deck_id != "0":
                    text = translate(ON_DECK).format(function=text, deck=mapping_element.deck_id)
                if layer:
                    text = translate(IN_LAYER).format(function=text, layer=layer)
                if text not in roles:  # the 10x copies of a Serato file
                    roles.append(text)
    return roles


def app_roles(feature: Feature, macros: Iterable, ports: Sequence[str] = (), translate: Translate = untranslated) -> list[str]:
    """The macros the control fires (a trigger learned on another port doesn't count)."""
    roles = []
    event_type = _event_type(feature)
    for macro in macros:
        for trigger in getattr(macro, "triggers", ()):
            same = (trigger.event_type, int(trigger.channel), int(trigger.data1)) == (
                event_type, feature.input.channel, feature.input.number
            )
            if same and (not trigger.port or not ports or trigger.port in ports):
                roles.append(translate(MACRO).format(macro=macro.name))
                break
    return roles


def roles(
    feature: Feature,
    *,
    mapping: Path | None = None,
    macros: Iterable = (),
    ports: Sequence[str] = (),
    translate: Translate = untranslated,
) -> FunctionRoles:
    software = software_roles(feature, mapping, translate)
    built_in = "serato" in _supported_software(feature.controller)
    if built_in and not software:
        software = [translate(BUILT_IN).format(controller=feature.controller)]
    return FunctionRoles(
        controller_roles(feature, translate),
        software,
        mapping.stem if mapping is not None else "",
        app_roles(feature, macros, ports, translate),
        built_in,
    )


def _supported_software(controller: str) -> tuple[str, ...]:
    from djmidi.catalog import get_definition

    try:
        return tuple(get_definition(controller).supported_software)
    except (KeyError, ValueError):
        return ()


def loaded_mapping(folder: Path, preset: str | None, controller: str, files: Sequence[Path] = ()) -> Path | None:
    """The mapping Serato has loaded (`preset`, from its preferences), else the first file named after the
    controller (`startup_check.serato_files_for`)."""
    if preset:
        path = folder / f"{preset}.xml"
        if path.is_file():
            return path
    from djmidi.startup_check import serato_files_for

    named = serato_files_for(controller, list(files))
    return named[0] if named else None
