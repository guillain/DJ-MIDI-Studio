from PySide6.QtCore import Qt

from djmidi.gui.style_blend_dialog import StyleBlendDialog, default_side, style_of
from djmidi.library.metadata import TrackMetadata
from djmidi.library.workspace import LibraryRow


def _row(n, bpm, category=None, genre=None, key="8A"):
    metadata = TrackMetadata(title=f"T{n}", artist="A", genre=genre, bpm=bpm, duration=300.0)
    return LibraryRow(n, f"/music/{n}.mp3", False, metadata, key, category)


def test_sides_start_ticked_from_the_style_names():
    assert default_side("Electro%%Dub") == 0 and default_side("Reggae") == 0
    assert default_side("Tek%%RaggaTek") == 1 and default_side("Tek%%PsyTrance") == 1
    assert default_side("Electro%%Ragga Jungle") == 1 and default_side("Electro%%Drum & Bass") == 1
    assert default_side("Pop") is None
    assert style_of(_row(1, 70.0, genre=" Roots ")) == "Roots"
    assert style_of(_row(2, 70.0, category="Electro%%Dub", genre="Dub stuff")) == "Electro%%Dub"


def test_mix_styles_builds_alternating_blocks_and_uses_the_set():
    rows = [
        _row(1, 70.0, "Electro%%Dub"),
        _row(2, 71.0, "Electro%%Dub"),
        _row(3, 142.0, "Tek%%PsyTrance"),
        _row(4, 143.0, "Tek%%PsyTrance"),
        _row(5, 72.0, genre="Reggae", key=None),
        _row(6, None, "Electro%%Dub"),  # no BPM: left out
        _row(7, 120.0, genre="Pop"),  # ticked on no side
    ]
    dialog = StyleBlendDialog(rows, 6.0)
    start, other = dialog.groups()
    assert start == {"Electro%%Dub", "Reggae"} and other == {"Tek%%PsyTrance"}
    assert dialog.summary_label.text() == "Click Build the mix."
    dialog.block_spin.setValue(2)
    dialog.duration_spin.setValue(0.0)  # no limit
    dialog.generate()
    styles = [dialog.preview.item(row, 0).text() for row in range(dialog.preview.rowCount())]
    assert styles[:4] == ["Dub", "Dub", "PsyTrance", "PsyTrance"] and styles[4] == "Reggae"
    assert dialog.preview.item(2, 4).text() == "Double time, keys match"
    assert dialog.preview.item(1, 4).text() == "Keys match"
    assert dialog.preview.item(4, 4).text() == "Half time, key unknown"
    assert dialog.use_button.isEnabled()
    assert dialog.summary_label.text().startswith("5 track(s), 25:00, 2 style switch(es).")
    assert "/music/7.mp3" not in dialog.tracks() and "/music/6.mp3" not in dialog.tracks()


def test_a_style_on_both_sides_or_an_empty_side_is_explained():
    dialog = StyleBlendDialog([_row(1, 70.0, "Electro%%Dub"), _row(2, 140.0, "Tek%%HardTek")], 6.0)
    dialog.side_lists[1].item(0).setCheckState(Qt.CheckState.Checked)  # Dub on both sides
    assert not dialog.generate_button.isEnabled()
    assert dialog.summary_label.text() == "A style can be on one side only: Dub."
    for row in range(dialog.side_lists[1].count()):
        dialog.side_lists[1].item(row).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.summary_label.text() == "Tick at least one style on each side."
    assert StyleBlendDialog([], 6.0).summary_label.text().startswith("No track has both a BPM and a genre")


def test_the_set_panel_opens_mix_styles_and_takes_its_set():
    from djmidi.gui.set_preparation import SetPreparationPanel
    from djmidi.library.db import LibraryDB

    db = LibraryDB(":memory:")
    panel = SetPreparationPanel(lambda: db, list, lambda: None, lambda _text: None)
    panel.set_rows([_row(1, 70.0, "Electro%%Dub"), _row(2, 140.0, "Tek%%PsyTrance")])

    class Accepting:
        def __init__(self, rows, tolerance, parent, **_kwargs):
            self.rows, self.tolerance = rows, tolerance

        def exec(self):
            return StyleBlendDialog.DialogCode.Accepted

        def tracks(self):
            return ["/music/1.mp3", "/music/2.mp3"]

    panel.style_blend_dialog_factory = Accepting
    assert panel.mix_styles()
    assert [track.path for track in panel.tracks] == ["/music/1.mp3", "/music/2.mp3"]
    assert panel.transitions[0].tempo_ratio == 2.0 and panel.transitions[0].status == "ok"


