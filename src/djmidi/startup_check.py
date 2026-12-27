"""The startup check: what's plugged in, compared with what the app knows,
as a short list of things to finish -- each with the one action that
finishes it (golden rule: the app comes to the DJ). Qt-free and read-only:
it only looks at port names and the workspace's own files, sends no MIDI
and changes nothing.

Statuses: ``OK`` (nothing to do), ``TODO`` (works, but something would make
it better: a check never run, LEDs never probed, no scene) and ``BLOCKING``
(something the DJ set up can't work right now: a macro whose port is gone).
Each item has a stable ``id`` so the DJ can hide it for good.
"""

from __future__ import annotations

import logging
import plistlib
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from djmidi import catalog
from djmidi.atelier.describe import controller_for_port
from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_LOGGER = logging.getLogger(__name__)

OK, TODO, BLOCKING = "ok", "todo", "blocking"
# Actions the window offers; MainWindow opens the matching tool.
LEARN, CHECK, LEDS, SCENE, MACROS, IAC, SOUNDS = (
    "learn",
    "check",
    "leds",
    "scene",
    "macros",
    "iac",
    "sounds",
)
MOVE_TRIGGER = "move_trigger"  # params: macro, channel, note, port, pad
SERATO_PRESSES = "serato_presses"  # params: preset
TO_APP_PORT = "to_app_port"  # params: port — its macros move to the app's own port (midi_io.SOFTWARE_PORT, #802)

# The app's own virtual ports and loopback buses are not devices to check.
_OWN_OR_LOOPBACK = re.compile(r"^(DJMidiStudio|DJ MIDI Studio|IAC\b)", re.IGNORECASE)
_IAC = re.compile(r"^IAC\b", re.IGNORECASE)
# "MIDI4x4 Midi In 3": one numbered socket of a MIDI interface (the name before is the box).
_NUMBERED_PORT = re.compile(r"^(?P<box>.+?)(?:\s+midi)?(?:\s+(?:in|input|port))?\s+(?P<n>\d+)$", re.IGNORECASE)

_TEXTS = {
    "midi_interface": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "A MIDI interface ({count} ports: {ports}), left aside: nothing to check on it. A controller "
        "plugged into one of its MIDI sockets can be taught its controls.",
    ),
    "unknown": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "The app doesn't know this device yet: teach it the controls in a few presses.",
    ),
    "never_checked": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Never checked on your unit: a guided check confirms every button in a few minutes.",
    ),
    "never_checked_community": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Nobody on the project has this controller: its profile comes from the maker's documents or another "
        "DJ program's mapping. Check every button in a few minutes, then send the report to the project at "
        "the end: it makes the profile right for every DJ who plays this controller.",
    ),
    "leds": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Its lights were never probed: the app is guessing which note lights what.",
    ),
    "no_scene": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "No light scene yet: design how it should light up when the set starts.",
    ),
    "sounds": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "No DJ software is running: put your own sounds on its pads. The app plays them and lights the pads.",
    ),
    "ready": QT_TRANSLATE_NOOP(
        "StartupCheck", "Ready: checked, lights probed and a scene saved."
    ),
    "iac_macros": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "{count} macro(s) reach your DJ software through {port}, which sends back everything it gets: with Serato's "
        "lights on, they come back as presses and can jam your controllers. Move them to the app's own port, "
        "which sends nothing back: Serato already knows their notes ({macros}).",
    ),
    "iac_offline": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "{port} is offline, so {count} macro(s) can't reach your DJ software: {macros}.",
    ),
    "port_missing": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "{port} isn't connected, so {count} macro(s) can't play: {macros}.",
    ),
    "controller_unplugged": QT_TRANSLATE_NOOP(
        "StartupCheck", "Not plugged in: plug it in to use {count} macro(s) ({macros})."
    ),
    "trigger_in_serato": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "{trigger} fires the macro {macro}, but your Serato mapping {file} uses it too: "
        "one press would do both.",
    ),
    "trigger_in_serato_no_free": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "{trigger} fires the macro {macro}, but your Serato mapping {file} uses it too, "
        "and no pad of that mode is free: pick another trigger.",
    ),
    "serato_lighting": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Enable Output Lighting is on in Serato ({preset}): with it, Serato sends its mapping's lights to every "
        "MIDI device and your controllers stop behaving (lights coming back as presses, a controller jammed). "
        "In Serato, open Setup, MIDI and untick Enable Output Lighting.",
    ),
    "serato_iac_loop": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Serato sends its lights to the IAC bus and listens to it too: the lights come back as presses and can jam "
        "your controllers. The app has its own port that sends nothing back: in Audio MIDI Setup, open the IAC "
        "Driver and untick Device is online (if no other software needs it).",
    ),
    "serato_presses": QT_TRANSLATE_NOOP(
        "StartupCheck",
        "Your sync sets press SYNC, but Serato never hears it: the button lights up and nothing syncs. The app "
        "can press it in Serato itself, through a copy of your Serato mapping ({preset}) with SYNC added; you "
        "load that copy in Serato's Setup, MIDI. It needs the deck follow on (Preferences).",
    ),
    "nothing_plugged": QT_TRANSLATE_NOOP(
        "StartupCheck", "No controller is plugged in. Plug one in, then check again."
    ),
}


