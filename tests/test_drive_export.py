"""Copy a playlist and its music to a drive (issue #454): copies only, safe
names, duplicates numbered, resume, space check, a Traktor playlist of the
copies."""

from collections import namedtuple

from djmidi.library import drive_export as d
from djmidi.library import traktor_library, workspace

Usage = namedtuple("Usage", "total used free")


def _music(tmp_path):
    music = tmp_path / "music"
    (music / "a").mkdir(parents=True)
    (music / "b").mkdir()
    one = music / "a" / "Intro: part 1?.mp3"
    two = music / "b" / "intro- part 1_.mp3"  # a different file whose safe name collides
    three = music / "b" / "Outro.mp3"
    for f, n in ((one, 10), (two, 20), (three, 30)):
        f.write_bytes(b"x" * n)
    return one, two, three


def test_safe_names_for_fat32_and_exfat():
    assert d.safe_name('AC/DC: "Live"?.mp3') == "AC_DC_ _Live__.mp3"
    assert d.safe_name("Track. ") == "Track"
    assert d.safe_name("???") == "untitled"
    long = "x" * 300 + ".flac"
    assert len(d.safe_name(long)) == 255 and d.safe_name(long).endswith(".flac")


def test_plan_copies_names_duplicates_missing_and_space(tmp_path):
    one, two, three = _music(tmp_path)
    drive = tmp_path / "USB"
    drive.mkdir()
    sources = [str(one), str(two), str(three), str(three), str(tmp_path / "gone.mp3")]
    p = d.plan(drive, "Friday: peak", sources, disk_usage=lambda _p: Usage(0, 0, 1000))
    assert p.folder == drive / "DJ MIDI Studio" / "Friday_ peak"
    assert [i.target.name for i in p.items] == ["Intro_ part 1_.mp3", "intro- part 1_.mp3", "Outro.mp3"]
    assert p.missing == [str(tmp_path / "gone.mp3")]
    assert p.needed == 60 and p.fits
    assert not d.plan(drive, "x", sources, disk_usage=lambda _p: Usage(0, 0, 10)).fits


def test_copy_leaves_the_originals_and_resumes(tmp_path):
    one, _two, three = _music(tmp_path)
    drive = tmp_path / "USB"
    drive.mkdir()
    p = d.plan(drive, "Set", [str(one), str(three)], disk_usage=lambda _p: Usage(0, 0, 10**6))
    steps = d.copy(p)
    first = next(steps)
    assert first.target.read_bytes() == one.read_bytes()
    steps.close()  # interrupted after one file
    again = d.plan(drive, "Set", [str(one), str(three)], disk_usage=lambda _p: Usage(0, 0, 10**6))
    assert [i.present for i in again.items] == [True, False] and again.needed == 30
    assert next(iter(d.copy(again))).target.name == "Outro.mp3"
    assert one.is_file() and three.is_file()  # copied, never moved
    assert not list(p.folder.glob("*.part"))
    assert d.copied_paths(again) == [str(p.folder / "Intro_ part 1_.mp3"), str(p.folder / "Outro.mp3")]


def test_the_traktor_playlist_points_at_the_copies_on_the_drive(tmp_path):
    one, _two, three = _music(tmp_path)
    drive = tmp_path / "USB"
    drive.mkdir()
    p = d.plan(drive, "Set", [str(one), str(three)], disk_usage=lambda _p: Usage(0, 0, 10**6))
    list(d.copy(p))
    workspace.export_traktor_playlist(p.playlist_file, "Set", d.copied_paths(p))
    keys = traktor_library.parse_playlists(p.playlist_file)["Set"]
    assert [k.rsplit("/:", 3)[-3:] for k in keys] == [
        ["DJ MIDI Studio", "Set", "Intro_ part 1_.mp3"], ["DJ MIDI Studio", "Set", "Outro.mp3"]
    ]
    # On a real drive (/Volumes/<name>) the key names that drive, so Traktor
    # finds the copies wherever the drive is plugged in.
    assert workspace.traktor_location("/Volumes/USB/DJ MIDI Studio/Set/Outro.mp3") == (
        "USB", "/:DJ MIDI Studio/:Set/:", "Outro.mp3"
    )


def test_files_too_big_for_fat32_are_reported(tmp_path, monkeypatch):
    one, *_ = _music(tmp_path)
    monkeypatch.setattr(d, "FAT32_MAX", 5)
    p = d.plan(tmp_path, "Set", [str(one)], disk_usage=lambda _p: Usage(0, 0, 10**6))
    assert p.too_big == [str(one)] and p.items == []
    assert d.plan(tmp_path, "Set", [str(one)], fat32=False).items


def test_an_external_drive_gets_a_serato_crate_of_the_copies(tmp_path):
    from djmidi.library.serato_library import parse_crate, write_crate_file

    one, _two, three = _music(tmp_path)
    drive = tmp_path / "USB"
    drive.mkdir()
    p = d.plan(drive, "Fri%%day", [str(one), str(three)], disk_usage=lambda _p: Usage(0, 0, 10**6),
               drive_root=drive, system_root=tmp_path / "System")
    assert p.crate_file == drive / "_Serato_" / "Subcrates" / "Fri%day.crate"  # %% would make a subcrate
    list(d.copy(p))
    assert d.write_serato_crate(p) == p.crate_file
    stored = parse_crate(p.crate_file)
    assert stored == [f"DJ MIDI Studio/Fri%%day/{one.name.replace(':', '_').replace('?', '_')}", "DJ MIDI Studio/Fri%%day/Outro.mp3"]
    assert one.is_file() and three.is_file()  # copies, never moves
    again = d.plan(drive, "Fri%%day", [str(one), str(three)], drive_root=drive, system_root=tmp_path / "System")
    assert again.crate_file == p.crate_file  # a re-run rewrites our own crate
    write_crate_file(p.crate_file, ["Music/someone else.mp3"])  # the DJ's own crate of that name
    other = d.plan(drive, "Fri%%day", [str(one)], drive_root=drive, system_root=tmp_path / "System")
    assert other.crate_file.name == "Fri%day (2).crate"
    assert parse_crate(p.crate_file) == ["Music/someone else.mp3"]  # never overwritten


def test_no_crate_on_the_system_drive(tmp_path):
    one, _two, _three = _music(tmp_path)
    p = d.plan(tmp_path / "USB", "Friday", [str(one)], drive_root=tmp_path, system_root=tmp_path)
    assert p.crate_file is None and d.write_serato_crate(p) is None


def test_a_plain_m3u_lists_the_copies_relative_to_its_folder(tmp_path):
    one, two, three = _music(tmp_path)
    drive = tmp_path / "USB"
    drive.mkdir()
    p = d.plan(drive, "Friday é", [str(one), str(two), str(three)], disk_usage=lambda _p: Usage(0, 0, 10**6))
    list(d.copy(p))
    m3u = d.write_m3u(p, d.copied_paths(p))
    assert m3u == p.folder / "Friday é.m3u"
    assert m3u.read_text(encoding="utf-8").splitlines() == [
        "#EXTM3U",
        "Intro_ part 1_.mp3",
        "intro- part 1_.mp3",
        "Outro.mp3",
    ]
    assert all((p.folder / line).is_file() for line in m3u.read_text(encoding="utf-8").splitlines()[1:])
