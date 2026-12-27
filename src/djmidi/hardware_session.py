"""Guided hardware session (issue #426).

Everything left in the backlog that needs the maintainer's real controllers or
DJ software (issue #356, the Atelier's LED probe, the freeze fix) as one
checklist: each :class:`Check` says what to do, optionally captures the MIDI
the controller sends while it runs, and records a pass / fail / skip result
with a note. The session is saved as JSON in the workspace's Exports folder and
turned into a Markdown report to paste into the matching issue.

Qt-free: the dialog (``gui/hardware_session_dialog.py``) feeds it live
:class:`~djmidi.midi_io.MidiEvent`s and shows what it returns.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated

_LOGGER = logging.getLogger(__name__)

FORMAT = "djmidi-hardware-session/1"
SESSION_FILE_NAME = "hardware-session.json"
MAX_CAPTURED = 200

TODO = "todo"
PASS = "pass"
FAIL = "fail"
SKIP = "skip"
STATUSES = (TODO, PASS, FAIL, SKIP)

STATUS_LABELS = {
    TODO: QT_TRANSLATE_NOOP("HardwareSession", "to do"),
    PASS: QT_TRANSLATE_NOOP("HardwareSession", "pass"),
    FAIL: QT_TRANSLATE_NOOP("HardwareSession", "fail"),
    SKIP: QT_TRANSLATE_NOOP("HardwareSession", "skipped"),
}


@dataclass(frozen=True)
class Expected:
    """A message a check must see in its capture (from a real capture or an official document, never guessed)."""

    port: str  # a part of the input port's name ("DDJ-XP2", "XDJ-XZ")
    event_type: str
    channel: int
    number: int
    value: int | None  # None: any value
    label: str  # what the DJ did, marked HardwareSession

    def seen_in(self, captured: Iterable[CapturedMessage]) -> bool:
        return any(
            self.port.casefold() in message.port.casefold()
            and message.event_type == self.event_type
            and message.channel == self.channel
            and message.data1 == self.number
            and (self.value is None or message.data2 == self.value)
            for message in captured
        )


@dataclass(frozen=True)
class Check:
    """One thing to try on the hardware.

    ``compare`` names, for a capture check, the note / CC numbers each source
    claims the controller sends (``{"catalog / official PDF": (16, 17)}``):
    :func:`verdict` says which one the capture agrees with.
    """

    id: str
    title: str
    steps: str
    issue: str
    controller: str = ""
    capture: bool = False
    compare: Mapping[str, tuple[int, ...]] = field(default_factory=dict)
    # The app's tool this check is done in (one of TOOLS), "" for none: the
    # window offers a button that opens it.
    tool: str = ""
    # Messages the capture must show: the window says which are still missing and marks the check passed
    # once every one is seen (2026-12-27: tests without an observable result proved nothing).
    expect: tuple[Expected, ...] = ()
    # Only meaningful with nothing acting by itself (macros, syncs, pad sounds): the window offers to pause them.
    clean: bool = False


# Tools a check can open (MainWindow.open_test_tool), with their button text.
TOOL_PROFILE_CHECK = "profile-check"
TOOL_SERATO_LEARN = "serato-learn"
TOOL_RECORD_SET = "record-set"
TOOL_ANALYSE_SET = "analyse-set"
TOOL_ATELIER = "atelier"
TOOL_MACROS = "macros"
TOOL_STARTUP_CHECK = "startup-check"
TOOL_COLOUR_CHART = "colour-chart"
TOOL_LIGHTS = "lights"
TOOL_DESIGNER = "designer"
TOOL_IMAGES = "images"
TOOL_LIVE_MONITOR = "live-monitor"
TOOLS = {
    TOOL_PROFILE_CHECK: QT_TRANSLATE_NOOP("HardwareSession", "Open Check a Controller"),
    TOOL_SERATO_LEARN: QT_TRANSLATE_NOOP("HardwareSession", "Open Serato MIDI Learn"),
    TOOL_RECORD_SET: QT_TRANSLATE_NOOP("HardwareSession", "Record a live set"),
    TOOL_ANALYSE_SET: QT_TRANSLATE_NOOP("HardwareSession", "Analyse a set"),
    TOOL_ATELIER: QT_TRANSLATE_NOOP("HardwareSession", "Open the Studio tab"),
    TOOL_MACROS: QT_TRANSLATE_NOOP("HardwareSession", "Open the macros"),
    TOOL_STARTUP_CHECK: QT_TRANSLATE_NOOP("HardwareSession", "Open the Startup Check"),
    TOOL_COLOUR_CHART: QT_TRANSLATE_NOOP("HardwareSession", "Open the colour chart"),
    TOOL_LIGHTS: QT_TRANSLATE_NOOP("HardwareSession", "Open its lights"),
    TOOL_DESIGNER: QT_TRANSLATE_NOOP("HardwareSession", "Open the Designer"),
    TOOL_IMAGES: QT_TRANSLATE_NOOP("HardwareSession", "Open its photo"),
    TOOL_LIVE_MONITOR: QT_TRANSLATE_NOOP("HardwareSession", "Open the Live Monitor"),
}


CHECKS: tuple[Check, ...] = (
    Check(
        "ddj-xp2-loop-notes",
        QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2: 1/2X and 2X notes"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Click Start capture, press 1/2X then 2X on deck 1 (plain, without SHIFT), then Stop capture. "
            "Keep Serato running: the controller then sends 18 / 19 (rekordbox's bundled mapping and this "
            "app's profile); with no DJ software it sends the official MIDI Message List's 16 / 17.",
        ),
        "#356",
        controller="DDJ-XP2",
        capture=True,
        compare={
            QT_TRANSLATE_NOOP("HardwareSession", "the official PDF"): (16, 17),
            QT_TRANSLATE_NOOP(
                "HardwareSession", "rekordbox's bundled mapping and this app's profile"
            ): (18, 19),
        },
    ),
    Check(
        "cmd-micro-jog",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD Micro: jog wheel messages"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Click Start capture, turn the left jog a little clockwise, then counter-clockwise, then do the "
            "same with the right jog, and Stop capture. The capture shows which Control Change numbers and "
            "values the jogs send, which the app needs to turn them on screen.",
        ),
        "#356",
        controller="Behringer CMD Micro",
        capture=True,
    ),
    Check(
        "cmd-studio-4a-jog",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD Studio 4a: jogs and pitch faders"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Click Start capture, turn the deck 1 jog a little both ways, then move the deck 1 pitch fader "
            "from end to end, then Stop capture, and write in the note which control sent what. Your Traktor "
            "export binds one pitch bend per deck as an absolute fader, not as a jog: the capture shows "
            "whether the jog or the pitch fader sends it (Pitch Bend lines, 0 to 16383).",
        ),
        "#356",
        controller="Behringer CMD Studio 4a",
        capture=True,
    ),
    Check(
        "every-light",
        QT_TRANSLATE_NOOP("HardwareSession", "Any controller: find every light"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "The way that found all 60 lights of the CMD LC-1. Close the DJ software first, or it repaints the "
            "lights. Check a Controller → Lights, pick the controller and its output. 1) Light the next one, "
            "category by category: when Nothing lit, the app tries 0, 1, 64, 2 and 5 itself, so answer each "
            "value (It lit there keeps the value that lit). 2) Pads: Colour chart…, type the colour each pad "
            "shows on each page (\"blinking\" too), Save. 3) Knobs with LEDs around: Rings of LEDs…, turn the "
            "first knob, Go round, set the LEDs and the knobs in a row, Save. 4) Play the light show and note "
            "any light that differs from the others.",
        ),
        "#600",
        tool=TOOL_PROFILE_CHECK,
    ),
    Check(
        "atelier-led-probe",
        QT_TRANSLATE_NOOP("HardwareSession", "Atelier: probe the LEDs"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "In the Atelier tab, pick a button of each controller, click Probe this LED…, send its value and "
            "watch the button. Save what lights up. Note any button whose LED doesn't answer on its own note.",
        ),
        "#413",
        tool=TOOL_ATELIER,
    ),
    Check(
        "pioneer-colours",
        QT_TRANSLATE_NOOP("HardwareSession", "Pioneer pad colours"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "In the LED probe, send a few values (1, 8, 16, 24, 32, 40, 48, 56) to a DDJ-XP2 or XDJ-XZ pad "
            "and write down the colour each one shows. The colour table the project has for Pioneer pads "
            "has no official source yet.",
        ),
        "#413",
        tool=TOOL_ATELIER,
    ),
    Check(
        "live-bursts",
        QT_TRANSLATE_NOOP("HardwareSession", "No freeze during a live session"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With Serato or Traktor running and the Live Monitor open, play for ten minutes: jogs, pads, "
            "faders. Note whether the window ever stopped responding. Then send the log (Help → Report a "
            "Problem…): it now names the port that sends large MIDI bursts.",
        ),
        "#356",
        tool=TOOL_RECORD_SET,
    ),
    Check(
        "serato-learn",
        QT_TRANSLATE_NOOP("HardwareSession", "Serato: MIDI-learn the CUE button"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Play, Sync and the hot cues already have Serato's names (learned over the IAC bus). Cue is still "
            "missing: open Serato MIDI Learn, pick the Deck 1 · CUE step, click Send, then find and click the "
            "deck's CUE in Serato before the countdown ends. Save the MIDI preset and attach it to the issue.",
        ),
        "#194",
        tool=TOOL_SERATO_LEARN,
    ),
    Check(
        "traktor-import",
        QT_TRANSLATE_NOOP(
            "HardwareSession", "Traktor: import a playlist exported by this app"
        ),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "In Traktor, import Exports/djmidi-import-test.nml from the app's workspace (Import Playlist). "
            "Note whether the playlist DJMIDI import test appears with its five tracks.",
        ),
        "#356",
    ),
    Check(
        "traktor-learn-sync-hotcue",
        QT_TRANSLATE_NOOP("HardwareSession", "Traktor: learn Sync and Hotcue 1"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "As for the Play one: in Traktor's Controller Manager, start from the empty Generic MIDI device, "
            "add one In command for Sync on deck A, learn it from the controller's SYNC and export. Then do "
            "the same for Hotcue 1. Attach the two .tsi files: they give Traktor's command numbers the "
            ".tsi writer needs.",
        ),
        "#233",
    ),
    Check(
        "xp2-pad-lights",
        QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2: pad lights with Serato"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Serato open, a track on deck 1, pads in HOT CUE mode; watch the pad, not the screen. a) Press an "
            "empty pad (it sets a hot cue). b) Press it again. c) Hold SHIFT and press it (it deletes the hot "
            "cue). d) Close Serato and press two or three pads. Write what the light did each time.",
        ),
        "#451",
        controller="DDJ-XP2",
    ),
    Check(
        "xp2-serato-spy",
        QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2: what Serato sends to the lights"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Serato sends the pad lights straight to the controller, so this app can't see them; MIDI Monitor "
            "can. Open Serato, then MIDI Monitor, tick the spy on output to DDJ-XP2, Clear, and go through "
            "each PAD MODE of deck 1 with and without SHIFT; set two hot cues and delete them; start and stop "
            "a sample. Copy the list as plain text into Exports/serato-to-xp2.txt.",
        ),
        "#451",
        controller="DDJ-XP2",
    ),
    Check(
        "xp2-lights-tab",
        QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2: the app lights each pad"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Close Serato first, or it repaints the pads. Open Check a Controller, pick DDJ-XP2 and its Lights "
            "tab: the app lights one pad at a time. Answer for each one, at least the first pad mode of both "
            "decks, and note the colours you see.",
        ),
        "#451",
        controller="DDJ-XP2",
        tool=TOOL_PROFILE_CHECK,
    ),
    Check(
        "lc1-colour-chart",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD LC-1: name the grid's colours"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Open the colour chart: the 32 grid pads light at once, each on another value. Type the colour each "
            "pad shows (\"blinking\" too), Next page up to value 127, then Save. Then Play the light show: each "
            "pad alone, then the whole grid in each colour named. Also try Colours or other channel… on a "
            "number, MUTE, SOLO or RECORD button that stays dark.",
        ),
        "#589",
        controller="Behringer CMD LC-1",
        tool=TOOL_COLOUR_CHART,
    ),
    Check(
        "lc1-button-lights",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD LC-1: find the lights of the buttons"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "The number, MUTE, SOLO and RECORD buttons have lights, but none answered on its own note with 0 or "
            "127. In Check a Controller → Lights, tick Lights marked as none too, light button 1 and open "
            "Colours or other channel…, On value 0, Off value 127. 1) Try every value. 2) Try every note, with "
            "On value 127, then 0, then 1. 3) When something lights, stop and write down the note and which "
            "control lit (maybe another one: the notes may be shifted). Do the same for button 5, MUTE 1, SOLO 1 "
            "and RECORD 1, then check the rule found on the last button of each row. Save each light found.",
        ),
        "#594",
        controller="Behringer CMD LC-1",
        tool=TOOL_PROFILE_CHECK,
    ),
    Check(
        "startup-buttons",
        QT_TRANSLATE_NOOP("HardwareSession", "Startup Check: each button opens its tool"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With the controllers plugged in, open the Startup Check and click a few of its buttons (probe "
            "the lights, make a scene…). Each should close the window and open the matching tool.",
        ),
        "#451",
        tool=TOOL_STARTUP_CHECK,
    ),
    Check(
        "macros-in-serato",
        QT_TRANSLATE_NOOP("HardwareSession", "Macros: each one does what its name says"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With Serato open and the controllers plugged in, press the pad of each macro (the macro list "
            "shows them) and watch Serato. Note any macro that does nothing or the wrong thing; a macro sent "
            "to the IAC bus needs Serato MIDI Learn first.",
        ),
        "#486",
        tool=TOOL_MACROS,
    ),
    Check(
        "deck-switch-together",
        QT_TRANSLATE_NOOP("HardwareSession", "Decks 1/3 and 2/4: does the deck warning show?"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With Serato open and the Live Monitor running, switch only the XDJ-XZ's left deck to 3 (SHIFT "
            "twice): a big warning must show over Serato, saying the DDJ-XP2 is still on deck 1. Switch the "
            "DDJ-XP2 to deck 3 too: the warning must go. Do the same on the right side (2 and 4). Neither "
            "controller switches when sent its own messages (test of 2026-11-28), so the app warns instead.",
        ),
        "#550",
        tool=TOOL_RECORD_SET,
    ),
    Check(
        "serato-output-spy",
        QT_TRANSLATE_NOOP("HardwareSession", "What does Serato send to the controllers when a deck switches?"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Install MIDI Monitor (free, snoize.com). In its window, under Spy on output to destinations, tick "
            "the XDJ-XZ and DDJ-XP2 outputs. With Serato open, switch the XDJ-XZ's left deck 1 to 3 and back, "
            "wait five seconds, then the DDJ-XP2's. Save the MIDI Monitor document (File, Save) and attach it "
            "to the issue: if Serato tells a controller which deck it is on, the app can tell the other one "
            "the same way.",
        ),
        "#550",
    ),
    Check(
        "xp2-follows-xz",
        QT_TRANSLATE_NOOP("HardwareSession", "The DDJ-XP2 follows the XDJ-XZ in Serato"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With the Live Monitor open, switch only the XDJ-XZ's left deck to 3 and click Let the DDJ-XP2 "
            "follow the XDJ-XZ when the warning offers it. In Serato's MIDI settings, untick the DDJ-XP2 and "
            "tick DJ MIDI Studio Follow with the DDJ-XP2 preset. Press a few DDJ-XP2 pads: Serato must play "
            "them on deck 3. Switch the XDJ-XZ back to deck 1: the pads go back to deck 1. Do the same on the "
            "right side (2 and 4).",
        ),
        "#550",
        controller="DDJ-XP2",
        tool=TOOL_LIVE_MONITOR,
    ),
    Check(
        "xz-decks-3-4-photo",
        QT_TRANSLATE_NOOP("HardwareSession", "XDJ-XZ decks 3 and 4 light the right side of its photo"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "With the photo of the XDJ-XZ open (Controller, Images), switch its left deck to 3 and press PLAY: "
            "the left PLAY must light. Switch its right deck to 4 and press PLAY: the right PLAY must light. "
            "Note any control that lights on the wrong side.",
        ),
        "#550",
        controller="XDJ-XZ",
        tool=TOOL_IMAGES,
    ),
    Check(
        "lc1-deck-per-column",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD LC-1: one deck per column of pads"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "In the Designer, open the CMD LC-1's surface, select a whole block of pads, choose a hot cue and "
            "set On decks to One deck per column. Click Export for Serato…, load a track on each deck and press the "
            "pads: each column must play its own deck (1 to 4).",
        ),
        "#413",
        controller="Behringer CMD LC-1",
        tool=TOOL_DESIGNER,
    ),
    Check(
        "lc1-knob-rings",
        QT_TRANSLATE_NOOP("HardwareSession", "CMD LC-1: the rings of LEDs of the sound knobs"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Close the DJ software. In the Designer, on the CMD LC-1's surface with a sound on a pad, select "
            "encoder 1, set Turns to Filter and leave Ring at rest on Where its sound stands. Turn the knob: its ring must follow it. Set Ring "
            "at rest to Off, then to an LED: the ring must show that at rest.",
        ),
        "#413",
        controller="Behringer CMD LC-1",
        tool=TOOL_DESIGNER,
    ),
    Check(
        "xp2-follow-deck-switch",
        QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2 following the XDJ-XZ: switch both to deck 3"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Turn on The DDJ-XP2 follows the XDJ-XZ's decks in Preferences and load a track with hot cues on deck 3. "
            "Start the capture. Switch the XDJ-XZ's left side to deck 3, then press SHIFT + INT on the DDJ-XP2 so it "
            "shows deck 3 too: the deck warning goes away, the XP2's pads show deck 3's hot cue colours and play deck 3.",
        ),
        "#550",
        controller="DDJ-XP2",
        capture=True,
        clean=True,
        expect=(
            Expected("XDJ-XZ", "Control Change", 3, 102, 127,
                     QT_TRANSLATE_NOOP("HardwareSession", "XDJ-XZ left side on deck 3")),
            Expected("DDJ-XP2", "Note On", 3, 60, 127,
                     QT_TRANSLATE_NOOP("HardwareSession", "DDJ-XP2 left side on deck 3 (SHIFT + INT)")),
        ),
    ),
    Check(
        "record-and-analyse",
        QT_TRANSLATE_NOOP("HardwareSession", "Record a set and analyse it"),
        QT_TRANSLATE_NOOP(
            "HardwareSession",
            "Click Record a live set, mix as usual (at least twenty minutes), then stop it in the Live Monitor "
            "and Analyse a set. Check the controls carry names, not CC numbers, and note the repeated gestures "
            "it finds: they make good macros.",
        ),
        "#488",
        tool=TOOL_RECORD_SET,
    ),
)

# The CMD LC-1 way, under each other controller the maintainer has, so it shows under its heading.
_EVERY_LIGHT_STEPS = QT_TRANSLATE_NOOP(
    "HardwareSession",
    "Close the DJ software, then follow Any controller: find every light (under Lights, any controller) with "
    "this controller: each light in turn (the app tries the other values, and reuses the one found for the "
    "rest of the row), the colour chart on its pads, Rings of LEDs… if its knobs have some, then the light "
    "show. Note what differs from the CMD LC-1.",
)
_EVERY_CONTROL_STEPS = QT_TRANSLATE_NOOP(
    "HardwareSession",
    "Close the DJ software. Check a Controller opens on this controller: press each control it frames, "
    "SHIFT layers and long presses when it asks. A control that sends something else is kept as it really "
    "is. The Audit tab then shows what is confirmed on your unit; note anything odd.",
)
EVERY_CONTROL_TITLE = QT_TRANSLATE_NOOP("HardwareSession", "{controller}: check every control")
EVERY_LIGHT_TITLE = QT_TRANSLATE_NOOP("HardwareSession", "{controller}: find every light")


def _slug(name: str) -> str:
    return "-".join("".join(char if char.isalnum() else " " for char in name.lower()).split())


def controller_benches(controllers: Iterable[str]) -> tuple[Check, ...]:
    """The test bench of each controller: every control, then every light, the way that worked on the CMD
    LC-1. Made for every controller of the catalog, so a new one comes with its bench."""
    benches: list[Check] = []
    for name in controllers:
        slug = _slug(name)
        benches.append(
            Check(f"{slug}-every-control", EVERY_CONTROL_TITLE, _EVERY_CONTROL_STEPS, "#451", controller=name,
                  tool=TOOL_PROFILE_CHECK)
        )
        benches.append(
            Check(f"{slug}-every-light", EVERY_LIGHT_TITLE, _EVERY_LIGHT_STEPS, "#602", controller=name,
                  tool=TOOL_LIGHTS)
        )
    return tuple(benches)


def _catalog_controllers() -> list[str]:
    from djmidi.catalog import all_controller_definitions

    return [definition.name for definition in all_controller_definitions()]


CHECKS += controller_benches(_catalog_controllers())


def check_title(check: Check, translate: Translate = untranslated) -> str:
    """A check's title in the interface language, its controller filled in."""
    return translate(check.title).replace("{controller}", check.controller)