# Controllers checked on the maintainer's own units; every other profile waits on its DJs to confirm it
# (issues #11 / #12), so its check asks them to send the report.
CHECKED_BY_THE_PROJECT = frozenset(
    {"XDJ-XZ", "DDJ-XP2", "Behringer CMD LC-1", "Behringer CMD Micro", "Behringer CMD Studio 4a", "Korg nanoPAD2"}
)


@dataclass(frozen=True)
class StartupItem:
    id: str
    device: str
    status: str
    text_key: str
    action: str | None = None
    controller: str | None = None
    params: tuple[tuple[str, str], ...] = ()
    wording: str = ""  # another text for the same step (`text_key` stays the step: journeys read it)

    def text(self, translate: Translate = untranslated) -> str:
        return translate(_TEXTS[self.wording or self.text_key]).format(**dict(self.params))


@dataclass
class StartupReport:
    items: list[StartupItem] = field(default_factory=list)
    devices: list[str] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for item in self.items if item.status == status)

    def needing_attention(self, dismissed: Iterable[str] = ()) -> list[StartupItem]:
        hidden = set(dismissed)
        return [
            item for item in self.items if item.status != OK and item.id not in hidden
        ]


# A controller's path to the live, step by step (the startup check's items say which are left).
JOURNEY_STEPS = ("known", "never_checked", "leds", "no_scene")
JOURNEY_TEXTS = {
    "known": QT_TRANSLATE_NOOP("StartupCheck", "teach the app its controls"),
    "never_checked": QT_TRANSLATE_NOOP("StartupCheck", "check every control"),
    "leds": QT_TRANSLATE_NOOP("StartupCheck", "find its lights"),
    "no_scene": QT_TRANSLATE_NOOP("StartupCheck", "design its light scene"),
}


@dataclass(frozen=True)
class Journey:
    device: str
    done: int  # steps done out of len(JOURNEY_STEPS)
    next_item: StartupItem | None  # the next step's item (its action), None when ready

    @property
    def total(self) -> int:
        return len(JOURNEY_STEPS)

    @property
    def ready(self) -> bool:
        return self.done == self.total


def midi_interfaces(unknown_ports: Sequence[str]) -> dict[str, list[str]]:
    """Unknown ports that are numbered sockets of one box ("MIDI4x4 Midi In 1" … "4"): a MIDI
    interface, not a controller. Two numbered ports or more under one name make a box."""
    boxes: dict[str, list[str]] = {}
    for port in unknown_ports:
        match = _NUMBERED_PORT.match(port.strip())
        if match and match["box"].strip():
            boxes.setdefault(match["box"].strip(), []).append(port)
    return {box: ports for box, ports in boxes.items() if len(ports) >= 2}


def journeys(report: StartupReport) -> list[Journey]:
    """Each plugged-in device's progress: known, checked, lights found, light scene designed.
    A MIDI interface has no journey: it is no controller."""
    found = []
    boxes = {item.device for item in report.items if item.text_key == "midi_interface"}
    for device in report.devices:
        if device in boxes:
            continue
        items = [item for item in report.items if item.device == device and item.status != OK]
        left = [item for item in items if item.text_key in ("unknown", *JOURNEY_STEPS[1:])]
        if any(item.text_key == "unknown" for item in left):
            done = 0
        else:
            done = len(JOURNEY_STEPS) - len(left)
        order = {key: index for index, key in enumerate(("unknown", *JOURNEY_STEPS[1:]))}
        next_item = min(left, key=lambda item: order[item.text_key]) if left else None
        found.append(Journey(device, done, next_item))
    return found