class _Settings(dict):
    def value(self, key, default=None):
        return self.get(key, default)

    def setValue(self, key, value):
        self[key] = value


def test_ticked_sides_block_and_duration_are_remembered():
    rows = [_row(1, 70.0, "Electro%%Dub"), _row(2, 72.0, genre="Reggae"), _row(3, 140.0, "Tek%%HardTek")]
    settings = _Settings()
    first = StyleBlendDialog(rows, 6.0, settings=settings)
    reggae = next(
        first.side_lists[0].item(row)
        for row in range(first.side_lists[0].count())
        if first.side_lists[0].item(row).data(Qt.ItemDataRole.UserRole) == "Reggae"
    )
    reggae.setCheckState(Qt.CheckState.Unchecked)
    first.block_spin.setValue(4)
    first.duration_spin.setValue(120.0)
    first.generate()
    again = StyleBlendDialog(rows, 6.0, settings=settings)
    assert again.groups() == [{"Electro%%Dub"}, {"Tek%%HardTek"}]
    assert again.block_spin.value() == 4 and again.duration_spin.value() == 120.0
    assert again.summary_label.text() == "Click Build the mix."
    # A remembered side whose styles are all gone falls back to the defaults.
    fresh = StyleBlendDialog([_row(4, 72.0, genre="Reggae"), rows[2]], 6.0, settings=settings)
    assert fresh.groups() == [{"Reggae"}, {"Tek%%HardTek"}]


def test_one_style_per_block_rotates_the_other_side():
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 7)]
    rows += [_row(n, 142.0 + n * 0.1, "Tek%%PsyTrance") for n in (11, 12, 13)]
    rows += [_row(n, 140.0 + n * 0.1, "Tek%%Tribe") for n in (21, 22)]
    settings = _Settings()
    dialog = StyleBlendDialog(rows, 6.0, settings=settings)
    assert dialog.rounds()[1] is None  # off: the tek styles mix in one block
    dialog.rotate_check.setChecked(True)
    groups, order = dialog.rounds()
    assert groups == [{"Electro%%Dub"}, {"Tek%%PsyTrance"}, {"Tek%%Tribe"}] and order == [0, 1, 0, 2]
    dialog.block_spin.setValue(2)
    dialog.duration_spin.setValue(0.0)
    dialog.generate()
    styles = [dialog.preview.item(row, 0).text() for row in range(dialog.preview.rowCount())]
    assert styles[:8] == ["Dub", "Dub", "PsyTrance", "PsyTrance", "Dub", "Dub", "Tribe", "Tribe"]
    assert StyleBlendDialog(rows, 6.0, settings=settings).rotate_check.isChecked()


def test_genre_tags_merge_spellings_and_skip_copies_and_dj_mixes():
    from djmidi.gui.style_blend_dialog import genre_key

    assert len({genre_key(g) for g in ("Drum & Bass", "Drum and Bass", "Drum'n'Bass", "Drum 'n' Bass", "drum n bass")}) == 1
    assert genre_key("DubStep") == genre_key("Dubstep")
    assert default_side("RaggaTek") == 1 and default_side("DubStep") is None
    rows = [
        _row(1, 140.0, "Electro%%DnB_jungle_pungle", genre="PsyTrance"),
        _row(2, 141.0, "Electro%%DnB_jungle_pungle", genre="Drum and Bass"),
        _row(3, 142.0, "Electro%%DnB_jungle_pungle", genre="Drum & Bass"),
        _row(4, 143.0, "Electro%%DnB_jungle_pungle", genre="Drum & Bass"),
        _row(5, 70.0, "Electro%%Dub", genre="Dub"),
    ]
    copy = LibraryRow(6, "/copy/5.mp3", False, rows[4].metadata, "8A", "Electro%%Dub")  # same artist + title
    mix = LibraryRow(7, "/mix.mp3", False, TrackMetadata(title="Mix", artist="A", genre="Dub", bpm=70.0, duration=3600.0), None, None)
    settings = _Settings()
    dialog = StyleBlendDialog([*rows, copy, mix], 6.0, settings=settings)
    listed = [dialog.side_lists[0].item(i).data(Qt.ItemDataRole.UserRole) for i in range(dialog.side_lists[0].count())]
    assert listed == ["Electro%%DnB_jungle_pungle", "Electro%%Dub"]
    dialog.source_combo.setCurrentIndex(1)  # Genre tags
    labels = [dialog.side_lists[1].item(i).text() for i in range(dialog.side_lists[1].count())]
    assert labels[0].startswith("Drum & Bass · 3 track(s)")  # the commonest spelling names it
    assert any(label.startswith("Dub · 1 track(s)") for label in labels)  # one copy, no DJ mix
    assert dialog.groups() == [{"Dub"}, {"Drum & Bass", "PsyTrance"}]
    dialog.generate()
    assert StyleBlendDialog(rows, 6.0, settings=settings).source() == "genre"


