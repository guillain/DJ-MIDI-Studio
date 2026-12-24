"""The sample library: short sounds for pads, kept apart from the tracks."""

import wave
from pathlib import Path

import pytest

from djmidi.library import LibraryDB
from djmidi.library import samples as sl
from djmidi.sampler import LOOP, ONE_SHOT


def _wav(path: Path, seconds: float = 0.5, rate: int = 8000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x00\x00" * int(rate * seconds))
    return path


@pytest.mark.parametrize(
    ("name", "folders", "kind"),
    [
        ("Kick_Heavy_01", [], "kick"),
        ("BD 808 long", [], "kick"),
        ("sample 12", ["Drums", "Snares"], "snare"),
        ("Kick Snare 3", ["Kick"], "kick"),  # the name wins over the folder
        ("Open Hat", [], "hat"),
        ("hihat01", [], "hat"),
        ("Dub Siren", [], "fx"),
        ("Vocal Shout", [], "vocal"),
        ("Vocal Stab", [], "vocal"),  # the first word that names a type wins
        ("Stab Vocal", [], "synth"),
        ("Drum Loop", [], "drums"),
        ("Evening Nature", [], "ambience"),
        ("untitled", ["Pack"], "other"),
    ],
)
def test_the_type_comes_from_the_name_then_the_folders(name, folders, kind):
    assert sl.classify(name, folders)[0] == kind


def test_a_clip_is_a_loop_when_named_so_or_when_it_has_a_tempo_and_some_length():
    assert sl.classify("Drum Loop", [])[1] == sl.LOOP_SHAPE
    assert sl.classify("clip", ["Loops"])[1] == sl.LOOP_SHAPE
    assert sl.classify("Bass", [], duration=3.0, bpm=120)[1] == sl.LOOP_SHAPE
    assert sl.classify("Bass hit", [], duration=0.4, bpm=120)[1] == sl.ONE_SHOT_SHAPE
    assert sl.classify("Clap", [], duration=3.0)[1] == sl.ONE_SHOT_SHAPE  # no tempo: a long tail, not a loop


def test_tempo_and_key_are_read_from_a_name_only_when_they_say_so():
    assert sl.bpm_in_name("Dub Loop 140 bpm") == 140
    assert sl.bpm_in_name("loop_92.5BPM") == 92.5
    assert sl.bpm_in_name("Kick 808") is None
    assert sl.bpm_in_name("Loop 9999 bpm") is None
    assert sl.key_in_name("Pad Cm") == "Cm"
    assert sl.key_in_name("Stab F#min") == "F#m"
    assert sl.key_in_name("Lead A major") == "A"
    assert sl.key_in_name("A Kick") is None  # a bare note letter is a word, not a key


def test_a_loop_length_in_beats_is_found_when_it_is_a_clean_count():
    assert sl.loop_beats_for(2.0, 120) == 4
    assert sl.loop_beats_for(4.0, 120) == 8
    assert sl.loop_beats_for(1.9, 120) == 4  # within 8 %
    assert sl.loop_beats_for(3.1, 120) is None  # 6.2 beats: not clean
    assert sl.loop_beats_for(None, 120) is None


def test_tags_are_split_cleaned_and_deduplicated():
    assert sl.split_tags("Reggae, dub  #tek reggae") == ["reggae", "dub", "tek"]


def test_the_pack_is_the_first_folder_under_the_root(tmp_path):
    root = tmp_path / "Samples"
    assert sl.pack_of(root / "Dub Pack" / "Kicks" / "k.wav", root) == "Dub Pack"
    assert sl.pack_of(root / "k.wav", root) == "Samples"


def test_scanning_indexes_files_with_their_facts_and_never_changes_them(tmp_path):
    root = tmp_path / "Samples"
    kick = _wav(root / "Dub Pack" / "Kicks" / "Kick 01.wav", 0.4)
    loop = _wav(root / "Dub Pack" / "Drum Loop 120 bpm.wav", 2.0)
    (root / "notes.txt").write_text("not audio")
    before = (kick.read_bytes(), loop.read_bytes())
    db = LibraryDB()

    result = sl.scan_samples(root, db)

    assert (result.added, result.updated, result.unchanged, result.missing) == (2, 0, 0, 0)
    found = {s.name: s for s in sl.SampleStore(db).list()}
    assert found["Kick 01"].kind == "kick" and found["Kick 01"].shape == sl.ONE_SHOT_SHAPE
    assert found["Kick 01"].pack == "Dub Pack"
    assert found["Kick 01"].duration == pytest.approx(0.4, abs=0.01)
    assert found["Drum Loop 120 bpm"].shape == sl.LOOP_SHAPE
    assert found["Drum Loop 120 bpm"].bpm == 120
    assert found["Drum Loop 120 bpm"].loop_beats == 4
    assert (kick.read_bytes(), loop.read_bytes()) == before


def test_a_rescan_skips_unchanged_files_and_flags_the_missing_ones(tmp_path):
    root = tmp_path / "Samples"
    gone = _wav(root / "Hat.wav")
    _wav(root / "Clap.wav")
    db = LibraryDB()
    sl.scan_samples(root, db)

    gone.unlink()
    result = sl.scan_samples(root, db)

    assert (result.added, result.unchanged, result.missing) == (0, 1, 1)
    hat = sl.SampleStore(db).get_by_path(gone)
    assert hat is not None and hat.missing  # kept, with what the DJ noted


def test_what_the_dj_sets_survives_a_rescan_even_after_the_file_changes(tmp_path):
    root = tmp_path / "Samples"
    path = _wav(root / "mystery.wav", 0.5)
    db = LibraryDB()
    store = sl.SampleStore(db)
    sl.scan_samples(root, db)
    sample = store.get_by_path(path)
    assert sample.kind == "other"

    store.update(sample.id, kind="vocal", tags="Dub, shout", favourite=True, mode=LOOP, volume=70)
    _wav(path, 0.9)  # the file changes
    import os

    os.utime(path, (1, 1))
    result = sl.scan_samples(root, db)

    again = store.get(sample.id)
    assert result.updated == 1
    assert again.kind == "vocal"  # corrected by the DJ: locked
    assert again.tags == "dub shout" and again.favourite and again.mode == LOOP and again.volume == 70
    assert again.duration == pytest.approx(0.9, abs=0.01)  # read again


def test_only_the_documented_fields_can_be_edited():
    db = LibraryDB()
    with pytest.raises(ValueError):
        sl.SampleStore(db).update(1, path="/elsewhere.wav")


def test_removing_a_folder_forgets_its_samples_but_not_the_files(tmp_path):
    root = tmp_path / "Samples"
    path = _wav(root / "Kick.wav")
    db = LibraryDB()
    sl.scan_samples(root, db)
    store = sl.SampleStore(db)

    store.remove_root(store.list_roots()[0].id)

    assert store.list() == [] and path.exists()


def test_samples_never_appear_among_the_tracks(tmp_path):
    root = tmp_path / "Samples"
    _wav(root / "Kick.wav")
    db = LibraryDB()
    sl.scan_samples(root, db)

    assert db.list_tracks() == [] and db.list_roots() == []


def test_a_sample_becomes_a_pad_sound_in_its_usual_mode():
    hit = sl.Sample(id=1, root_id=1, path="/s/kick.wav", volume=80)
    loop = sl.Sample(id=2, root_id=1, path="/s/loop.wav", shape=sl.LOOP_SHAPE)
    forced = sl.Sample(id=3, root_id=1, path="/s/pad.wav", shape=sl.LOOP_SHAPE, mode="hold")

    assert (hit.pad_sound().mode, hit.pad_sound().volume) == (ONE_SHOT, 80)
    assert loop.pad_sound().mode == LOOP
    assert forced.pad_sound().mode == "hold"


def _library():
    kick = sl.Sample(id=1, root_id=1, path="/s/Dub/Kick 01.wav", kind="kick", pack="Dub", tags="dub heavy", favourite=True)
    loop = sl.Sample(id=2, root_id=1, path="/s/Tek/Bass loop.wav", kind="bass", shape=sl.LOOP_SHAPE, pack="Tek", bpm=140, key="Am")
    pad = sl.Sample(id=3, root_id=1, path="/s/Tek/Pad.wav", kind="synth", pack="Tek", key="C")
    gone = sl.Sample(id=4, root_id=1, path="/s/Tek/Old.wav", kind="kick", pack="Tek", missing=True)
    return [kick, loop, pad, gone]


def _names(found):
    return [s.name for s in found]


def test_filters_combine_and_ignore_empty_criteria():
    library = _library()
    assert _names(sl.filter_samples(library, sl.SampleFilter())) == ["Kick 01", "Bass loop", "Pad"]  # missing hidden
    assert _names(sl.filter_samples(library, sl.SampleFilter(kind="kick"))) == ["Kick 01"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(shape=sl.LOOP_SHAPE))) == ["Bass loop"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(pack="Tek"))) == ["Bass loop", "Pad"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(tag="#Dub"))) == ["Kick 01"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(favourites=True))) == ["Kick 01"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(bpm_min=130, bpm_max=150))) == ["Bass loop"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(text="tek bass"))) == ["Bass loop"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(kind="kick", include_missing=True)))[-1] == "Old"