def is_own_or_loopback(port: str) -> bool:
    return bool(_OWN_OR_LOOPBACK.match(port.strip()))


def controller_of_port(port: str) -> str | None:
    """The controller a port belongs to: an exact name match, else the best
    catalog match ("XDJ-XZ (1)" is the XDJ-XZ)."""
    exact = controller_for_port(port)
    if exact is not None:
        return exact
    matches = catalog.detect_controller(port, include_disabled=True)
    return matches[0].controller.name if matches and matches[0].score > 0 else None


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def controllers_named_in(text: str, controllers: Sequence[str]) -> list[str]:
    """The controllers whose name appears in ``text`` (a mapping's file name,
    "xdj_xz-ddj_xp2-4decks" → XDJ-XZ and DDJ-XP2), ignoring case and
    punctuation."""
    squashed = _squash(text)
    return [name for name in controllers if _squash(name) and _squash(name) in squashed]


def _port_connected(port: str, outputs: Sequence[str]) -> bool:
    if port in outputs:
        return True
    squashed = _squash(port)
    return bool(squashed) and any(
        squashed in _squash(name) or _squash(name) in squashed for name in outputs
    )


def check_startup(
    input_ports: Sequence[str],
    output_ports: Sequence[str],
    macros: Iterable = (),
    sync_controllers: Iterable[str] = (),
    has_captures: Callable[[str], bool] = lambda _controller: False,
    has_leds: Callable[[str], bool] = lambda _controller: False,
    serato_files: Sequence[Path] = (),
    without_software: bool = False,
    has_pads: Callable[[str], bool] = lambda _controller: True,
    has_sounds: Callable[[str], bool] = lambda _controller: False,
    serato_lighting: tuple[bool, str] | None = None,
    serato_presses_missing: str | None = None,
    serato_iac_loop: bool = False,
    app_port: bool = False,
) -> StartupReport:
    """`without_software`: no DJ program is running, so a controller's pads can play the DJ's own
    sounds (`has_pads`: the controller has pads; `has_sounds`: some already carry one).
    `macros` are `midi_macros.MidiMacro`s (`name`, `output_port` and
    `triggers` are read); `sync_controllers` the controllers with a stored
    sync set; `serato_files` the DJ's Serato MIDI mapping files (only those
    whose name names a trigger's controller are read); `serato_lighting` what
    `serato_output_lighting` read (None: no Serato, or no MIDI mapping loaded); `serato_presses_missing` the
    Serato mapping a sync set would need the app's presses in (`serato_sync_presses`), None when not needed;
    `serato_iac_loop`: Serato lights its mapping and listens to the IAC bus it sends them to (`serato_iac_loop`);
    `app_port`: the app has its own port to the DJ software (`midi_io.software_port_supported`): macros still on an
    IAC bus are offered to move there."""
    macros = list(macros)
    report = StartupReport()
    with_scene = set(sync_controllers)
    seen: dict[str, list[str]] = {}
    for port in input_ports:
        if is_own_or_loopback(port):
            continue
        controller = controller_of_port(port)
        seen.setdefault(controller or f"\x00{port}", []).append(port)
    interfaces = midi_interfaces([key[1:] for key in seen if key.startswith("\x00")])
    for box, ports in interfaces.items():
        for port in ports:
            del seen[f"\x00{port}"]
        report.devices.append(box)
        report.items.append(
            StartupItem(
                f"interface:{box}",
                box,
                OK,
                "midi_interface",
                LEARN,
                params=(("count", str(len(ports))), ("ports", ", ".join(ports))),
            )
        )
    for key in seen:
        if key.startswith("\x00"):
            port = key[1:]
            report.devices.append(port)
            report.items.append(
                StartupItem(f"unknown:{port}", port, TODO, "unknown", LEARN)
            )
            continue
        controller = key
        report.devices.append(controller)
        before = len(report.items)
        if not has_captures(controller):
            report.items.append(
                StartupItem(
                    f"check:{controller}",
                    controller,
                    TODO,
                    "never_checked",
                    CHECK,
                    controller,
                    wording="" if controller in CHECKED_BY_THE_PROJECT else "never_checked_community",
                )
            )
        if not has_leds(controller):
            report.items.append(
                StartupItem(
                    f"leds:{controller}", controller, TODO, "leds", LEDS, controller
                )
            )
        if controller not in with_scene:
            report.items.append(
                StartupItem(
                    f"scene:{controller}",
                    controller,
                    TODO,
                    "no_scene",
                    SCENE,
                    controller,
                )
            )
        if len(report.items) == before:
            report.items.append(
                StartupItem(
                    f"ready:{controller}", controller, OK, "ready", None, controller
                )
            )
        if without_software and has_pads(controller) and not has_sounds(controller):
            report.items.append(
                StartupItem(f"sounds:{controller}", controller, TODO, "sounds", SOUNDS, controller)
            )
    if not seen:
        report.items.append(
            StartupItem("nothing-plugged", "MIDI", TODO, "nothing_plugged")
        )

    missing: dict[str, list[str]] = {}
    for macro in macros:
        port = (getattr(macro, "output_port", "") or "").strip()
        if port and not _port_connected(port, output_ports):
            missing.setdefault(port, []).append(macro.name)
    on_iac: dict[str, list[str]] = {}
    for macro in macros:
        port = (getattr(macro, "output_port", "") or "").strip()
        if app_port and _IAC.match(port):
            on_iac.setdefault(port, []).append(macro.name)
    for port, names in on_iac.items():
        report.items.append(
            StartupItem(
                f"iac-macros:{port}",
                port,
                BLOCKING if port in missing else TODO,
                "iac_macros",
                TO_APP_PORT,
                params=(("port", port), ("count", str(len(names))), ("macros", ", ".join(names))),
            )
        )
        missing.pop(port, None)
    for port, names in missing.items():
        params = (
            ("port", port),
            ("count", str(len(names))),
            ("macros", ", ".join(names)),
        )
        if _IAC.match(port):
            report.items.append(
                StartupItem(
                    f"iac:{port}", port, BLOCKING, "iac_offline", IAC, params=params
                )
            )
        elif (controller := controller_of_port(port)) is not None:
            # A controller that's simply unplugged: plugging it in is the fix.
            report.items.append(
                StartupItem(
                    f"unplugged:{controller}",
                    controller,
                    TODO,
                    "controller_unplugged",
                    None,
                    controller,
                    params,
                )
            )
        else:
            report.items.append(
                StartupItem(
                    f"port:{port}",
                    port,
                    BLOCKING,
                    "port_missing",
                    MACROS,
                    params=params,
                )
            )
    if serato_files:
        report.items.extend(_trigger_conflicts(macros, serato_files))
    # The maintainer's rule (2026-12-27): Enable Output Lighting stays off; with it on nothing works right.
    if serato_lighting is not None and serato_lighting[0]:
        report.items.append(
            StartupItem(
                "serato-lighting", "Serato DJ Pro", BLOCKING, "serato_lighting", params=(("preset", serato_lighting[1]),)
            )
        )
    if serato_iac_loop and not (serato_lighting and serato_lighting[0]):  # unticking the lighting ends the loop too
        report.items.append(StartupItem("serato-iac-loop", "Serato DJ Pro", BLOCKING, "serato_iac_loop"))
    if serato_presses_missing:
        report.items.append(
            StartupItem(
                "serato-presses",
                "Serato DJ Pro",
                TODO,
                "serato_presses",
                SERATO_PRESSES,
                params=(("preset", serato_presses_missing),),
            )
        )
    order = {BLOCKING: 0, TODO: 1, OK: 2}
    report.items.sort(key=lambda item: order[item.status])
    return report