def test_another_version_builds_a_different_mix():
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 21)]
    rows += [_row(n, 142.0 + n * 0.1, "Tek%%PsyTrance") for n in range(31, 51)]
    dialog = StyleBlendDialog(rows, 6.0, settings=_Settings())
    assert not dialog.another_button.isEnabled()  # nothing built yet
    dialog.generate()
    first = dialog.tracks()
    assert dialog.another_button.isEnabled() and first
    seen = set()
    for _ in range(3):
        dialog.another_version()
        seen.add(tuple(dialog.tracks()))
    assert any(list(version) != first for version in seen)
    dialog.generate()
    assert dialog.tracks() == first  # Build the mix is the best one again


def test_the_preview_shows_where_each_block_starts():
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 5)]
    rows += [_row(n, 142.0 + n * 0.1, "Tek%%PsyTrance") for n in range(11, 15)]
    dialog = StyleBlendDialog(rows, 6.0, settings=_Settings())
    dialog.block_spin.setValue(2)
    dialog.duration_spin.setValue(0.0)
    dialog.generate()
    bold = [dialog.preview.item(row, 0).font().bold() for row in range(4)]
    assert bold == [True, False, True, False]  # Dub, Dub, PsyTrance, PsyTrance
    colours = {dialog.preview.item(row, 0).foreground().color().name() for row in range(4)}
    assert len(colours) == 2  # one colour per side
    assert dialog.preview.item(0, 4).toolTip() == dialog.preview.item(0, 4).text()


def test_tempo_climbs_through_the_set_when_asked():
    rows = [_row(n, 68.0 + (n * 7) % 12 * 0.5, "Electro%%Dub") for n in range(1, 13)]
    rows += [_row(n, 136.0 + (n * 5) % 12, "Tek%%PsyTrance") for n in range(21, 33)]
    settings = _Settings()
    dialog = StyleBlendDialog(rows, 6.0, settings=settings)
    dialog.duration_spin.setValue(0.0)
    dialog.curve_combo.setCurrentIndex(dialog.curve_combo.findData("rise"))
    dialog.generate()
    bpms = [float(dialog.preview.item(row, 2).text()) for row in range(dialog.preview.rowCount())]
    tempos = [bpm / 2 if bpm > 100 else bpm for bpm in bpms]
    assert tempos[0] == min(tempos) and tempos[-1] >= max(tempos) - 0.5
    assert StyleBlendDialog(rows, 6.0, settings=settings).curve() == "rise"  # remembered


def test_fresh_tracks_first_leaves_aside_what_was_played_lately():
    from datetime import datetime, timedelta

    now = datetime(2026, 12, 16, 20, 0).astimezone()
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 9)]
    rows += [_row(n, 140.0 + n * 0.2, "Tek%%PsyTrance") for n in range(11, 19)]
    played = {rows[0].path: now - timedelta(days=2), rows[8].path: now - timedelta(days=3),
              rows[1].path: now - timedelta(days=90), rows[2].path: None}
    assert not StyleBlendDialog(rows, 6.0, settings=_Settings()).fresh_combo.isEnabled()  # no history
    settings = _Settings()
    dialog = StyleBlendDialog(rows, 6.0, settings=settings, played=played, now=now)
    dialog.duration_spin.setValue(30.0)
    dialog.fresh_combo.setCurrentIndex(dialog.fresh_combo.findData("last"))
    dialog.generate()
    assert rows[0].path not in dialog.tracks() and rows[8].path not in dialog.tracks()
    assert "None played in the last 30 days." in dialog.summary_label.text()
    assert StyleBlendDialog(rows, 6.0, settings=settings, played=played, now=now).fresh_choice() == "last"