def test_the_key_filter_finds_what_mixes_with_it():
    library = _library()
    # Am = 8A: itself, 7A/9A and its relative major C = 8B
    assert _names(sl.filter_samples(library, sl.SampleFilter(key="Am"))) == ["Bass loop", "Pad"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(key="8A"))) == ["Bass loop", "Pad"]
    assert _names(sl.filter_samples(library, sl.SampleFilter(key="F#m"))) == []


def test_packs_and_tags_list_what_exists():
    library = _library()
    assert sl.packs_of(library) == ["Dub", "Tek"]
    assert sl.tags_of(library) == ["dub", "heavy"]


def test_a_samples_trim_becomes_the_pad_sounds_part():
    plain = sl.Sample(id=1, root_id=1, path="/s/a.wav")
    assert (plain.pad_sound().start, plain.pad_sound().end) == (0.0, None)

    cut = sl.Sample(id=2, root_id=1, path="/s/b.wav", start=0.2, end=0.9)
    assert (cut.pad_sound().start, cut.pad_sound().end) == (0.2, 0.9)

    loop = sl.Sample(id=3, root_id=1, path="/s/c.wav", shape=sl.LOOP_SHAPE, bpm=120, loop_beats=4, start=0.5)
    assert loop.pad_sound().end == pytest.approx(0.5 + 2.0)  # four beats at 120 bpm last two seconds

    explicit = sl.Sample(id=4, root_id=1, path="/s/d.wav", bpm=120, loop_beats=4, end=1.0)
    assert explicit.pad_sound().end == 1.0  # a chosen end wins over a length in beats
    assert sl.Sample(id=5, root_id=1, path="/s/e.wav", loop_beats=4).pad_sound().end is None  # no tempo: no cut


