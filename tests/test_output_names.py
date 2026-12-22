from djmidi import output_names


def test_only_the_pairs_heard_on_the_xdj_xz_are_named():
    assert output_names.mixer_channel("XDJ-XZ", 0) == 1
    assert output_names.mixer_channel("Pioneer xdj-xz", 2) == 2
    assert output_names.mixer_channel("XDJ-XZ", 4) == 3
    assert output_names.mixer_channel("XDJ-XZ", 6) == 4
    assert output_names.mixer_channel("XDJ-XZ", 8) is None  # the master, not a channel
    assert output_names.place("XDJ-XZ", 8) == "master"
    assert output_names.place("XDJ-XZ", 10) == "headphones"
    assert output_names.place("XDJ-XZ", 12) is None  # no such pair: no guess
    assert output_names.mixer_channel("MacBook Pro Speakers", 0) is None
    assert output_names.mixer_channel("", 0) is None


def test_the_designer_names_the_pairs_of_the_pads_card():
    from djmidi.gui.surface_designer import SurfaceDesigner

    designer = SurfaceDesigner()
    designer.output_channels = lambda: 12
    designer.output_device = lambda: "XDJ-XZ"
    designer._fill_sound_outputs(None)
    labels = [designer.sound_outputs.itemText(i) for i in range(designer.sound_outputs.count())]
    assert labels[1:4] == ["Outputs 1-2 · mixer channel 1", "Outputs 3-4 · mixer channel 2", "Outputs 5-6 · mixer channel 3"]