CHECKS_BY_ID = {check.id: check for check in CHECKS}

# Checks that are not about one controller, by what they are about.
GROUP_SERATO = QT_TRANSLATE_NOOP("HardwareSession", "Serato")
GROUP_TRAKTOR = QT_TRANSLATE_NOOP("HardwareSession", "Traktor")
GROUP_LIGHTS = QT_TRANSLATE_NOOP("HardwareSession", "Lights, any controller")
GROUP_APP = QT_TRANSLATE_NOOP("HardwareSession", "The app")
_GROUP_OF = {
    "serato-learn": GROUP_SERATO,
    "serato-output-spy": GROUP_SERATO,
    "macros-in-serato": GROUP_SERATO,
    "traktor-import": GROUP_TRAKTOR,
    "traktor-learn-sync-hotcue": GROUP_TRAKTOR,
    "every-light": GROUP_LIGHTS,
    "atelier-led-probe": GROUP_LIGHTS,
    "pioneer-colours": GROUP_LIGHTS,
}


def group_of(check: Check) -> str:
    """The list heading a check goes under: its controller, else what it is about (English, to translate)."""
    return check.controller or _GROUP_OF.get(check.id, GROUP_APP)


def grouped_checks() -> list[tuple[str, list[Check]]]:
    """The checks by group: the controllers first (in the order they come), then Serato, Traktor, lights, the app."""
    groups: dict[str, list[Check]] = {}
    for check in CHECKS:
        groups.setdefault(group_of(check), []).append(check)
    rest = (GROUP_SERATO, GROUP_TRAKTOR, GROUP_LIGHTS, GROUP_APP)
    return [(name, items) for name, items in groups.items() if name not in rest] + [
        (name, groups[name]) for name in rest if name in groups
    ]