SERATO_PREFERENCES = Path.home() / "Library" / "Preferences" / "com.serato.seratodj.plist"


def serato_output_lighting(path: Path = SERATO_PREFERENCES) -> tuple[bool, str] | None:
    """Whether Serato DJ Pro sends its lights to the MIDI mapping it has loaded (Setup, MIDI, Enable Output
    Lighting: `midi_output_lighting_enabled` in its preferences, seen switch from 0 to 1 when ticked on
    2026-12-27), with that mapping's name. None when there is no Serato, no mapping loaded or the file can't
    be read. Read-only."""
    try:
        with path.open("rb") as file:
            preferences = plistlib.load(file)
    except (OSError, plistlib.InvalidFileException, ValueError):
        return None
    preset = str(preferences.get("midi_preset_loaded_id") or "")
    lighting = preferences.get("midi_output_lighting_enabled")
    if not preset or lighting is None:
        return None
    return bool(int(lighting)), preset


# Serato DJ Pro turns MIDI devices on and off by USB vendor/product in its preferences
# (`midi_device_enabled` / `midi_device_disabled`, ids run together); every virtual port (IAC buses, this
# app's own ports) shares this one, so they go off together (seen 2026-12-27: unticking the IAC bus closed
# IAC Driver Bus 1, IAC Driver Bus 2 and DJMidiStudio Monitor at the same instant).
SERATO_VIRTUAL_DEVICE = "v0000p0000"


