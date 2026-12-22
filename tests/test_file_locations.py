"""Where mapping dialogs start, the recent-mappings list and the previous
version kept by every save (issue #175)."""

from djmidi import file_locations
from djmidi.safe_update import prepare_update


def test_push_recent_puts_the_path_first_without_duplicates_and_caps_the_list():
    recents = [f"/m/{n}.xml" for n in range(10)]
    updated = file_locations.push_recent(recents, "/m/5.xml", limit=4)
    assert updated == ["/m/5.xml", "/m/0.xml", "/m/1.xml", "/m/2.xml"]


def test_existing_recents_drops_moved_files(tmp_path):
    kept = tmp_path / "a.xml"
    kept.write_text("<midi/>")
    assert file_locations.existing_recents([str(kept), str(tmp_path / "gone.xml")]) == [str(kept)]


def test_backup_path_is_where_a_save_keeps_the_previous_version(tmp_path):
    target = tmp_path / "mapping.xml"
    target.write_text("<midi/>")
    plan = prepare_update(target, "<midi></midi>", lambda text: text)
    assert plan.backup_path == file_locations.backup_path(target) == tmp_path / "mapping.xml.bak"


def test_mapping_start_dir_prefers_last_dir_then_the_software_folder_then_home(tmp_path):
    home = tmp_path / "home"
    serato = home / "Music" / "_Serato_" / "MIDI" / "Xml"
    serato.mkdir(parents=True)
    traktor = home / "Documents" / "Native Instruments" / "Traktor 4.0.0"
    (traktor / "Settings").mkdir(parents=True)
    last = tmp_path / "last"
    last.mkdir()
    assert file_locations.mapping_start_dir("serato", last, home) == last
    assert file_locations.mapping_start_dir("serato", None, home) == serato
    assert file_locations.mapping_start_dir("traktor", tmp_path / "missing", home) == traktor
    assert file_locations.mapping_start_dir(None, None, home) == serato
    assert file_locations.mapping_start_dir(None, None, tmp_path / "empty") == tmp_path / "empty"


def test_traktor_folders_newest_version_first(tmp_path):
    native = tmp_path / "Documents" / "Native Instruments"
    for name in ("Traktor 4.9.1", "Traktor 4.10.0", "Traktor 3.11.1"):
        (native / name).mkdir(parents=True)
    dirs = file_locations.software_mapping_dirs("traktor", tmp_path)
    assert [d.name for d in dirs] == ["Traktor 4.10.0", "Traktor 4.9.1", "Traktor 3.11.1", "Native Instruments"]


def test_rekordbox_keeps_the_djs_mappings_per_midi_port_and_skips_ports_never_mapped(tmp_path):
    from djmidi import startup_check

    folder = file_locations.software_mapping_dirs("rekordbox", tmp_path)[0]
    assert folder == tmp_path / "Library" / "Application Support" / "Pioneer" / "rekordbox6" / "MidiMappings"
    folder.mkdir(parents=True)
    empty = folder / "XDJ-XZ (1).midi.csv"
    empty.write_text("@file,1,XDJ-XZ (1)\n", encoding="utf-8")
    learned = folder / "CMD LC-1.midi.csv"
    learned.write_text("@file,1,CMD LC-1\nNoFunction,,Button,9741,,,,,9741,,,,,,\n", encoding="utf-8")
    assert not file_locations.has_bindings(empty)
    assert file_locations.has_bindings(learned)
    assert not file_locations.has_bindings(folder / "missing.midi.csv")
    assert file_locations.mapping_start_dir("rekordbox", None, tmp_path) == folder
    files = [path for path in sorted(folder.glob("*.midi.csv")) if file_locations.has_bindings(path)]
    assert startup_check.mapping_suggestions(["Behringer CMD LC-1", "XDJ-XZ"], {"rekordbox": files}) == [
        ("Behringer CMD LC-1", "rekordbox", learned)
    ]
