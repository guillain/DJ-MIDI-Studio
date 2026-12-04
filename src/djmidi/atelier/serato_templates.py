"""How Serato DJ Pro saves one binding, per function, copied from real files.

Each template is one mapping element exactly as it appears in a real Serato
mapping file kept in the repository (`tests/test_serato_export.py` checks
each one against its file):

- ``data/serato/serato-5.1-iac-learn.xml.zip``: the maintainer's own MIDI
  Learn in Serato DJ Pro 5.1 (2026-11-22, `serato_learn.STEPS`): Play, Sync
  and hot cues on a generic MIDI port. (The repository copy keeps one copy of each
  trigger; Serato saved nine, see `serato_export.COPIES`.) Its ``output`` block (the LED values
  Serato chose by itself) is kept.
- ``data/xdj_xz-ddj_xp2-4decks.xml`` (Serato 4.0.9): the maintainer's live
  configuration. Only the ``click`` block is kept: its LED values were set
  for those Pioneer machines.

- ``data/serato/serato-5.2-cc-learn.xml.zip``: the maintainer's MIDI Learn
  in Serato DJ Pro 5.2 (2026-12-04) of the first effect's first knob from an
  XDJ-XZ knob, the first real knob binding (a control change). Serato saved
  it nine times too once the preset was reloaded. Its ``deck_set="DJ Effects"``
  ``deck_id``/``slot_id`` say which effect and knob, not a deck: the template is
  written as learned (``fixed``) and only on a control sending a control change.

- ``data/serato/serato-5.2-shift.xml.zip``: a SHIFT layer (2026-12-04) written
  by hand after DJ TechTools' 2018 articles, loaded in Serato DJ Pro 5.2, which
  saved it back in this form (nine copies, the ``deck_set``/``deck_id``/``slot_id``
  and output blocks added by Serato); played on a DDJ-XP2: one pad held as
  ``modifier_1`` turned the other pad's hot cue 1 into Play. (From the IAC bus
  the modifier never turned on.) `SHIFT_CONDITION` is its ``<case>`` test.

That learn also fixes the numbering: deck 1 is ``deck_id="0"``, hot cue 1 is
``cue_point`` ``slot_id="0"``. A function missing here has no real binding
to copy and is not exported.
"""

from __future__ import annotations

from dataclasses import dataclass

LEARN_5_1 = "data/serato/serato-5.1-iac-learn.xml.zip"
LIVE_4_0 = "data/xdj_xz-ddj_xp2-4decks.xml"
CC_LEARN_5_2 = "data/serato/serato-5.2-cc-learn.xml.zip"
SHIFT_5_2 = "data/serato/serato-5.2-shift.xml.zip"
SHIFT_TAG = "modifier_1"
# The attributes of the <modifier_1> test in each <case> of that file; cmp_value "off" or "on" is added.
SHIFT_CONDITION = {"deck_set": "Default", "deck_id": "0", "slot_id": "0", "operator": "equal"}

# The <midi app="..."> of the newest real file (the 5.1 learn).
APP = " 5.1.0.25"


@dataclass(frozen=True)
class Template:
    source: str  # repository path of the real file
    click: str  # the mapping element under <userio event="click">
    output: str | None = None  # under <userio event="output">, when kept
    event_type: str = "Note On"  # the message type of the real binding
    fixed: bool = False  # written as learned: its deck_id/slot_id are not the surface's deck


TEMPLATES: dict[str, Template] = {
    "play": Template(
        LEARN_5_1,
        """<play deck_set="Default" deck_id="1" slot_id="0">
    <translation action_on="press" behaviour="toggle"/>
</play>""",
        """<play deck_set="Default" deck_id="1" slot_id="0">
    <translation action_on="any">
        <alias name="on" value="127"/>
        <alias name="off" value="0"/>
    </translation>
</play>""",
    ),
    "sync": Template(
        LEARN_5_1,
        """<sync deck_set="Default" deck_id="1" slot_id="0">
    <translation action_on="any" behaviour="explicit"/>
</sync>""",
        """<sync deck_set="Default" deck_id="1" slot_id="0">
    <translation action_on="any">
        <alias name="on" value="127"/>
        <alias name="off" value="0"/>
    </translation>
</sync>""",
    ),
    "cue_point": Template(
        LEARN_5_1,
        """<cue_point deck_set="Default" deck_id="0" slot_id="7">
    <translation action_on="any" behaviour="explicit"/>
</cue_point>""",
        """<cue_point deck_set="Default" deck_id="0" slot_id="7">
    <translation action_on="any">
        <alias name="on" value="127"/>
        <alias name="off" value="0"/>
        <alias name="disabled" value="0"/>
    </translation>
</cue_point>""",
    ),
    "auto_loop_specific_length": Template(
        LIVE_4_0,
        """<auto_loop_specific_length deck_set="Default" deck_id="3" slot_id="8">
    <translation action_on="any" behaviour="explicit"/>
</auto_loop_specific_length>""",
    ),
    "auto_loop_roll_specific_length": Template(
        LIVE_4_0,
        """<auto_loop_roll_specific_length deck_set="Default" deck_id="3" slot_id="5">
    <translation action_on="any" behaviour="explicit"/>
</auto_loop_roll_specific_length>""",
    ),
    "codfather_st": Template(
        LIVE_4_0,
        """<codfather_st deck_set="Default" deck_id="3" slot_id="1">
    <translation action_on="press" behaviour="toggle"/>
</codfather_st>""",
    ),
    "codfather_fx": Template(
        LIVE_4_0,
        """<codfather_fx deck_set="Default" deck_id="0" slot_id="0">
    <translation action_on="press" behaviour="toggle"/>
</codfather_fx>""",
    ),
    SHIFT_TAG: Template(
        SHIFT_5_2,
        """<modifier_1 deck_set="Default" deck_id="0" slot_id="0">
    <translation action_on="any" behaviour="explicit"/>
</modifier_1>""",
        """<modifier_1 deck_set="Default" deck_id="0" slot_id="0">
    <translation action_on="any">
        <alias name="on" value="127"/>
        <alias name="off" value="0"/>
    </translation>
</modifier_1>""",
        fixed=True,
    ),
    "effect_level_1_slot_parameter_1": Template(
        CC_LEARN_5_2,
        """<effect_level_1_slot_parameter_1 deck_set="DJ Effects" deck_id="0" slot_id="1">
    <translation action_on="any" behaviour="explicit"/>
</effect_level_1_slot_parameter_1>""",
        """<effect_level_1_slot_parameter_1 deck_set="DJ Effects" deck_id="0" slot_id="1">
    <translation action_on="any">
        <alias name="Default Value" value="0"/>
        <alias name="60%" value="0"/>
    </translation>
</effect_level_1_slot_parameter_1>""",
        event_type="Control Change",
        fixed=True,
    ),
}

__all__ = ["APP", "CC_LEARN_5_2", "SHIFT_5_2", "SHIFT_CONDITION", "SHIFT_TAG", "TEMPLATES", "Template"]
