"""Categories for the functions a controller's keys can be given: Transport,
Hot cues, Loops, Effects... so a DJ finds "Loop roll" under Loops instead of
in one long alphabetical list.

A tag's category comes from nothing but its own words, like its label in
`function_names` (`auto_loop_roll_specific_length` -> Loops, `effect_slot_
parameter_1` -> Effects): no meaning is inferred that the tag doesn't say. A
tag whose words say nothing about what it does (`codfather_st`, whose meaning
is unconfirmed) stays in Other. Order matters: the first rule whose words the
tag contains wins (`flip_loop_snap` is a Flip function, not a loop).

Qt-free; the labels are marked for translation (context `FunctionCategories`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from djmidi.i18n import QT_TRANSLATE_NOOP, Translate, untranslated


@dataclass(frozen=True)
class FunctionCategory:
    key: str
    label: str  # English, marked; shown through `translate`


TRANSPORT = FunctionCategory("transport", QT_TRANSLATE_NOOP("FunctionCategories", "Transport"))
HOT_CUES = FunctionCategory("hot_cues", QT_TRANSLATE_NOOP("FunctionCategories", "Hot cues"))
LOOPS = FunctionCategory("loops", QT_TRANSLATE_NOOP("FunctionCategories", "Loops"))
BEAT_JUMP = FunctionCategory("beat_jump", QT_TRANSLATE_NOOP("FunctionCategories", "Beat jump"))
TEMPO = FunctionCategory("tempo", QT_TRANSLATE_NOOP("FunctionCategories", "Tempo and key"))
BEAT_GRID = FunctionCategory("beat_grid", QT_TRANSLATE_NOOP("FunctionCategories", "Beat grid and quantize"))
EFFECTS = FunctionCategory("effects", QT_TRANSLATE_NOOP("FunctionCategories", "Effects"))
SAMPLER = FunctionCategory("sampler", QT_TRANSLATE_NOOP("FunctionCategories", "Sampler"))
FLIP = FunctionCategory("flip", QT_TRANSLATE_NOOP("FunctionCategories", "Flip"))
MIXER = FunctionCategory("mixer", QT_TRANSLATE_NOOP("FunctionCategories", "Mixer"))
LIBRARY = FunctionCategory("library", QT_TRANSLATE_NOOP("FunctionCategories", "Library and loading"))
DISPLAY = FunctionCategory("display", QT_TRANSLATE_NOOP("FunctionCategories", "Screen and layout"))
DVS = FunctionCategory("dvs", QT_TRANSLATE_NOOP("FunctionCategories", "DVS and inputs"))
MODIFIERS = FunctionCategory("modifiers", QT_TRANSLATE_NOOP("FunctionCategories", "Modifiers (SHIFT)"))
OTHER = FunctionCategory("other", QT_TRANSLATE_NOOP("FunctionCategories", "Other"))

#: In the order a DJ meets them on a deck, Other last.
CATEGORIES: tuple[FunctionCategory, ...] = (
    TRANSPORT, HOT_CUES, LOOPS, BEAT_JUMP, TEMPO, BEAT_GRID, EFFECTS, SAMPLER, FLIP, MIXER, LIBRARY, DISPLAY, DVS,
    MODIFIERS, OTHER,
)

# (words the tag contains, category), first match wins. Each word is one of
# the tag's own "_"-separated words (or a run of them).
_RULES: tuple[tuple[tuple[str, ...], FunctionCategory], ...] = (
    (("flip",), FLIP),
    (("modifier",), MODIFIERS),
    (("dvs",), DVS),
    (("audio_deck_setup",), DVS),
    (("effect",), EFFECTS),
    (("sample_player",), SAMPLER),
    (("beat_jump",), BEAT_JUMP),
    (("loop",), LOOPS),
    (("cue_point",), HOT_CUES),
    (("quantize",), BEAT_GRID),
    (("grid",), BEAT_GRID),
    (("pitch",), TEMPO),
    (("key_shift",), TEMPO),
    (("keylock",), TEMPO),
    (("library",), LIBRARY),
    (("load_track",), LIBRARY),
    (("next_track",), LIBRARY),
    (("eject",), LIBRARY),
    (("gain",), MIXER),
    (("crossfader",), MIXER),
    (("layout",), DISPLAY),
    (("widget",), DISPLAY),
    (("decks_displayed",), DISPLAY),
    (("sync",), TRANSPORT),  # next to Play and Cue, where a deck has it
    (("play",), TRANSPORT),
    (("cue",), TRANSPORT),
    (("censor",), TRANSPORT),
    (("slip_mode",), TRANSPORT),
    (("instant_double",), TRANSPORT),
)


def _has_words(tag: str, words: str) -> bool:
    """Whether `words` ("load_track") is a run of whole words of `tag`."""
    return f"_{words}_" in f"_{tag}_"


def category_of(tag: str) -> FunctionCategory:
    """The category a function tag's own words put it in; Other when they say nothing."""
    for words, category in _RULES:
        if any(_has_words(tag, each) for each in words):
            return category
    return OTHER


def grouped(tags: Iterable[str]) -> list[tuple[FunctionCategory, list[str]]]:
    """`tags` by category, in `CATEGORIES` order (empty ones left out); each
    category keeps the tags' order."""
    by_key: dict[str, list[str]] = {}
    for tag in tags:
        by_key.setdefault(category_of(tag).key, []).append(tag)
    return [(category, by_key[category.key]) for category in CATEGORIES if category.key in by_key]


def category_label(category: FunctionCategory, translate: Translate = untranslated) -> str:
    return translate(category.label)


__all__ = ["CATEGORIES", "OTHER", "FunctionCategory", "category_label", "category_of", "grouped"]