@dataclass(frozen=True)
class CapturedMessage:
    port: str
    event_type: str
    channel: int
    data1: int
    data2: int

    def text(self) -> str:
        return f"{self.port} · {self.event_type} ch {self.channel} · {self.data1} = {self.data2}"

    def to_dict(self) -> dict:
        return {
            "port": self.port,
            "event_type": self.event_type,
            "channel": self.channel,
            "data1": self.data1,
            "data2": self.data2,
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> CapturedMessage:
        return cls(
            str(data.get("port", "")),
            str(data["event_type"]),
            int(data["channel"]),
            int(data["data1"]),
            int(data["data2"]),
        )


def captured_from_event(event) -> CapturedMessage | None:
    """An input-direction ``MidiEvent`` as a captured message, else None."""
    if getattr(event, "direction", "in") != "in":
        return None
    try:
        return CapturedMessage(
            str(event.port),
            str(event.event_type),
            int(event.channel),
            int(event.data1),
            int(event.data2),
        )
    except TypeError, ValueError:
        return None


@dataclass
class CheckResult:
    status: str = TODO
    note: str = ""
    captured: list[CapturedMessage] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "note": self.note,
            "captured": [m.to_dict() for m in self.captured],
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> CheckResult:
        status = data.get("status", TODO)
        captured = []
        for item in data.get("captured", []) or []:
            try:
                captured.append(CapturedMessage.from_dict(item))
            except KeyError, TypeError, ValueError:
                continue
        return cls(
            status if status in STATUSES else TODO, str(data.get("note", "")), captured
        )


@dataclass
class HardwareSession:
    results: dict[str, CheckResult] = field(default_factory=dict)

    def result(self, check_id: str) -> CheckResult:
        return self.results.setdefault(check_id, CheckResult())

    def set_status(self, check_id: str, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        self.result(check_id).status = status

    def set_note(self, check_id: str, note: str) -> None:
        self.result(check_id).note = note

    def capture(self, check_id: str, message: CapturedMessage) -> bool:
        """Keeps the message (False once :data:`MAX_CAPTURED` are kept)."""
        captured = self.result(check_id).captured
        if len(captured) >= MAX_CAPTURED:
            return False
        captured.append(message)
        return True

    def clear_capture(self, check_id: str) -> None:
        self.result(check_id).captured.clear()

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUSES, 0)
        for check in CHECKS:
            counts[self.results.get(check.id, CheckResult()).status] += 1
        return counts

    def to_dict(self) -> dict:
        return {
            "format": FORMAT,
            "results": {
                key: value.to_dict()
                for key, value in self.results.items()
                if key in CHECKS_BY_ID
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> HardwareSession:
        if data.get("format") != FORMAT:
            raise ValueError("not a hardware session file")
        results = {}
        for key, value in (data.get("results") or {}).items():
            if key in CHECKS_BY_ID and isinstance(value, Mapping):
                results[key] = CheckResult.from_dict(value)
        return cls(results)


def save_session(session: HardwareSession, path: str | os.PathLike) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(
        json.dumps(session.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(part, path)


def load_session(path: str | os.PathLike) -> HardwareSession:
    """The saved session, or a fresh one when there is none or it can't be read."""
    path = Path(path)
    if not path.exists():
        return HardwareSession()
    try:
        return HardwareSession.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        _LOGGER.warning("Ignoring unreadable hardware session %s: %s", path, exc)
        return HardwareSession()


_NO_CAPTURE = QT_TRANSLATE_NOOP("HardwareSession", "Nothing captured yet.")
_NO_PRESS = QT_TRANSLATE_NOOP(
    "HardwareSession", "No press captured: {count} other message(s)."
)
_MATCHES = QT_TRANSLATE_NOOP(
    "HardwareSession", "Captured notes {numbers}: they match {source}."
)
_MATCHES_NONE = QT_TRANSLATE_NOOP(
    "HardwareSession", "Captured notes {numbers}: they match no known source."
)
_SUMMARY = QT_TRANSLATE_NOOP("HardwareSession", "{count} message(s) captured: {kinds}.")
_ALL_SEEN = QT_TRANSLATE_NOOP("HardwareSession", "✓ Everything expected was seen.")
_STILL_MISSING = QT_TRANSLATE_NOOP("HardwareSession", "Still to see: {missing}.")


def all_seen(check: Check, result: CheckResult) -> bool:
    """Whether a check with expected messages saw every one (False when it expects none)."""
    return bool(check.expect) and all(item.seen_in(result.captured) for item in check.expect)


def pressed_numbers(captured: Iterable[CapturedMessage]) -> tuple[int, ...]:
    """The distinct note numbers pressed (Note On, velocity > 0), in order."""
    numbers: list[int] = []
    for message in captured:
        if (
            message.event_type == "Note On"
            and message.data2 > 0
            and message.data1 not in numbers
        ):
            numbers.append(message.data1)
    return tuple(numbers)


def verdict(
    check: Check, result: CheckResult, translate: Translate = untranslated
) -> str:
    """What the capture says, in one sentence (empty for a check without capture)."""
    if not check.capture:
        return ""
    captured = result.captured
    if check.expect:
        missing = [translate(item.label) for item in check.expect if not item.seen_in(captured)]
        if not missing:
            return translate(_ALL_SEEN)
        return translate(_STILL_MISSING).format(missing=", ".join(missing))
    if not captured:
        return translate(_NO_CAPTURE)
    if check.compare:
        numbers = pressed_numbers(captured)
        if not numbers:
            return translate(_NO_PRESS).format(count=len(captured))
        text = ", ".join(str(number) for number in numbers)
        for source, expected in check.compare.items():
            if set(numbers) == set(expected):
                return translate(_MATCHES).format(
                    numbers=text, source=translate(source)
                )
        return translate(_MATCHES_NONE).format(numbers=text)
    kinds: dict[tuple[str, int, int], int] = {}
    for message in captured:
        key = (message.event_type, message.channel, message.data1)
        kinds[key] = kinds.get(key, 0) + 1
    described = ", ".join(
        f"{kind} ch {channel} #{number} ×{count}"
        for (kind, channel, number), count in kinds.items()
    )
    return translate(_SUMMARY).format(count=len(captured), kinds=described)


def report_text(
    session: HardwareSession,
    app_version: str | None = None,
    now: datetime | None = None,
) -> str:
    """The session as Markdown, in English (it goes into GitHub issues)."""
    now = now or datetime.now().astimezone()
    lines = [
        "## Hardware session report",
        "",
        f"- App version: {app_version or 'unknown'}",
        f"- Date: {now.strftime('%Y-%m-%d %H:%M')}",
    ]
    counts = session.counts()
    lines.append(
        "- "
        + ", ".join(f"{counts[status]} {STATUS_LABELS[status]}" for status in STATUSES)
    )
    for check in CHECKS:
        result = session.results.get(check.id, CheckResult())
        lines += [
            "",
            f"### {check_title(check)} ({check.issue})",
            "",
            f"- Result: **{STATUS_LABELS[result.status]}**",
        ]
        if result.note.strip():
            lines.append("- Note: " + " ".join(result.note.split()))
        said = verdict(check, result)
        if said:
            lines.append("- Capture: " + said)
        if result.captured:
            lines += (
                ["", "```"] + [message.text() for message in result.captured] + ["```"]
            )
    return "\n".join(lines)