def serato_virtual_ports_on(path: Path = SERATO_PREFERENCES) -> bool | None:
    """Whether Serato DJ Pro listens to virtual MIDI ports (the IAC bus); None when its preferences can't be
    read. Read-only."""
    try:
        with path.open("rb") as file:
            preferences = plistlib.load(file)
    except (OSError, plistlib.InvalidFileException, ValueError):
        return None
    return SERATO_VIRTUAL_DEVICE not in str(preferences.get("midi_device_disabled") or "")


def serato_iac_loop(lighting: tuple[bool, str] | None, input_ports: Iterable[str], virtual_on: bool | None) -> bool:
    """Serato lights its mapping (Enable Output Lighting), listens to virtual ports and an IAC bus exists: what
    Serato sends to the IAC bus comes straight back as presses (2026-12-27: the DDJ-XP2's pad lights, channel 8
    notes 64-67, looped back and jammed it)."""
    return bool(lighting and lighting[0] and virtual_on and any(port.startswith("IAC") for port in input_ports))


def serato_bound_notes(files: Iterable[Path]) -> dict[tuple[int, int], str]:
    """Every Note (channel, number) a Serato mapping file binds to a function,
    with the first file (by name) binding it. Read-only; an unreadable file
    is skipped."""
    from djmidi.model import iter_bindings
    from djmidi.parser import parse_file

    bound: dict[tuple[int, int], str] = {}
    for path in sorted(files, key=lambda p: p.name.lower()):
        try:
            config = parse_file(str(path))
        except Exception:
            _LOGGER.warning(
                "Startup check: skipped unreadable Serato mapping %s",
                path,
                exc_info=True,
            )
            continue
        for control in config.controls:
            if "note" not in str(control.event_type).lower():
                continue
            try:
                key = (int(control.channel), int(control.control))
            except TypeError, ValueError:
                continue
            if key not in bound and any(
                userio.mappings for userio, _case in iter_bindings(control)
            ):
                bound[key] = path.name
    return bound


_PAD_MODE = re.compile(r"\(([^)]*)\)\s*$")


def _mode_of(label: str) -> str | None:
    match = _PAD_MODE.search(label)
    return match.group(1) if match else None


def free_pad(
    controller: str, channel: int, note: int, taken: set[tuple[int, int]]
) -> tuple[str, int, int] | None:
    """A pad of the same controller, deck channel and pad mode as
    (channel, note) that's in `taken` neither (Serato bindings, other
    triggers): (label, channel, note), lowest note first, or None."""
    from djmidi.atelier.features import NOTE, features_for

    features = [
        f
        for f in features_for(controller)
        if f.input.kind == NOTE and f.section == "PAD"
    ]
    current = next(
        (f for f in features if (f.input.channel, f.input.number) == (channel, note)),
        None,
    )
    if current is None:
        return None
    mode = _mode_of(current.label)
    same_bank = sorted(
        (
            f
            for f in features
            if f.input.channel == channel
            and _mode_of(f.label) == mode
            and (f.input.channel, f.input.number) not in taken
        ),
        key=lambda f: f.input.number,
    )
    return (
        (same_bank[0].label, channel, same_bank[0].input.number) if same_bank else None
    )


def _trigger_label(controller: str | None, channel: int, note: int) -> str:
    if controller is not None:
        from djmidi.atelier.features import NOTE, features_for

        for feature in features_for(controller):
            if feature.input.kind == NOTE and (
                feature.input.channel,
                feature.input.number,
            ) == (channel, note):
                return feature.label
    return f"Note {note} · ch {channel}"


