"""The plumbing behind catalog.py's plugin-style registry: a ControllerDefinition
per controller, registered by importing its module (see catalog/__init__.py).
Add a new controller by writing one new module here, not by editing this file
or any GUI code — see catalog/__init__.py's module docstring for the steps."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

_LOGGER = logging.getLogger(__name__)

NoteOrCC = Literal["NOTE", "CC"]


@dataclass(frozen=True)
class ControlInfo:
    controller: str
    section: str
    name: str
    note_or_cc: NoteOrCC
    channels: tuple[str, ...]
    data1: str


PadLookup = Callable[[str, NoteOrCC, str], "ControlInfo | None"]


@dataclass(frozen=True)
class ControllerDefinition:
    """Everything catalog.py, gui/layout.py and gui/controller_image_view.py
    need to know about one controller. `pad_count=0` (the default) means no
    pad grid — fine for a controller that's only faders/knobs/buttons."""

    name: str
    plugin_id: str | None = None
    manufacturer: str | None = None
    supported_software: tuple[str, ...] = ()
    midi_capabilities: tuple[str, ...] = ()
    midi_identity_ids: tuple[bytes, ...] = ()
    # Names the OS gives the device's MIDI port when they don't contain
    # `name` (e.g. "CMD LC-1" for "Behringer CMD LC-1"); matched like `name`.
    port_names: tuple[str, ...] = ()
    # Other MIDI channels the unit itself can be set to (a device setting,
    # not decks): a message on one of them resolves to the same control as
    # on the entry's own channel. The Atelier and the layouts ignore them.
    alternate_channels: tuple[str, ...] = ()
    reference_image: str | None = None
    display_order: int = 100
    static_entries: list[ControlInfo] = field(default_factory=list)
    pad_lookup: PadLookup | None = None
    pad_count: int = 0
    pad_columns: int = 4
    # Software keys (`atelier.captures.SOFTWARE_CHOICES`) under which the pad grid's notes run from the bottom
    # row up instead of from the top row down (a DDJ-XP2 with no DJ software running: top-left pad = note 12).
    pad_rows_from_bottom_with: tuple[str, ...] = ()
    # Display order for gui/layout.py's non-pad sections; sections not listed
    # here are appended after, in whatever order they were first seen.
    section_order: tuple[str, ...] = ()
    # Marker positions a user placed on `reference_image` (a JSON profile's
    # "geometry"): (label, x, y, w, h, shape, color), x/y/w/h as fractions of
    # the image; gui/geometry.sync_profile_geometry() feeds them to the views.
    marker_geometry: tuple[tuple[str, float, float, float, float, str, str], ...] = ()


@dataclass(frozen=True)
class ControllerMatch:
    controller: ControllerDefinition
    score: int
    reason: str


def _event_kind(event_type: str | None) -> NoteOrCC | None:
    if not event_type:
        return None
    lowered = event_type.lower()
    if "note" in lowered:
        return "NOTE"
    if "control" in lowered:
        return "CC"
    return None


_REGISTRY: dict[str, ControllerDefinition] = {}
_ENABLED_PLUGIN_IDS: frozenset[str] | None = None
# Names already reported as unknown: a port name asked every few seconds (e.g. "XDJ-XZ (2)") warns once, not 5,000 times a set
_WARNED_UNKNOWN: set[str] = set()


def register(definition: ControllerDefinition, *, replace: bool = False) -> None:
    if definition.name in _REGISTRY and not replace:
        _LOGGER.error("Refusing to register controller %r: already registered", definition.name)
        raise ValueError(f"Controller already registered: {definition.name}")
    _REGISTRY[definition.name] = definition
    _LOGGER.info(
        "%s controller catalog: %s (plugin_id=%s, %d static entries, pad_count=%d)",
        "Replaced" if replace else "Registered",
        definition.name,
        definition.plugin_id,
        len(definition.static_entries),
        definition.pad_count,
    )


def get_definition(controller: str) -> ControllerDefinition:
    try:
        return _REGISTRY[controller]
    except KeyError:
        if controller in _WARNED_UNKNOWN:
            _LOGGER.debug("Unknown controller requested again: %r", controller)
        else:
            _WARNED_UNKNOWN.add(controller)
            _LOGGER.warning("Unknown controller requested: %r (said once)", controller)
        raise ValueError(f"Unknown controller: {controller}") from None


