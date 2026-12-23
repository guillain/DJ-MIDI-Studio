"""Designer → Export for Serato: every binding copied from a real Serato file."""

import copy
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

from djmidi.atelier import serato_export
from djmidi.atelier import surface as model
from djmidi.atelier.serato_templates import APP, LEARN_5_1, TEMPLATES

ROOT = Path(__file__).resolve().parents[1]


def _real_file(source: str) -> ET.Element:
    path = ROOT / source
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            [name] = archive.namelist()
            return ET.fromstring(archive.read(name))
    return ET.parse(path).getroot()


def _text(element: ET.Element) -> str:
    element = copy.deepcopy(element)
    element.tail = None
    ET.indent(element, space="    ")
    return ET.tostring(element, encoding="unicode").replace(" />", "/>")


@pytest.mark.parametrize("tag", sorted(TEMPLATES))
def test_each_template_is_a_real_binding(tag):
    template = TEMPLATES[tag]
    root = _real_file(template.source)
    for event, text in (("click", template.click), ("output", template.output)):
        if text is None:
            continue
        found = {_text(e) for userio in root.iter("userio") if userio.get("event") == event for e in userio if e.tag == tag}
        assert text in found, (tag, event)


def test_the_serato_learn_rebuilt_from_a_surface_is_the_same_file():
    """The maintainer's Serato 5.1 learn, drawn in the Designer, exports as Serato saved it."""
    learn = _real_file(LEARN_5_1)
    surface = model.Surface("Learn")
    for index, element in enumerate(learn.findall("control")):
        control = surface.add("pad", index % model.COLUMNS, index // model.COLUMNS)
        surface.learn(control, model.NOTE, int(element.get("channel")), int(element.get("control")))
        binding = element.find("userio[@event='click']")[0]
        deck = int(binding.get("deck_id")) + 1
        control.set_function("normal", deck, model.Function(binding.tag, int(binding.get("slot_id"))))
    result = serato_export.export(surface)
    assert result.skipped == []
    exported = ET.fromstring(result.xml())
    assert exported.get("app") == learn.get("app") == APP
    assert sorted({_text(c) for c in exported}) == sorted(_text(c) for c in learn)
    # every trigger nine times, as Serato 5.1 saves its own files
    assert len(exported) == serato_export.COPIES * len(learn) and serato_export.COPIES == 9


def test_what_cannot_go_to_serato_is_said():
    surface = model.Surface("T")
    pad = surface.add("pad", 0, 0)
    pad.set_function("normal", 1, model.Function("cue_point", 1))
    pad.set_function("normal", 3, model.Function("play"))  # a second deck
    pad.set_function("shift", 1, model.Function("sync"))
    knob = surface.add("knob", 1, 0)
    knob.set_function("normal", 2, model.Function("play"))  # a control change
    other = surface.add("button", 2, 0)
    other.set_function("normal", 1, model.Function("censor"))  # no real binding here
    pitch = surface.add("fader", 3, 0)
    surface.learn(pitch, model.PITCH_BEND, 1, 0)
    pitch.set_function("normal", 1, model.Function("effect_level_1_slot_parameter_1"))  # Pitch Bend, not a CC
    result = serato_export.export(surface)
    assert result.exported == [("Pad 1", "Hot cue 2 · deck 1")]
    reasons = [why for _name, why in result.skipped]
    assert any("SHIFT" in why for why in reasons)
    assert any("deck 3" in why and "deck 1 is kept" in why for why in reasons)
    assert any("control change" in why for why in reasons)
    assert any("no real Serato file binds" in why for why in reasons)
    assert any("sends Pitch Bend" in why for why in reasons)
    control, *copies = ET.fromstring(result.xml())
    assert len(copies) == serato_export.COPIES - 1
    assert (control.get("channel"), control.get("event_type"), control.get("control")) == ("1", "Note On", "36")
    click = control.find("userio[@event='click']/cue_point")
    assert (click.get("deck_id"), click.get("slot_id")) == ("0", "1")


def test_the_effect_knob_exports_as_serato_learned_it():
    """The maintainer's Serato 5.2 learn of an XDJ-XZ knob on the first effect's first knob."""
    from djmidi.atelier.serato_templates import CC_LEARN_5_2

    [learned] = _real_file(CC_LEARN_5_2).findall("control")
    surface = model.Surface("FX")
    knob = surface.add("knob", 0, 0)
    surface.learn(knob, model.CC, 5, 83)
    knob.set_function("normal", 3, model.Function("effect_level_1_slot_parameter_1"))
    pad = surface.add("pad", 1, 0)
    pad.set_function("normal", 1, model.Function("effect_level_1_slot_parameter_1"))
    result = serato_export.export(surface)
    assert result.exported == [("Knob 1", "Effect level 1 slot parameter 1 · as Serato learned it")]
    assert [why for _name, why in result.skipped] == [
        "Effect level 1 slot parameter 1: Serato binds it to a knob or fader (control change); this control sends a note"
    ]
    exported = ET.fromstring(result.xml()).findall("control")
    assert len(exported) == serato_export.COPIES
    assert {_text(c) for c in exported} == {_text(learned)}


def _without_outputs(element: ET.Element) -> str:
    element = copy.deepcopy(element)
    for parent in [element, *element.iter("case")]:
        for userio in parent.findall("userio[@event='output']"):
            parent.remove(userio)
    return _text(element)


def test_the_shift_layer_exports_as_serato_saved_and_played_it():
    """A pad held as Modifier 1 turned another pad's hot cue 1 into Play on a DDJ-XP2 in Serato 5.2."""
    from djmidi.atelier.serato_templates import SHIFT_5_2

    real = {c.get("control"): c for c in _real_file(SHIFT_5_2).findall("control")}
    surface = model.Surface("SHIFT")
    shift = surface.add("pad", 0, 0)
    surface.learn(shift, model.NOTE, 1, 60)
    shift.set_function("normal", 1, model.Function("modifier_1"))
    pad = surface.add("pad", 1, 0)
    surface.learn(pad, model.NOTE, 1, 61)
    pad.set_function("normal", 1, model.Function("cue_point", 0))
    pad.set_function("shift", 1, model.Function("play"))
    result = serato_export.export(surface)
    assert result.skipped == []
    assert ("Pad 2", "Play · deck 1 · with SHIFT held") in result.exported
    exported = ET.fromstring(result.xml()).findall("control")
    assert len(exported) == serato_export.COPIES * 2
    by_note = {c.get("control"): c for c in exported}
    assert _text(by_note["60"]) == _text(real["60"])
    assert _without_outputs(by_note["61"]) == _without_outputs(real["61"])
    # without a SHIFT button the layer is left out, with the way to fix it
    shift.set_function("normal", 1, None)
    reasons = [why for _name, why in serato_export.export(surface).skipped]
    assert reasons == ["Play on SHIFT: first give one button the function Modifier 1, it becomes SHIFT in Serato"]


def test_the_designer_exports_and_reports(tmp_path, monkeypatch):
    from djmidi.gui import surface_designer as gui

    reports = []
    monkeypatch.setattr(gui, "show_list", lambda *args, **kwargs: reports.append(args))
    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    assert designer.export_to_serato(tmp_path / "x.xml") is None  # nothing set yet
    assert "Nothing to export" in designer.touch_label.text()
    pad = designer.canvas.add("pad")
    pad.set_function("normal", 2, model.Function("play"))
    path = designer.export_to_serato(tmp_path / "mine.xml")
    assert path.read_text(encoding="utf-8").startswith('<midi app=" 5.1.0.25">')
    [report] = reports
    assert "1 controls saved in mine.xml" in report[2]
    assert report[4] == [("Pad 1", "Exported", "Play · deck 2")]


def test_the_cheat_sheet_shows_each_function_per_layer_and_deck(tmp_path):
    from djmidi.atelier import surface_sheet
    from djmidi.gui import surface_designer as gui

    surface = model.Surface("My <XP2>")
    assert "No function set yet" in surface_sheet.to_html(surface)
    pad = surface.add("pad", 0, 0)
    pad.colour = model.COLOURS[0]
    pad.set_function("normal", 1, model.Function("cue_point", 0))
    pad.set_function("normal", 2, model.Function("play"))
    page = surface_sheet.to_html(surface)
    assert "My &lt;XP2&gt;" in page and "Hot cue 1" in page and "Deck 2</span> Play" in page
    assert "With SHIFT held" not in page and surface_sheet.layers_with_functions(surface) == ["normal"]
    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    opened = []
    designer.open_url = opened.append
    designer.canvas.add("knob").set_function("normal", 1, model.Function("play"))
    designer._on_changed()
    assert "1 functions can't go to Serato yet" in designer.status_label.text()
    path = designer.make_cheat_sheet(tmp_path / "sheet.html")
    assert "Play" in path.read_text(encoding="utf-8") and opened[0].toLocalFile() == str(path)


def test_a_real_serato_mapping_becomes_a_surface_and_exports_back():
    """The maintainer's 4-deck config: every trigger and click binding survives import → export."""
    from djmidi import parser
    from djmidi.atelier import surface_from_serato

    path = ROOT / "data" / "xdj_xz-ddj_xp2-4decks.xml"
    config = parser.parse_file(path)
    result = surface_from_serato.surface_from_config(config, "Live")
    assert result.skipped == [] and len(result.surface.controls) == 64 and result.surface.rows == 8

    def bindings(root):
        seen = {}
        for control in root.findall("control"):
            key = (control.get("channel"), control.get("event_type"), control.get("control"))
            click = control.find("userio[@event='click']")
            seen.setdefault(key, sorted((e.tag, e.get("deck_id"), e.get("slot_id")) for e in click))
        return seen

    exported = serato_export.export(result.surface)
    assert exported.skipped == []
    assert bindings(ET.fromstring(exported.xml())) == bindings(ET.parse(path).getroot())


def test_what_the_import_leaves_out_is_said():
    from djmidi import parser
    from djmidi.atelier import surface_from_serato

    config = parser.parse_string(
        '<midi app=" 5.1.0.25">'
        '<control channel="1" event_type="Note On" control="5"><userio event="click">'
        '<play deck_set="Default" deck_id="0" slot_id="0"><translation action_on="press" behaviour="toggle"/></play>'
        '<sync deck_set="Default" deck_id="0" slot_id="0"><translation action_on="any" behaviour="explicit"/></sync>'
        '<play deck_set="Default" deck_id="7" slot_id="0"><translation action_on="any"/></play>'
        "</userio><case><condition><modifier_1 operator=\"equal\" cmp_value=\"on\"/></condition>"
        '<userio event="click"><sync deck_set="Default" deck_id="0" slot_id="0"><translation action_on="any"/></sync>'
        "</userio></case></control>"
        '<control channel="1" event_type="Pitch Bend" control="0"/>'
        "</midi>"
    )
    result = surface_from_serato.surface_from_config(config, "T")
    [pad] = result.surface.controls
    assert pad.function("normal", 1) == model.Function("play") and pad.message() == (model.NOTE, 1, 5)
    reasons = " | ".join(why for _name, why in result.skipped)
    for words in ("second function", "deck_id 7", "layer (case)", "Pitch Bend"):
        assert words in reasons


def test_the_designer_reads_a_serato_mapping(tmp_path, monkeypatch):
    from djmidi.gui import surface_designer as gui

    reports = []
    monkeypatch.setattr(gui, "show_list", lambda *args, **kwargs: reports.append(args))
    source = ROOT / "data" / "xdj_xz-ddj_xp2-4decks.xml"
    before = source.read_bytes()
    designer = gui.SurfaceDesigner(directory=lambda: tmp_path)
    surface = designer.from_serato_mapping(source)
    assert surface.name == "xdj_xz-ddj_xp2-4decks" and designer.surface.name == surface.name and not reports
    assert "64 controls read" in designer.touch_label.text() and source.read_bytes() == before
    assert designer.canvas.height() >= designer.canvas.cell_rect(0, 7).bottom()  # all 8 rows drawn
    assert designer.from_serato_mapping(source).name == "xdj_xz-ddj_xp2-4decks 2"
    broken = tmp_path / "broken.xml"
    broken.write_text("<midi", encoding="utf-8")
    assert designer.from_serato_mapping(broken) is None and "Could not read" in designer.touch_label.text()