def mapping_suggestions(
    controllers: Sequence[str], files_by_software: dict[str, Sequence[Path]]
) -> list[tuple[str, str, Path]]:
    """(controller, software id, file) for each mapping file named after a
    plugged controller, newest first per software: the Dashboard offers to
    open it, so the DJ never hunts for the file nor says which software."""
    found: list[tuple[str, str, Path]] = []
    for software_id, files in files_by_software.items():
        for controller in controllers:
            matches = serato_files_for(controller, files)
            matches.sort(key=lambda path: path.stat().st_mtime if path.exists() else 0, reverse=True)
            if matches and not any(path == matches[0] for _c, _s, path in found):
                found.append((controller, software_id, matches[0]))
    return found


def serato_files_for(controller: str, files: Sequence[Path]) -> list[Path]:
    """The Serato mapping files whose name names `controller` ("xdj-xz
    ddj-xp2 - 4 decks.xml" for the DDJ-XP2): Serato keeps one file per
    device, and another device's file reuses the same channels and notes."""
    wanted = _squash(controller)
    return [path for path in files if (wanted and wanted in _squash(path.stem)) or _port_file_of(controller, path)]


def _port_file_of(controller: str, path: Path) -> bool:
    """rekordbox names a DJ's mapping after the MIDI port: "CMD LC-1.midi.csv" is the Behringer CMD LC-1's."""
    return path.name.endswith(".midi.csv") and controller_of_port(path.name.removesuffix(".midi.csv")) == controller


def _trigger_conflicts(macros: list, serato_files: Sequence[Path]) -> list[StartupItem]:
    """Macro triggers on a controller's notes that its Serato mapping binds
    too, each with a free pad of the same mode to move to."""
    bound_by_controller: dict[str, dict[tuple[int, int], str]] = {}

    def bound_for(controller: str | None) -> dict[tuple[int, int], str]:
        if controller is None:
            return {}
        if controller not in bound_by_controller:
            bound_by_controller[controller] = serato_bound_notes(
                serato_files_for(controller, serato_files)
            )
        return bound_by_controller[controller]

    triggers = [
        (macro, trigger, controller_of_port(trigger.port) if trigger.port else None)
        for macro in macros
        for trigger in getattr(macro, "triggers", ())
        if "note" in str(trigger.event_type).lower()
    ]
    items = []
    for macro, trigger, controller in triggers:
        serato_bound = bound_for(controller)
        key = (int(trigger.channel), int(trigger.data1))
        if key not in serato_bound:
            continue
        taken = set(serato_bound) | {
            (int(t.channel), int(t.data1)) for _m, t, c in triggers if c == controller
        }
        taken |= {
            (int(dict(i.params)["channel"]), int(dict(i.params)["note"]))
            for i in items
            if i.action == MOVE_TRIGGER
        }
        params = [
            ("trigger", _trigger_label(controller, *key)),
            ("macro", macro.name),
            ("file", serato_bound[key]),
        ]
        target = free_pad(controller, *key, taken)
        item_id = f"serato:{macro.name}:{key[0]}:{key[1]}"
        if target is None:
            items.append(
                StartupItem(
                    item_id,
                    controller,
                    BLOCKING,
                    "trigger_in_serato_no_free",
                    MACROS,
                    controller,
                    tuple(params),
                )
            )
            continue
        pad, channel, note = target
        params += [
            ("pad", pad),
            ("channel", str(channel)),
            ("note", str(note)),
            ("old_channel", str(key[0])),
            ("old_note", str(key[1])),
            ("port", trigger.port),
        ]
        items.append(
            StartupItem(
                item_id,
                controller,
                BLOCKING,
                "trigger_in_serato",
                MOVE_TRIGGER,
                controller,
                tuple(params),
            )
        )
    return items


__all__ = [
    "BLOCKING",
    "CHECK",
    "IAC",
    "LEARN",
    "LEDS",
    "MACROS",
    "MOVE_TRIGGER",
    "OK",
    "SCENE",
    "TODO",
    "StartupItem",
    "StartupReport",
    "check_startup",
    "controller_of_port",
    "free_pad",
    "is_own_or_loopback",
    "serato_bound_notes",
    "serato_files_for",
]
