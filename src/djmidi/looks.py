"""The DJ's own looks for the live tools and the virtual controllers (Qt-free).

A look is six colours the DJ picks (the faceplate, its engraving, the screen, the screen's text, the keys and
their text); `tokens` turns them into every colour a machine is drawn with (the plate's top and bottom, its
edge catching the light, the screws, the screen's glow, the keys' sides). One file per look in the workspace's
`Looks` folder (`djmidi-look/1`); a file that doesn't read is left out, never an error."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import quote

from djmidi.i18n import QT_TRANSLATE_NOOP

FORMAT = "djmidi-look/1"
FOLDER = "Looks"
PREFIX = "custom:"  # a custom look's id: PREFIX + its file's stem
COLOURS = ("faceplate", "engrave", "screen", "screen_text", "keys", "key_text")
COLOUR_LABELS = {
    "faceplate": QT_TRANSLATE_NOOP("Looks", "Faceplate"),
    "engrave": QT_TRANSLATE_NOOP("Looks", "Engraving"),
    "screen": QT_TRANSLATE_NOOP("Looks", "Screen"),
    "screen_text": QT_TRANSLATE_NOOP("Looks", "Screen text"),
    "keys": QT_TRANSLATE_NOOP("Looks", "Keys"),
    "key_text": QT_TRANSLATE_NOOP("Looks", "Key text"),
}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass(frozen=True)
class CustomLook:
    name: str
    faceplate: str
    engrave: str
    screen: str
    screen_text: str
    keys: str
    key_text: str
    file: str = ""  # its file's stem once saved ("" = not saved yet)

    @property
    def id(self) -> str:
        return PREFIX + self.file

    def colour(self, key: str) -> str:
        return getattr(self, key)

    def with_colour(self, key: str, value: str) -> CustomLook:
        return replace(self, **{key: value})

    def to_json(self) -> dict[str, object]:
        return {"format": FORMAT, "name": self.name, "colours": {key: self.colour(key) for key in COLOURS}}

    @classmethod
    def from_json(cls, data: object, file: str = "") -> CustomLook | None:
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            return None
        colours = data.get("colours")
        name = data.get("name")
        if not isinstance(colours, dict) or not isinstance(name, str) or not name.strip():
            return None
        if not all(isinstance(colours.get(key), str) and _HEX.match(colours[key]) for key in COLOURS):
            return None
        return cls(name.strip(), *(colours[key].lower() for key in COLOURS), file=file)


# Where a new look starts: plain colour names, never a maker's.
STARTS: tuple[tuple[str, CustomLook], ...] = (
    (QT_TRANSLATE_NOOP("Looks", "Graphite, green screen"),
     CustomLook("", "#282d35", "#a9b4c2", "#07150e", "#7dffb2", "#333a44", "#e9eef5")),
    (QT_TRANSLATE_NOOP("Looks", "Silver, blue screen"),
     CustomLook("", "#d3d8de", "#3b4552", "#06121f", "#7cc8ff", "#eef1f4", "#1c2530")),
    (QT_TRANSLATE_NOOP("Looks", "Cream, amber screen"),
     CustomLook("", "#e8dcc2", "#5a4630", "#1a1006", "#ffb347", "#f5eddc", "#3a2c1c")),
    (QT_TRANSLATE_NOOP("Looks", "Night blue, white screen"),
     CustomLook("", "#1b2a45", "#9fb6d8", "#0d1522", "#eaf2ff", "#243656", "#dfe8f6")),
    (QT_TRANSLATE_NOOP("Looks", "Red, orange screen"),
     CustomLook("", "#8e1e22", "#f3d6cf", "#1d0705", "#ff7a3d", "#a8282d", "#fff1ec")),
)


# The library: ready-made looks inspired by the finishes seen on DJ gear (plain words, never a maker's name or
# a model's), offered as skins and live looks without making one. (id slug, label, look)
LIBRARY: tuple[tuple[str, str, CustomLook], ...] = (
    ("club-black", QT_TRANSLATE_NOOP("Looks", "Club black, blue screens"),
     CustomLook("", "#17191d", "#c9ced6", "#050b16", "#4fb3ff", "#24272d", "#eef1f5")),
    ("battle-black", QT_TRANSLATE_NOOP("Looks", "Battle black, red lights"),
     CustomLook("", "#141414", "#e6e6e6", "#120404", "#ff3b30", "#1f1f1f", "#ff5a52")),
    ("club-white", QT_TRANSLATE_NOOP("Looks", "White club mixer"),
     CustomLook("", "#eceef0", "#22262b", "#0b0f14", "#e8f1ff", "#ffffff", "#1a1d21")),
    ("rotary-silver", QT_TRANSLATE_NOOP("Looks", "Rotary mixer silver, amber"),
     CustomLook("", "#bfc3c8", "#2b2b2b", "#1a0f02", "#ffb000", "#d6d9dc", "#1f1f1f")),
    ("drum-machine-grey", QT_TRANSLATE_NOOP("Looks", "Drum machine grey, orange keys"),
     CustomLook("", "#3a3b3d", "#e9e4d8", "#0e0e0c", "#ffd34d", "#e8692c", "#1c1c1c")),
    ("vintage-cream", QT_TRANSLATE_NOOP("Looks", "Vintage cream, brown print"),
     CustomLook("", "#efe6cf", "#4a3a28", "#1c150b", "#ffcf70", "#d9c7a1", "#2e2418")),
    ("pad-controller", QT_TRANSLATE_NOOP("Looks", "Matte grey, cyan pads"),
     CustomLook("", "#2e3136", "#b8c2cc", "#041416", "#38e8ff", "#3a3e44", "#dff9ff")),
    ("studio-blue", QT_TRANSLATE_NOOP("Looks", "Studio blue"),
     CustomLook("", "#1f3550", "#d7e3f0", "#06101c", "#9ad1ff", "#2b4767", "#f0f6fc")),
    ("neon-night", QT_TRANSLATE_NOOP("Looks", "Neon night, magenta"),
     CustomLook("", "#1a1522", "#d9c8ee", "#12061a", "#ff4fd8", "#2a2036", "#fbe9ff")),
    ("lime-black", QT_TRANSLATE_NOOP("Looks", "Black, lime lights"),
     CustomLook("", "#161816", "#cfe8c0", "#071005", "#a6ff3b", "#222622", "#e9ffd9")),
    ("orange-keys", QT_TRANSLATE_NOOP("Looks", "White, orange transport keys"),
     CustomLook("", "#f1f1ef", "#2a2a2a", "#111111", "#ff8a1f", "#ff8a1f", "#1a1a1a")),
)
LIBRARY_PREFIX = "library:"


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def _hex(rgb: tuple[float, ...]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(value))):02x}" for value in rgb)


def mix(colour: str, other: str, share: float) -> str:
    """`colour` moved `share` (0..1) of the way to `other`."""
    a, b = _rgb(colour), _rgb(other)
    return _hex(tuple(x + (y - x) * share for x, y in zip(a, b, strict=True)))


def lightness(colour: str) -> float:
    r, g, b = _rgb(colour)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def tokens(look: CustomLook) -> dict[str, str]:
    """Every colour a machine is drawn with, from the look's six."""
    light = lightness(look.faceplate) > 0.55
    return {
        "face_top": mix(look.faceplate, "#ffffff", 0.08),
        "face_bottom": mix(look.faceplate, "#000000", 0.22),
        "face_edge": mix(look.faceplate, "#000000", 0.45 if light else 0.75),
        "face_light": mix(look.faceplate, "#ffffff", 0.55 if light else 0.2),
        "engrave": look.engrave,
        "screw": mix(look.faceplate, "#808080", 0.55),
        "screw_slot": mix(look.faceplate, "#000000", 0.6),
        "lcd_bg": look.screen,
        "lcd_bg2": mix(look.screen, look.screen_text, 0.1),
        "lcd_text": look.screen_text,
        "lcd_dim": mix(look.screen, look.screen_text, 0.35),
        "key_top": mix(look.keys, "#ffffff", 0.06),
        "key_bottom": mix(look.keys, "#000000", 0.18),
        "key_edge": mix(look.keys, "#000000", 0.5 if lightness(look.keys) > 0.55 else 0.7),
        "key_text": look.key_text,
    }


