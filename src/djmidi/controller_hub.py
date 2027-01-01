"""My controllers: one card per controller, four things to know about each (Qt-free).

The Controller tab used to be a row of tools (Setup, Images, Studio, Designer, Mapping), each asking
"which controller?". This is the other way round: start from the controller and see where it stands:

- **Buttons**: its buttons were checked on the DJ's own unit;
- **Lights**: its lights are known and a scene lights it;
- **Pads and sounds**: a surface is drawn for it and the DJ's own sounds (or colours when pressed) sit on its pads;
- **DJ software**: a mapping file named after it exists.

Each line carries one action; `gui/controller_hub_view.py` draws it, `MainWindow` opens the tool.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from djmidi.atelier.light_atlas import LightCoverage
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

OK, TODO, OPTIONAL = "ok", "todo", "optional"

BUTTONS, LIGHTS, PADS, SAMPLER, SOFTWARE = "buttons", "lights", "pads", "sampler", "software"
TITLES = {
    BUTTONS: QT_TRANSLATE_NOOP("ControllerHub", "Buttons"),
    LIGHTS: QT_TRANSLATE_NOOP("ControllerHub", "Lights"),
    PADS: QT_TRANSLATE_NOOP("ControllerHub", "Pads and sounds"),
    SAMPLER: QT_TRANSLATE_NOOP("ControllerHub", "Sampler"),
    SOFTWARE: QT_TRANSLATE_NOOP("ControllerHub", "DJ software"),
}

# actions: what the button opens (MainWindow maps them to a tool)
CHECK, FIND_LIGHTS, SCENE, SOUNDS, MAPPING, WORK_ON = "check", "leds", "scene", "sounds", "mapping", "work_on"
OPEN_SAMPLER = "sampler"

_TEXTS = {
    "checked": QT_TRANSLATE_NOOP("ControllerHub", "Checked on your unit."),
    "not_checked": QT_TRANSLATE_NOOP("ControllerHub", "Not checked on your unit yet."),
    "no_lights": QT_TRANSLATE_NOOP("ControllerHub", "Its lights are not found yet."),
    "no_scene": QT_TRANSLATE_NOOP("ControllerHub", "No light scene yet."),
    "lights_left": QT_TRANSLATE_NOOP("ControllerHub", "{checked} of its {total} lights checked: {left} still to try."),
    "scene": QT_TRANSLATE_NOOP("ControllerHub", "Lit by the scene {scene}."),
    "no_surface": QT_TRANSLATE_NOOP("ControllerHub", "No sounds on its pads yet."),
    "no_sound": QT_TRANSLATE_NOOP("ControllerHub", "A surface is drawn, no sound on its pads yet."),
    "sounds": QT_TRANSLATE_NOOP("ControllerHub", "{count} sound(s) on its pads."),
    "pressed": QT_TRANSLATE_NOOP("ControllerHub", "{count} pad(s) lit when pressed."),
    "sounds_pressed": QT_TRANSLATE_NOOP("ControllerHub", "{count} sound(s) on its pads, {pressed} pad(s) lit when pressed."),
    "no_sampler": QT_TRANSLATE_NOOP("ControllerHub", "Play its pads as a step sampler, with your own sounds and loops."),
    "sampler": QT_TRANSLATE_NOOP("ControllerHub", "A sampler on its pads: {lanes} sound(s) ready."),
    "sampler_empty": QT_TRANSLATE_NOOP("ControllerHub", "A sampler on its pads, no sound yet: one per row."),
    "no_mapping": QT_TRANSLATE_NOOP("ControllerHub", "No DJ software mapping found for it."),
    "mapping": QT_TRANSLATE_NOOP("ControllerHub", "Mapping: {file}."),
}
ACTION_LABELS = {
    "check": QT_TRANSLATE_NOOP("ControllerHub", "Check it"),
    "find_lights": QT_TRANSLATE_NOOP("ControllerHub", "Find its lights"),
    "check_lights_left": QT_TRANSLATE_NOOP("ControllerHub", "Try the lights left"),
    "create_scene": QT_TRANSLATE_NOOP("ControllerHub", "Create a scene"),
    "open_lights": QT_TRANSLATE_NOOP("ControllerHub", "Open its lights"),
    "put_sounds": QT_TRANSLATE_NOOP("ControllerHub", "Put sounds on its pads"),
    "open_pads": QT_TRANSLATE_NOOP("ControllerHub", "Open its pads"),
    "make_sampler": QT_TRANSLATE_NOOP("ControllerHub", "Make a sampler"),
    "open_sampler": QT_TRANSLATE_NOOP("ControllerHub", "Open the sampler"),
    "open_mapping": QT_TRANSLATE_NOOP("ControllerHub", "Open a mapping"),
    "see_mapping": QT_TRANSLATE_NOOP("ControllerHub", "See the mapping"),
}


@dataclass(frozen=True)
class Facet:
    key: str
    state: str
    text_key: str
    action: str
    label_key: str  # key of ACTION_LABELS
    params: tuple[tuple[str, str], ...] = ()

    def title(self, translate: Translate = untranslated) -> str:
        return translate(TITLES[self.key])

    def text(self, translate: Translate = untranslated) -> str:
        return translate(_TEXTS[self.text_key]).format(**dict(self.params))

    def label(self, translate: Translate = untranslated) -> str:
        return translate(ACTION_LABELS[self.label_key])


@dataclass(frozen=True)
class Card:
    controller: str
    plugged: bool
    facets: tuple[Facet, ...]

    @property
    def todo(self) -> int:
        return sum(1 for facet in self.facets if facet.state == TODO)


@dataclass(frozen=True)
class SurfaceInfo:
    """What a controller's drawn surfaces hold."""

    surfaces: int = 0
    sounds: int = 0
    pressed: int = 0  # pads and buttons with a colour when pressed
    samplers: int = 0  # pad matrices played as a sampler
    sampler_sounds: int = 0  # their rows (or columns) that have a sound


