"""VirtualDJ's database.xml, read-only (issue #456)."""

from djmidi.library import virtualdj_library


def test_virtualdj_stores_the_length_of_a_beat_not_beats_per_minute():
    assert virtualdj_library.bpm_from_beat_length("0.434783") == 138.0
    assert virtualdj_library.bpm_from_beat_length("0.5") == 120.0
    assert virtualdj_library.bpm_from_beat_length("0") is None
    assert virtualdj_library.bpm_from_beat_length("") is None
    assert virtualdj_library.bpm_from_beat_length(None) is None


def test_read_analysis_keeps_songs_with_a_bpm_or_a_key(tmp_path):
    database = tmp_path / "database.xml"
    database.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<VirtualDJ_Database Version="2026">\n'
        ' <Song FilePath="/m/a.mp3" FileSize="1">\n  <Tags Author="A" Bpm="0.4" Key="Cm" />\n'
        '  <Poi Pos="0.2" Num="1" Type="cue" />\n </Song>\n'
        ' <Song FilePath="/m/b.mp3">\n  <Tags Key="F#m" />\n </Song>\n'
        ' <Song FilePath="/m/c.mp3">\n  <Tags Title="nothing analysed" />\n </Song>\n'
        "</VirtualDJ_Database>\n",
        encoding="utf-8",
    )
    assert virtualdj_library.read_analysis(database) == {"/m/a.mp3": (150.0, "Cm"), "/m/b.mp3": (None, "F#m")}


def test_a_broken_or_missing_database_reads_as_empty(tmp_path):
    broken = tmp_path / "database.xml"
    broken.write_text("<VirtualDJ_Database><Song", encoding="utf-8")
    assert virtualdj_library.read_analysis(broken) == {}
    assert virtualdj_library.read_analysis(tmp_path / "none.xml") == {}


def test_the_database_is_looked_for_in_virtualdjs_home_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("DJMIDI_DJ_HOME", str(tmp_path))
    assert virtualdj_library.default_database() is None
    older = tmp_path / "Documents" / "VirtualDJ" / "database.xml"
    older.parent.mkdir(parents=True)
    older.write_text("<VirtualDJ_Database/>", encoding="utf-8")
    assert virtualdj_library.default_database() == older
    recent = tmp_path / "Library" / "Application Support" / "VirtualDJ" / "database.xml"
    recent.parent.mkdir(parents=True)
    recent.write_text("<VirtualDJ_Database/>", encoding="utf-8")
    assert virtualdj_library.default_database() == recent