def _stem(name: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return stem or "look"


def load_all(folder: Path) -> list[CustomLook]:
    """Every look in `folder`, by name; unreadable files left out."""
    found: list[CustomLook] = []
    if not folder.is_dir():
        return found
    for path in sorted(folder.glob("*.json")):
        try:
            look = CustomLook.from_json(json.loads(path.read_text(encoding="utf-8")), file=path.stem)
        except (OSError, ValueError):
            continue
        if look is not None:
            found.append(look)
    return sorted(found, key=lambda look: (look.name.casefold(), look.file))


def save(folder: Path, look: CustomLook) -> CustomLook:
    """Writes `look` (its own file if it has one, else a new one named after it) and returns it with its file."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = look.file
    if not stem:
        base = stem = _stem(look.name)
        number = 2
        while (folder / f"{stem}.json").exists():
            stem = f"{base}-{number}"
            number += 1
    saved = replace(look, file=stem)
    path = folder / f"{stem}.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(saved.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    return saved


def export(look: CustomLook, path: Path) -> Path:
    """A copy of `look` to hand to another DJ (the same `djmidi-look/1` file, anywhere)."""
    path.write_text(json.dumps(look.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def import_file(folder: Path, path: Path) -> CustomLook | None:
    """Adds the look in `path` (another DJ's export) to `folder` as a new look; None if it isn't one."""
    try:
        look = CustomLook.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None
    return save(folder, look) if look is not None else None


def delete(folder: Path, look: CustomLook) -> None:
    if look.file:
        (folder / f"{look.file}.json").unlink(missing_ok=True)



PROJECT_REPO = "guillain/DJ-MIDI-Studio"
LIBRARY_LABEL = "look"


def library_issue_url(look: CustomLook, repo: str = PROJECT_REPO) -> str:
    """A pre-filled GitHub issue proposing `look` for the library (the DJ's browser opens it; nothing is sent by
    the app). In English, for the project: the colours and the look file, and what finish inspired it, in
    plain words (never a maker's name or a model's)."""
    lines = [
        f"A look proposed for the library of DJ MIDI Studio: **{look.name}**.",
        "",
        "| Part | Colour |",
        "|---|---|",
        *(f"| {key.replace('_', ' ')} | `{look.colour(key)}` |" for key in COLOURS),
        "",
        "**What inspired it** (the finish of a kind of DJ gear, in plain words, no brand or model names):",
        "",
        "",
        "<details><summary>The look file</summary>",
        "",
        "```json",
        json.dumps(look.to_json(), indent=2),
        "```",
        "",
        "</details>",
    ]
    return (
        f"https://github.com/{repo}/issues/new?labels={quote(LIBRARY_LABEL)}"
        f"&title={quote('Look for the library: ' + look.name)}&body={quote(chr(10).join(lines))}"
    )