def all_controller_names() -> list[str]:
    """In plugin-defined display order, then alphabetically."""
    return [definition.name for definition in all_controller_definitions()]


def all_controller_definitions() -> list[ControllerDefinition]:
    """Returns all registered controller plugins in display order."""
    return sorted(_REGISTRY.values(), key=lambda definition: (definition.display_order, definition.name))


def set_enabled_plugin_ids(plugin_ids: set[str] | frozenset[str] | None) -> None:
    """Set active controller IDs; ``None`` restores the complete registry."""
    global _ENABLED_PLUGIN_IDS
    _ENABLED_PLUGIN_IDS = None if plugin_ids is None else frozenset(plugin_ids)
    _LOGGER.debug("Enabled controller plugin IDs set to: %s", "all" if plugin_ids is None else sorted(_ENABLED_PLUGIN_IDS))


def active_controller_definitions() -> list[ControllerDefinition]:
    definitions = all_controller_definitions()
    if _ENABLED_PLUGIN_IDS is None:
        return definitions
    return [
        definition
        for definition in definitions
        if (definition.plugin_id or definition.name) in _ENABLED_PLUGIN_IDS
    ]


def active_controller_names() -> list[str]:
    return [definition.name for definition in active_controller_definitions()]


def detect_controller(port_name: str, *, include_disabled: bool = False) -> list[ControllerMatch]:
    """Ranks controller plugins using a MIDI port name, without auto-enabling
    one. Only enabled plugins are ranked unless ``include_disabled``: a name
    that is stored (a recorded sync set's controller) must not change when a
    plugin is switched off in Preferences."""
    haystack = port_name.casefold()
    matches: list[ControllerMatch] = []
    definitions = all_controller_definitions() if include_disabled else active_controller_definitions()
    for definition in definitions:
        exact = [definition.name, *definition.port_names]
        candidates = [*exact, definition.manufacturer or "", definition.plugin_id or ""]
        matched = next((candidate for candidate in candidates if candidate and candidate.casefold() in haystack), None)
        if matched is not None:
            matches.append(
                ControllerMatch(
                    definition,
                    100 if matched in exact else 75,
                    f"port name contains {matched!r}",
                )
            )
    ranked = sorted(matches, key=lambda match: (-match.score, match.controller.display_order, match.controller.name))
    _LOGGER.debug(
        "Controller detection for port %r: %s",
        port_name,
        [(match.controller.name, match.score, match.reason) for match in ranked] or "no match",
    )
    return ranked


def _parse_midi_note(data1: str) -> int | None:
    try:
        note = int(data1)
    except ValueError:
        return None
    return note if 0 <= note <= 127 else None


def make_sequential_pad_lookup(
    controller: str,
    channel_to_deck: dict[str, int],
    pad_count: int,
    mode_names: list[str] | None = None,
    label: str = "Pad",
) -> PadLookup:
    """Factory for the common case: pad N (1-indexed) sits at MIDI note
    (N-1) + mode_index*16, one identical physical grid repeated per entry in
    channel_to_deck. Covers most straightforward pad controllers — write a
    bespoke function (see ddj_xp2.py) only for a non-sequential note order."""
    modes = mode_names or ["DEFAULT"]

    def pad_lookup(channel: str, kind: NoteOrCC, data1: str) -> ControlInfo | None:
        if kind != "NOTE" or channel not in channel_to_deck:
            return None
        note = _parse_midi_note(data1)
        if note is None:
            return None
        mode_index, pad0 = divmod(note, 16)
        if mode_index >= len(modes) or pad0 >= pad_count:
            return None
        deck = channel_to_deck[channel]
        mode_suffix = f" ({modes[mode_index]})" if len(modes) > 1 else ""
        name = f"Deck {deck} {label} {pad0 + 1}{mode_suffix}"
        return ControlInfo(controller, "PAD", name, "NOTE", (channel,), data1)

    return pad_lookup


__all__ = [
    "ControlInfo",
    "ControllerDefinition",
    "ControllerMatch",
    "NoteOrCC",
    "PadLookup",
    "active_controller_definitions",
    "active_controller_names",
    "all_controller_definitions",
    "all_controller_names",
    "detect_controller",
    "get_definition",
    "make_sequential_pad_lookup",
    "register",
    "set_enabled_plugin_ids",
]