def test_a_loop_length_the_dj_chose_is_kept_on_a_rescan(tmp_path):
    root = tmp_path / "Samples"
    path = _wav(root / "Drum Loop 120 bpm.wav", 2.0)
    db = LibraryDB()
    store = sl.SampleStore(db)
    sl.scan_samples(root, db)
    sample = store.get_by_path(path)
    assert sample.loop_beats == 4  # guessed: two seconds at 120 bpm

    store.update(sample.id, loop_beats=2, start_s=0.25)
    _wav(path, 2.0)
    import os

    os.utime(path, (5, 5))
    sl.scan_samples(root, db)

    again = store.get(sample.id)
    assert again.loop_beats == 2 and again.start == 0.25


@pytest.mark.parametrize(
    ("name", "kind", "shape"),
    [
        ("Grosse Caisse 02", "kick", sl.ONE_SHOT_SHAPE),
        ("Caisse claire", "snare", sl.ONE_SHOT_SHAPE),
        ("Charleston ouvert", "hat", sl.ONE_SHOT_SHAPE),
        ("Boucle de basse 90 bpm", "bass", sl.LOOP_SHAPE),
        ("Sirène", "fx", sl.ONE_SHOT_SHAPE),
        ("Ambiance forêt", "ambience", sl.ONE_SHOT_SHAPE),
        ("Gesang Schleife", "vocal", sl.LOOP_SHAPE),
        ("Klatschen 3", "clap", sl.ONE_SHOT_SHAPE),
    ],
)
def test_french_and_german_names_are_understood(name, kind, shape):
    assert sl.classify(name) == (kind, shape)