def test_another_track_here_swaps_only_the_selected_row():
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 9)]
    rows += [_row(n, 140.0 + n * 0.2, "Tek%%PsyTrance") for n in range(11, 19)]
    dialog = StyleBlendDialog(rows, 6.0, settings=_Settings())
    dialog.duration_spin.setValue(30.0)
    dialog.generate()
    assert not dialog.swap_button.isEnabled()
    before = dialog.tracks()
    dialog.preview.selectRow(1)
    assert dialog.swap_button.isEnabled()
    dialog.swap_selected()
    after = dialog.tracks()
    assert after[1] != before[1] and after[:1] == before[:1] and after[2:] == before[2:]
    assert dialog.preview.currentRow() == 1
    dialog.swap_selected()
    assert dialog.tracks()[1] not in {before[1], after[1]}  # never offers a swapped-out track again


def test_weights_blocks_per_side_curve_strength_and_played_tracks():
    from datetime import datetime, timedelta

    now = datetime(2026, 12, 16, 20, 0).astimezone()
    rows = [_row(n, 68.0 + n * 0.5, "Electro%%Dub") for n in range(1, 13)]
    rows += [_row(n, 136.0 + (n - 20), "Tek%%PsyTrance") for n in range(21, 33)]
    played = {rows[0].path: now - timedelta(days=10), rows[1].path: now - timedelta(days=50)}
    settings = _Settings({"style_blend/rising": "true", "style_blend/fresh": "true"})  # the old ticks
    dialog = StyleBlendDialog(rows, 6.0, settings=settings, played=played, now=now)
    assert dialog.curve() == "rise" and dialog.fresh_choice() == "last"  # carried over
    assert dialog.strength_combo.isEnabled()
    dialog.curve_combo.setCurrentIndex(0)
    assert not dialog.strength_combo.isEnabled()  # steady: no strength
    dialog.duration_spin.setValue(0.0)
    dialog.block_spin.setValue(3)
    dialog.other_block_spin.setValue(1)
    dialog.fresh_days_spin.setValue(60)
    dialog.fresh_combo.setCurrentIndex(dialog.fresh_combo.findData("never"))
    dialog.generate()
    styles = [dialog.preview.item(row, 0).text() for row in range(dialog.preview.rowCount())]
    assert styles[:8] == ["Dub", "Dub", "Dub", "PsyTrance", "Dub", "Dub", "Dub", "PsyTrance"]
    assert rows[0].path not in dialog.tracks() and rows[1].path not in dialog.tracks()  # 60 days, never
    again = StyleBlendDialog(rows, 6.0, settings=settings, played=played, now=now)
    assert (again.other_block_spin.value(), again.fresh_days_spin.value(), again.fresh_choice()) == (1, 60, "never")


def test_another_track_here_lists_the_candidates_to_pick_from():
    from datetime import datetime, timedelta

    now = datetime(2026, 12, 16, 20, 0).astimezone()
    rows = [_row(n, 70.0 + n * 0.1, "Electro%%Dub") for n in range(1, 9)]
    rows += [_row(n, 140.0 + n * 0.2, "Tek%%PsyTrance") for n in range(11, 19)]
    dialog = StyleBlendDialog(rows, 6.0, settings=_Settings(), played={rows[7].path: now - timedelta(days=1)}, now=now)
    dialog.duration_spin.setValue(30.0)
    dialog.generate()
    dialog.preview.selectRow(1)
    menu = dialog.swap_menu()
    actions = [action for action in menu.actions() if action.isEnabled()]
    options = dialog.swap_options()
    assert len(actions) == len(options) > 1
    assert all("BPM" in action.text() for action in actions)
    assert any("played lately" in action.text() for action in actions) == (rows[7].path in {o.track.path for o in options})
    chosen = options[-1].track.path  # not the best one: the DJ's pick
    actions[-1].trigger()
    assert dialog.tracks()[1] == chosen