def build_cards(
    controllers: Sequence[str],
    plugged: Iterable[str] = (),
    *,
    shown: Iterable[str] = (),
    has_captures: Callable[[str], bool] = lambda _c: False,
    has_leds: Callable[[str], bool] = lambda _c: False,
    scene_of: Callable[[str], str | None] = lambda _c: None,
    surface_of: Callable[[str], SurfaceInfo] = lambda _c: SurfaceInfo(),
    mapping_files: Callable[[str], Sequence[Path]] = lambda _c: (),
    light_coverage: Callable[[str], LightCoverage | None] = lambda _c: None,
    has_pads: Callable[[str], bool] = lambda _c: False,
) -> list[Card]:
    """The DJ's controllers: those plugged in (first), the ones asked for (`shown`) and any that already
    has something done for it. `scene_of` = the active scene's name when it lights the controller."""
    plugged_set = set(plugged)
    wanted = set(shown)
    cards: list[Card] = []
    for controller in controllers:
        scene = scene_of(controller)
        surface = surface_of(controller)
        files = list(mapping_files(controller))
        started = has_captures(controller) or has_leds(controller) or scene or surface.surfaces or files
        if controller not in plugged_set and controller not in wanted and not started:
            continue
        cards.append(Card(controller, controller in plugged_set, tuple(_facets(controller, has_captures, has_leds, scene, surface, files, light_coverage(controller), has_pads(controller)))))
    cards.sort(key=lambda card: (not card.plugged, controllers.index(card.controller)))
    return cards


def _facets(controller, has_captures, has_leds, scene, surface, files, lights_known=None, pads_known=False) -> list[Facet]:
    buttons = (
        Facet(BUTTONS, OK, "checked", CHECK, "check")
        if has_captures(controller)
        else Facet(BUTTONS, TODO, "not_checked", CHECK, "check")
    )
    if not has_leds(controller):
        lights = Facet(LIGHTS, TODO, "no_lights", FIND_LIGHTS, "find_lights")
    elif lights_known is not None and lights_known.untried:
        lights = Facet(
            LIGHTS,
            TODO,
            "lights_left",
            FIND_LIGHTS,
            "check_lights_left",
            (("checked", str(lights_known.checked)), ("total", str(lights_known.total)), ("left", str(lights_known.untried))),
        )
    elif scene is None:
        lights = Facet(LIGHTS, TODO, "no_scene", SCENE, "create_scene")
    else:
        lights = Facet(LIGHTS, OK, "scene", SCENE, "open_lights", (("scene", scene),))
    if surface.sounds and surface.pressed:
        pads = Facet(
            PADS, OK, "sounds_pressed", SOUNDS, "open_pads", (("count", str(surface.sounds)), ("pressed", str(surface.pressed)))
        )
    elif surface.sounds:
        pads = Facet(PADS, OK, "sounds", SOUNDS, "open_pads", (("count", str(surface.sounds)),))
    elif surface.pressed:
        pads = Facet(PADS, OK, "pressed", SOUNDS, "open_pads", (("count", str(surface.pressed)),))
    elif surface.surfaces:
        pads = Facet(PADS, OPTIONAL, "no_sound", SOUNDS, "open_pads")
    else:
        pads = Facet(PADS, OPTIONAL, "no_surface", SOUNDS, "put_sounds")
    if files:
        software = Facet(SOFTWARE, OK, "mapping", MAPPING, "see_mapping", (("file", files[0].name),))
    else:
        software = Facet(SOFTWARE, OPTIONAL, "no_mapping", MAPPING, "open_mapping")
    facets = [buttons, lights, pads]
    if surface.samplers and surface.sampler_sounds:  # a controller with pads: its pads as a step sampler, one click away
        facets.append(Facet(SAMPLER, OK, "sampler", OPEN_SAMPLER, "open_sampler", (("lanes", str(surface.sampler_sounds)),)))
    elif surface.samplers:
        facets.append(Facet(SAMPLER, OPTIONAL, "sampler_empty", OPEN_SAMPLER, "open_sampler"))
    elif pads_known:
        facets.append(Facet(SAMPLER, OPTIONAL, "no_sampler", OPEN_SAMPLER, "make_sampler"))
    return [*facets, software]
