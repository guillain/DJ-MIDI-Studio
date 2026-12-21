"""Pad sounds per scene (2026-12-21): each scene can keep its own sounds; one without plays the default set."""

from djmidi import pad_sounds
from djmidi.atelier import surface as model
from djmidi.sampler import LOOP, ONE_SHOT, PadSound


def _surface():
    surface = model.Surface("My pads")
    first = surface.add("pad", 0, 0)
    second = surface.add("pad", 1, 0)
    knob = surface.add("knob", 2, 0)
    first.sound = PadSound("kick.wav", ONE_SHOT)
    return surface, first, second, knob


def test_a_scene_keeps_its_own_sounds_and_the_others_play_the_default_set():
    surface, first, second, _knob = _surface()
    surface.use_sound_scene("Dub")
    assert first.sound.path == "kick.wav"  # no own set yet: the default one
    first.sound, second.sound = PadSound("siren.wav", LOOP), PadSound("horn.wav", ONE_SHOT)
    surface.use_sound_scene("Tek")
    assert first.sound.path == "kick.wav" and second.sound is None
    assert surface.has_own_sounds("Dub") and not surface.has_own_sounds("Tek")  # Tek untouched: follows
    surface.use_sound_scene("")
    first.sound = PadSound("kick2.wav", ONE_SHOT)  # the default set changes
    surface.use_sound_scene("Tek")
    assert first.sound.path == "kick2.wav"  # Tek follows it
    surface.use_sound_scene("Dub")
    assert (first.sound.path, second.sound.path) == ("siren.wav", "horn.wav")
    surface.follow_default_sounds("Dub")
    assert first.sound.path == "kick2.wav" and not surface.has_own_sounds("Dub")


def test_the_sets_are_saved_and_the_file_keeps_the_default_set_in_the_controls(tmp_path):
    surface, first, second, _knob = _surface()
    surface.use_sound_scene("Dub")
    first.sound = None  # silent in Dub
    second.sound = PadSound("horn.wav", LOOP)
    model.save(surface, tmp_path)  # saved while showing Dub
    assert surface.sound_scene == "Dub" and second.sound.path == "horn.wav"  # still showing Dub
    [again] = model.load_all(tmp_path)
    assert again.sound_scene == ""
    assert again.controls[0].sound.path == "kick.wav" and again.controls[1].sound is None
    again.use_sound_scene("Dub")
    assert again.controls[0].sound is None and again.controls[1].sound.mode == LOOP


def test_the_live_map_plays_the_active_scenes_sounds(tmp_path):
    surface, first, _second, _knob = _surface()
    surface.use_sound_scene("Dub")
    first.sound = PadSound("siren.wav", LOOP)
    model.save(surface, tmp_path)
    paths = lambda scene: [s.path for s in pad_sounds.build(str(tmp_path), scene=scene).sounds()]
    assert paths("Default") == ["kick.wav"]
    assert paths("Dub") == ["siren.wav"]
    assert paths("Tek") == ["kick.wav"]


def test_the_designer_shows_and_edits_the_sounds_of_the_chosen_scene(tmp_path):
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner(directory=lambda: tmp_path)
    designer.scene_names = lambda: ["Default", "Dub", "Tek"]
    canvas = designer.canvas
    designer.surface.name = "Pads"
    pad = canvas.add("pad", (designer.surface.panels[0].id, 0, 0))
    canvas.drop_sound(str(tmp_path / "kick.wav"), (pad.panel, pad.column, pad.row))
    designer.fill_sound_scenes()
    combo = designer.sound_scene_combo
    assert [combo.itemText(i) for i in range(combo.count())] == ["Every scene", "Dub", "Tek"]  # Default = Every scene
    combo.setCurrentIndex(combo.findData("Dub"))
    assert pad.sound.name == "kick" and designer.sound_scene_default.isHidden()  # follows Every scene
    canvas.drop_sound(str(tmp_path / "siren.wav"), (pad.panel, pad.column, pad.row))
    assert not designer.sound_scene_default.isHidden()  # Dub has its own sounds now
    combo.setCurrentIndex(combo.findData("Tek"))
    assert pad.sound.name == "kick"
    [saved] = model.load_all(tmp_path)
    assert saved.controls[0].sound.name == "kick" and saved.sound_sets["Dub"][pad.name].name == "siren"
    combo.setCurrentIndex(combo.findData("Dub"))
    designer.sound_scene_default.click()
    assert pad.sound.name == "kick" and designer.sound_scene_default.isHidden()
    assert "Dub" not in model.load_all(tmp_path)[0].sound_sets


def test_switching_the_apps_scene_switches_the_designer_and_the_pads():
    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    window._pad_sound_map = object()
    window._set_active_sync_scene("Dub")
    assert window.surface_designer.sound_scene == "Dub"
    assert window._pad_sound_map is None  # read again with Dub's sounds
