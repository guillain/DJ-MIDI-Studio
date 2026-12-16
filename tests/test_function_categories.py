from djmidi.function_categories import CATEGORIES, OTHER, category_of, grouped
from djmidi.function_names import FUNCTION_NAMES


def test_every_known_function_has_a_category_from_its_own_words():
    others = sorted(tag for tag in FUNCTION_NAMES if category_of(tag) is OTHER)
    assert others == ["codfather_fx", "codfather_st"]  # meaning unconfirmed: nothing inferred
    assert category_of("auto_loop_roll_specific_length").key == "loops"
    assert category_of("flip_loop_snap").key == "flip"  # first rule wins: a Flip function
    assert category_of("cue_point").key == "hot_cues" and category_of("cue").key == "transport"
    assert category_of("sync").key == "transport" and category_of("pitch_slider").key == "tempo"
    assert category_of("loaded").key == "other"  # whole words only: not "load"
    assert category_of("some_unknown_tag") is OTHER


def test_grouped_keeps_the_category_order_and_leaves_empty_ones_out():
    groups = grouped(["track_gain", "play", "codfather_st", "cue_point", "sync"])
    assert [category.key for category, _tags in groups] == ["transport", "hot_cues", "mixer", "other"]
    assert groups[0][1] == ["play", "sync"]
    assert len({category.key for category in CATEGORIES}) == len(CATEGORIES)
