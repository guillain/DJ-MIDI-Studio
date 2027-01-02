"""Issue #282: small-window audit of the windows added in v0.48.90–v0.48.103.

Issue #19's rule, checked the way `test_no_button_is_squeezed_below_its_minimum`
checks the Music Library: at its default size and dragged to its minimum,
no window crushes a control below its own minimum, clips a word-wrapped
label, collapses its main table/list to a sliver, or needs more than a
900x600 screen.
"""

from contextlib import contextmanager
from pathlib import Path

import pytest
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from djmidi.gui.theme import apply_theme
from djmidi.gui.window_size import (
    fit_size,
    fit_to_screen,
    keep_wrapped_text_visible,
    wrapped_minimum,
)

FIXTURE = Path(__file__).parent.parent / "data" / "xdj_xz-ddj_xp2-4decks.xml"

# A 900x600 screen; a window's minimum must fit in it.
SMALL_SCREEN = (900, 600)
# Smallest height a window's main table/list/chart keeps at minimum size.
USABLE_VIEW_HEIGHT = 80


def test_fit_size_caps_to_the_available_screen_share():
    assert fit_size((1100, 640), (1000, 650)) == (920, 585)
    assert fit_size((560, 420), (1000, 650)) == (560, 420)
    assert fit_size((900, 520), None) == (900, 520)
    assert fit_size((900, 520), (1000, 1000), width_ratio=0.5, height_ratio=1.0) == (500, 520)


def test_fit_to_screen_never_exceeds_the_screen():
    widget = QWidget()
    fit_to_screen(widget, 5000, 5000)
    available = widget.screen().availableGeometry()
    assert widget.width() <= available.width()
    assert widget.height() <= available.height()


def test_wrapped_text_raises_the_minimum_height():
    window = QWidget()
    layout = QVBoxLayout(window)
    label = QLabel("A long explanation that has to wrap over several lines in a narrow window. " * 3)
    label.setWordWrap(True)
    layout.addWidget(label)
    layout.addWidget(QComboBox())
    window.setMinimumWidth(200)
    keep_wrapped_text_visible(window)
    window.show()
    QApplication.processEvents()
    width, height = wrapped_minimum(window, (200, 0))
    assert window.minimumWidth() == width >= 200
    assert window.minimumHeight() == height >= layout.totalMinimumHeightForWidth(width)
    assert height > layout.totalMinimumSize().height()
    window.close()


def test_wrapped_minimum_is_none_without_wrapping():
    window = QWidget()
    QVBoxLayout(window).addWidget(QComboBox())
    assert wrapped_minimum(window) is None
    assert wrapped_minimum(QWidget()) is None


# --- every window of the batch --------------------------------------------


def _in_scroll_area(widget: QWidget) -> bool:
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QScrollArea):
            return True
        parent = parent.parentWidget()
    return False


def _layout_problems(window: QWidget) -> list[str]:
    problems = []
    for widget in window.findChildren(QWidget):
        if not widget.isVisible() or _in_scroll_area(widget):
            continue
        if isinstance(widget, QLabel) and widget.wordWrap() and widget.text():
            needed = widget.heightForWidth(widget.width())
            if widget.height() < needed - 2:
                problems.append(f"clipped label {widget.text()[:40]!r}: {widget.height()} < {needed}")
        elif isinstance(widget, (QAbstractButton, QComboBox, QLineEdit, QAbstractSpinBox)):
            if isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), (QAbstractSpinBox, QComboBox)):
                continue  # a spin box's or editable combo box's own editor; the box itself is checked
            hint = widget.minimumSizeHint()
            if widget.width() < hint.width() - 1 or widget.height() < hint.height() - 1:
                name = widget.text() if hasattr(widget, "text") else widget.objectName()
                problems.append(f"squeezed {type(widget).__name__} {name!r}: {widget.size().toTuple()} < {hint.toTuple()}")
    return problems


def _wizard():
    from djmidi.gui.first_run_wizard import FirstRunWizard

    return FirstRunWizard(lambda: ["PIONEER DDJ-XP2", "Mystery Box"], home=Path("/nonexistent-home"))


def _layer_map():
    from djmidi.gui.layer_map_dialog import LayerMapDialog
    from djmidi.parser import parse_file

    config = parse_file(FIXTURE)
    return LayerMapDialog(lambda: config, [("DDJ-XP2", 64), ("XDJ-XZ", 16)], "DDJ-XP2")


def _startup_check():
    from types import SimpleNamespace

    from djmidi.gui.startup_check_dialog import StartupCheckDialog
    from djmidi.startup_check import check_startup

    macros = [SimpleNamespace(name="CUE → PLAY deck 1", output_port="IAC Driver Bus 1")]
    return StartupCheckDialog(check_startup(["DDJ-XP2", "XDJ-XZ (1)", "MIDI4x4 Midi In 1"], [], macros))


def _set_analysis():
    from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
    from djmidi.set_analysis import SetEvent, analyse

    events = [SetEvent(60.0 * n, "DDJ-XP2", "note", 1 + n % 2, 88, 127) for n in range(40)]
    return SetAnalysisDialog(analyse(events))


def _set_replay():
    from djmidi.gui.set_replay_dialog import SetReplayDialog
    from djmidi.set_analysis import SetEvent

    return SetReplayDialog([SetEvent(60.0 * n, "DDJ-XP2", "note", 1 + n % 2, 88, 127) for n in range(40)])


def _stems():
    from djmidi.gui.stems_dialog import StemsDialog

    return StemsDialog(
        [f"/Music/Artist {n} - A rather long track title (Extended Dub Mix).mp3" for n in range(6)],
        engine_installed=True,
        model_ready=False,
    )


def _stems_player():
    from djmidi.gui.stems_player_dialog import StemsPlayerDialog
    from djmidi.library import stems

    folder = Path("/Stems/A long track name")
    return StemsPlayerDialog(
        [stems.StemSet("/Music/Artist - A rather long track title (Extended Dub Mix).mp3", folder,
                       {name: folder / f"{name}.wav" for name in stems.STEMS})],
        loader=lambda stem_set: (_ for _ in ()).throw(OSError("test")),
    )


def _power_on():
    from djmidi.gui.power_on_dialog import PowerOnDialog

    dialog = PowerOnDialog()
    dialog.session.port_seen("XDJ-XZ (1)", 0.0)
    dialog.session.feed("XDJ-XZ (1)", "sysex", [0xF0, 0x00, 0x40, 0x05, 0x00, 0x01, 0xF7], 0.1)
    dialog.refresh()
    return dialog


def _live_ready():
    from djmidi.gui.live_ready_dialog import LiveReadyDialog
    from djmidi.live_ready import check_live_ready
    from djmidi.parser import parse_file

    return LiveReadyDialog(check_live_ready(parse_file(FIXTURE)))


def _latency():
    from djmidi.gui.midi_latency_dialog import MidiLatencyDialog

    @contextmanager
    def ports(_output, _input):
        yield (lambda *_args: None), list

    return MidiLatencyDialog(
        port_pair_factory=ports,
        start_thread=lambda _target: None,
        list_outputs=lambda: ["IAC Driver Bus 1", "DDJ-XP2"],
        list_inputs=lambda: ["DDJ-XP2"],
    )


def _remote_mix():
    from pathlib import Path

    from djmidi.gui.remote_mix_dialog import RemoteMixDialog

    class Backend:
        def inputs(self):
            return ["Built-in Microphone"]

        def outputs(self):
            return ["MacBook Pro Speakers", "BlackHole 2ch"]

    return RemoteMixDialog(
        addresses=lambda: ["192.168.1.20", "10.147.17.5"], report_dir=lambda: Path("."), audio_backend=Backend()
    )


def _mix_mapping():
    from djmidi.gui.remote_mix_mapping import MappingDialog
    from djmidi.remote_mix import controls

    mapping = controls.MixerControls()
    mapping.bind("them_cue", controls.MixerTrigger("1", "Note On", "60", "DDJ-XP2"))
    mapping.bind("crossfader", controls.MixerTrigger("1", "Control Change", "8", "XDJ-XZ"))
    return MappingDialog(mapping, lambda target: target, lambda target: None)


def _stats():
    from djmidi.gui.library_stats_dialog import LibraryStatsDialog
    from djmidi.library.stats import compute_library_stats

    return LibraryStatsDialog(compute_library_stats([]), "all indexed tracks")


def _smart_playlist():
    from djmidi.gui.music_library_view import SmartPlaylistDialog
    from djmidi.library.smart_playlist import SmartRules

    return SmartPlaylistDialog("Mine", SmartRules(), has_history=False)


def _rename():
    from djmidi.gui.rename_files_dialog import RenameFilesDialog
    from djmidi.library.rename import RenamePlan

    return RenameFilesDialog(lambda template: RenamePlan(template, ()), "{artist} - {title}")


def _merge_copies():
    from djmidi.gui.merge_copies_dialog import MergeCopiesDialog
    from djmidi.library.metadata import TrackMetadata
    from djmidi.library.tag_merge import RepointPreview, propose_tag_merge

    proposals = propose_tag_merge(
        TrackMetadata(title="Alpha"), [TrackMetadata(title="Alpha (Original Mix)", genre="Techno", key="Am", bpm=128.0)]
    )
    return MergeCopiesDialog("/music/a.mp3", ["/dl/a.mp3"], proposals, RepointPreview({"Friday": 1}, 1))


def _change_history():
    from djmidi.gui.change_history_dialog import ChangeHistoryDialog
    from djmidi.library.db import LibraryDB

    return ChangeHistoryDialog(LibraryDB(":memory:"))


def _palette():
    from djmidi.command_palette import KIND_ACTION, PaletteEntry, PaletteIndex
    from djmidi.gui.command_palette import CommandPaletteDialog

    return CommandPaletteDialog(PaletteIndex([PaletteEntry(KIND_ACTION, name) for name in ("Alpha", "Beta")]))


def _profile_library():
    from djmidi.catalog.library import LIBRARY_DIR, list_library_profiles
    from djmidi.gui.profile_library_dialog import ProfileLibraryDialog

    return ProfileLibraryDialog(list_library_profiles(LIBRARY_DIR), Path("/nonexistent-controllers"))


def _geometry_editor():
    from djmidi.catalog._registry import ControlInfo, ControllerDefinition, register
    from djmidi.gui.geometry_editor import GeometryEditorDialog

    name = "Small-window profile"
    register(
        ControllerDefinition(name=name, static_entries=[ControlInfo(name, "Deck", "Sync", "NOTE", ("1",), "88")]),
        replace=True,
    )
    return GeometryEditorDialog(name, Path("/nonexistent/profile.json"))


def _hardware_session():
    import tempfile

    from djmidi.gui.hardware_session_dialog import HardwareSessionDialog

    dialog = HardwareSessionDialog(Path(tempfile.mkdtemp()) / "hardware-session.json")
    dialog.select_check("ddj-xp2-loop-notes")
    return dialog


def _serato_learn():
    from djmidi.gui.serato_learn_dialog import SeratoLearnDialog

    return SeratoLearnDialog(["IAC Driver Bus 1"], send=lambda **_kw: None)


def _serato_check():
    import tempfile
    from pathlib import Path

    from djmidi.gui.serato_check_dialog import SeratoCheckDialog

    folder = Path(tempfile.mkdtemp())
    return SeratoCheckDialog(["IAC Driver Bus 1"], send=lambda **_kw: None, serato_folder=folder,
                             results_folder=lambda: folder)


def _profile_check():
    from djmidi.gui.profile_check_dialog import ProfileCheckDialog

    return ProfileCheckDialog(["DDJ-XP2", "XDJ-XZ"], ["PIONEER DDJ-XP2"], initial="DDJ-XP2")


def _route_transform():
    from djmidi.gui.midi_route_transform_dialog import MidiRouteTransformDialog
    from djmidi.midi_router import CC, NOTE, MidiValueTransform, RemapRule

    return MidiRouteTransformDialog(MidiValueTransform(remaps=(RemapRule(NOTE, 1, 40, CC, 2, 7),)))


def _deck_copy():
    from djmidi.gui.deck_copy_dialog import DeckCopyDialog
    from djmidi.parser import parse_file

    return DeckCopyDialog(parse_file(FIXTURE))


def _snapshots():
    from datetime import UTC, datetime

    from djmidi.gui.snapshots_dialog import SnapshotsDialog
    from djmidi.snapshots import Snapshot

    snapshot = Snapshot("before the club gig", datetime(2026, 10, 1, tzinfo=UTC).isoformat(), "a.xml", "serato",
                        FIXTURE)  # fmt: skip
    return SnapshotsDialog("mapping.xml", lambda: [snapshot])


def _mixxx_export():
    from djmidi.gui.mixxx_export_dialog import MixxxExportDialog

    return MixxxExportDialog(["DDJ-FLX4", "XDJ-XZ"], initial="DDJ-FLX4")


def _set_order():
    from djmidi.gui.set_order_dialog import SetOrderDialog
    from djmidi.library.set_prep import SetTrack

    tracks = [SetTrack(f"/{n}.mp3", f"Track {n}", "Artist", 120.0 + n, "8A") for n in range(6)]
    return SetOrderDialog(tracks, 6.0)


def _organize_files():
    from djmidi.gui.organize_files_dialog import OrganizeFilesDialog
    from djmidi.library.organize import OrganizeItem, OrganizePlan

    items = tuple(
        OrganizeItem(n, f"/music/misc/{n}.mp3", f"/music/Tek/Tribe/{n}.mp3", "move") for n in range(6)
    )
    return OrganizeFilesDialog(lambda: OrganizePlan(items))


def _feature_steps():
    from djmidi.gui.feature_step_dialog import FeatureStepDialog

    return FeatureStepDialog("DDJ-XP2")


def _led_probe():
    from djmidi import catalog
    from djmidi.atelier import feature_by_id
    from djmidi.gui.led_probe_dialog import LedProbeDialog

    catalog.set_enabled_plugin_ids(None)
    return LedProbeDialog(feature_by_id("DDJ-XP2", "deck.beat-sync@1"), ["DDJ-XP2"], sender=lambda **_k: None)


def _colour_chart():
    from djmidi import catalog
    from djmidi.atelier import features_for
    from djmidi.gui.colour_chart_dialog import ColourChartDialog

    catalog.set_enabled_plugin_ids(None)
    grid = [f for f in features_for("Behringer CMD LC-1") if f.section == "GRID"]
    return ColourChartDialog("Behringer CMD LC-1", grid, ["CMD LC-1"], sender=lambda **_k: None)


def _live_dashboard():
    from types import SimpleNamespace

    from djmidi.gui.live_dashboard import LiveDashboard
    from djmidi.live_overview import Master

    routing = SimpleNamespace(
        master=lambda now: Master("Ableton Link", 128.0, now * 2.0, 2),
        clock_routes=[],
        start_or_stop_clock=lambda: None,
        tap=lambda: None,
    )
    return LiveDashboard(routing, inputs=list, open_input=lambda _n: None)


def _journey_step():
    from djmidi.gui.journey_step_dialog import JourneyStepDialog
    from djmidi.startup_check import TODO, Journey, StartupItem

    item = StartupItem("leds:DDJ-XP2", "DDJ-XP2", TODO, "leds", "leds", "DDJ-XP2")
    return JourneyStepDialog(Journey("Pioneer DDJ-XP2 MIDI Controller", 2, item))

def _test_center():
    from PySide6.QtGui import QAction

    from djmidi.gui.test_center import TestCenter

    action = QAction("Check a &Controller...")
    action.setToolTip("Press each control and answer for each light, to verify a controller's profile.")
    center = TestCenter([("My controllers", [action, action]), ("My live", [action])])
    center._keep = action
    return center


def _sync_console():
    from djmidi.gui.sync_console_dialog import SyncConsoleDialog

    class _Backend:
        def inputs(self):
            return ["Audio in"]

    return SyncConsoleDialog(lambda: None, inputs=list, open_input=lambda _n: None, audio_backend_factory=_Backend)


def _ring_finder():
    from djmidi.gui.ring_finder_dialog import RingFinderDialog

    return RingFinderDialog(["CMD LC-1"], sender=lambda **_k: None)


def _generate_set():
    from djmidi.gui.generate_set_dialog import GenerateSetDialog
    from djmidi.library.set_prep import SetTrack

    tracks = [SetTrack(f"/{n}.mp3", f"Track {n}", "Artist", 120.0 + n, "8A") for n in range(6)]
    return GenerateSetDialog(tracks, (), 6.0)


def _style_blend():
    from djmidi.gui.style_blend_dialog import StyleBlendDialog
    from djmidi.library.metadata import TrackMetadata
    from djmidi.library.workspace import LibraryRow

    rows = [
        LibraryRow(n, f"/{n}.mp3", False, TrackMetadata(title=f"Track {n}", bpm=72.0 * (1 + n % 2), duration=300.0),
                   "8A", "Electro%%Dub" if n % 2 == 0 else "Tek%%PsyTrance")
        for n in range(6)
    ]
    dialog = StyleBlendDialog(rows, 6.0)
    dialog.generate()
    return dialog


def _whats_new():
    from djmidi.gui.whats_new_dialog import WhatsNewDialog
    from djmidi.update_check import ReleaseInfo

    release = ReleaseInfo(
        tag="v9.1.0-future",
        version=(9, 1, 0),
        url="https://github.com/guillain/DJ-MIDI-Studio/releases/tag/v9.1.0-future",
        name="DJ MIDI Studio v9.1.0",
        body="## Added\n\n- A great new thing\n- Another one",
    )
    return WhatsNewDialog(release)


def _smart_export():
    from djmidi.gui.smart_export_dialog import SmartExportDialog
    from djmidi.library.smart_playlist import SmartExportOptions

    return SmartExportDialog(SmartExportOptions("/Users/dj/Music/Exports/Smart", True, True), 12)


# --- dialogs added after the light-theme review (issue: Trash confirmation) --


def _duplicates():
    from djmidi.gui.duplicates_dialog import DuplicatesDialog
    from djmidi.library.duplicates import TIER_EXACT, DuplicateGroup

    groups = [DuplicateGroup(TIER_EXACT, f"k{n}", (f"/m/a{n}.mp3", f"/m/b{n}.mp3"), 10) for n in range(30)]
    return DuplicatesDialog(groups, facts_reader=lambda path, roots: None)


def _health():
    from djmidi.gui.health_report_dialog import HealthReportDialog
    from djmidi.library.health import ISSUE_EMPTY_TITLE, HealthIssue, HealthReport

    return HealthReportDialog(HealthReport(40, tuple(HealthIssue(f"/m/{n}.mp3", ISSUE_EMPTY_TITLE) for n in range(40))))


def _bulk_tags():
    from djmidi.gui import music_library_view as mlv

    return mlv.BulkTagDialog({"genre": "Tribe", "bpm": "140"}, 3)


def _mix_path():
    from djmidi.gui import music_library_view as mlv
    from djmidi.library import workspace

    return mlv.MixPathDialog(workspace.MixPathOptions(direction="down"), 3)


def _playlist_compare():
    from djmidi.gui import music_library_view as mlv
    from djmidi.library.playlist_compare import compare_playlists

    comparison = compare_playlists([f"/m/{n}.mp3" for n in range(20)], [f"/m/{n}.mp3" for n in range(10, 30)])
    return mlv.PlaylistCompareDialog(comparison, "Warm-up", "Serato crate", lambda path: Path(path).name)


def _relink():
    from djmidi.gui import music_library_view as mlv
    from djmidi.library.db import TrackRecord
    from djmidi.library.relink import MATCH_EXACT, RelinkCandidate, RelinkProposal

    return mlv.RelinkDialog(
        [
            RelinkProposal(TrackRecord(n, 1, f"/old/{n}.mp3", 1, 1.0, True),
                           [RelinkCandidate(f"/new/{n}.mp3", 1, 1, 1.0, MATCH_EXACT)], True)
            for n in range(20)
        ]
    )


def _cheat_sheet():
    from djmidi.gui.cheat_sheet_dialog import CheatSheetExportDialog

    return CheatSheetExportDialog([("DDJ-XP2", 64), ("XDJ-XZ", 16)], {"DDJ-XP2"})


def _submission():
    from djmidi.gui.controller_submission_dialog import ControllerSubmissionDialog

    return ControllerSubmissionDialog()


def _macro_manager():
    from djmidi.gui.macro_editor import MacroManagerDialog
    from djmidi.midi_macros import MidiMacro

    return MacroManagerDialog([MidiMacro("Lights", "IAC Driver Bus 1")], ["IAC Driver Bus 1", "DDJ-XP2"])


def _mapping_diff():
    from djmidi.gui.mapping_diff_dialog import MappingDiffDialog
    from djmidi.mapping_diff import diff_configs
    from djmidi.model import MidiConfig

    return MappingDiffDialog(diff_configs(MidiConfig([]), MidiConfig([])), "a.xml", "b.xml")


def _report_problem():
    from djmidi.gui.report_problem_dialog import ReportProblemDialog
    from djmidi.problem_report import ReportContext

    return ReportProblemDialog(ReportContext(app_version="1.2.3"), open_url=lambda _url: True)


def _safe_update():
    from djmidi.gui.safe_update_dialog import SafeUpdateDialog

    return SafeUpdateDialog("mapping.xml", "".join(f"-old {n}\n+new {n}\n" for n in range(200)))


def _sync_set_editor():
    from djmidi.controller_sync import ControllerSyncSet, SyncMessage
    from djmidi.gui.sync_set_editor import SyncSetEditorDialog

    return SyncSetEditorDialog(ControllerSyncSet("DDJ-XP2", "Out", (SyncMessage("Note On", 1, 11, 127),)))



def _trash_confirm():
    from djmidi.gui.trash_confirm_dialog import TrashConfirmDialog

    folder = "/Users/someone/Music/Collection/Some Artist/A rather long album name (Deluxe Edition)"
    return TrashConfirmDialog(
        [(f"{folder}/{n:02} A long track title (Extended Mix) copy.mp3", f"{folder}/{n:02} A long track title (Extended Mix).mp3")
         for n in range(69)]
    )



def _list_report():
    from djmidi.gui.list_dialog import ListDialog

    rows = [((f"{n:03} A long track title (Extended Mix).mp3", "Permission denied: the file is read-only"), ("/long/path", ""))
            for n in range(200)]
    return ListDialog("Some tags could not be written", "0 track(s) written, 200 failed:", ["File", "Reason"], rows)


def _set_catalogue():
    import json

    from djmidi import user_paths
    from djmidi.gui.set_catalogue_dialog import SetCatalogueDialog

    logs = user_paths.subfolder(user_paths.LOGS)
    logs.mkdir(parents=True, exist_ok=True)
    for n in range(8):
        name = f"live-2026120{n + 1}-190000"
        (logs / f"{name}.jsonl").write_text("{}", encoding="utf-8")
        manifest = {"started": 0.0, "stopped": 5400.0 + n, "tracks": 20, "inputs": ["XDJ-XZ", "DDJ-XP2", "MIDI 4x4"]}
        (logs / f"{name}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return SetCatalogueDialog(logs, user_paths.subfolder(user_paths.DATASETS))


def _set_insights():
    from djmidi import set_catalogue as cat
    from djmidi import set_insights as ins
    from djmidi.gui.set_insights_dialog import SetInsightsDialog

    plays = [
        ins.Play(n * 330.0, None, f"A track with a rather long title number {n}", path=f"/m/Style{n % 4}/t{n}.mp3",
                 deck=1 + n % 2, duration=360.0)
        for n in range(24)
    ]
    entry = cat.SetEntry(path=None, name="live-20261220-140637", duration_s=8000.0, tracks=24, inputs=("XDJ-XZ",))
    return SetInsightsDialog(entry, plays, [{"kind": "port_gone", "port": "XDJ-XZ (2)"}], ins.no_facts)


def _sound_shape():
    from djmidi.gui.sound_shape_dialog import SoundShapeDialog
    from djmidi.sampler import PadSound
    from djmidi.sound_shape import Shape

    return SoundShapeDialog(PadSound("/s/A rather long sample name for a pad.wav", shape=Shape(low=-6.0, echo=0.3)), listen=print)


def _sample_picker():
    from djmidi.gui.sample_picker import SamplePicker
    from djmidi.library import samples as sl

    kinds = list(sl.KINDS)
    samples = [
        sl.Sample(id=n, root_id=1, path=f"/s/Pack {n % 3}/A rather long sample name number {n}.wav", size=1, mtime=0.0,
                  missing=False, kind=kinds[n % len(kinds)], shape=sl.ONE_SHOT_SHAPE, bpm=None, key=None, duration=0.5,
                  pack=f"Pack number {n % 3}", tags="", favourite=False, mode="", volume=100)
        for n in range(30)
    ]
    return SamplePicker(samples, lambda _s: None, lambda: None, lambda: None)


def _track_index():
    from datetime import UTC, datetime

    from djmidi import set_insights as ins
    from djmidi.gui.track_index_dialog import TrackIndexDialog

    plays = [ins.Play(float(n), None, f"A track with a rather long title number {n}", path=f"/m/{n}.mp3") for n in range(40)]
    return TrackIndexDialog([ins.SetPlays("s1", datetime(2026, 12, 1, tzinfo=UTC), plays)])


def _look_editor():
    from djmidi.gui.look_editor import LookEditor

    return LookEditor()


def _look_gallery():
    from djmidi.gui.look_editor import LookGallery

    return LookGallery(usual="Usual board")


WINDOWS = {
    "my looks": _look_editor,
    "library of looks": _look_gallery,
    "set insights": _set_insights,
    "track index": _track_index,
    "sample picker": _sample_picker,
    "sound shape": _sound_shape,
    "set catalogue": _set_catalogue,
    "startup check": _startup_check,
    "set analysis": _set_analysis,
    "set replay": _set_replay,
    "split into stems": _stems,
    "stems player": _stems_player,
    "machines power-on": _power_on,
    "first-run wizard": _wizard,
    "layer map": _layer_map,
    "ready for live": _live_ready,
    "midi latency": _latency,
    "remote mix test": _remote_mix,
    "mix together mapping": _mix_mapping,
    "library statistics": _stats,
    "smart playlist": _smart_playlist,
    "rename files": _rename,
    "merge duplicate copies": _merge_copies,
    "organize files": _organize_files,
    "change history": _change_history,
    "command palette": _palette,
    "controller profile library": _profile_library,
    "geometry editor": _geometry_editor,
    "profile check": _profile_check,
    "hardware session": _hardware_session,
    "serato learn": _serato_learn,
    "serato check": _serato_check,
    "route transform": _route_transform,
    "deck copy": _deck_copy,
    "snapshots": _snapshots,
    "mixxx export": _mixxx_export,
    "set order": _set_order,
    "generate set": _generate_set,
    "style blend": _style_blend,
    "smart export": _smart_export,
    "whats new": _whats_new,
    "macro steps from a controller": _feature_steps,
    "led probe": _led_probe,
    "colour chart": _colour_chart,
    "ring finder": _ring_finder,
    "sync console": _sync_console,
    "test center": _test_center,
    "journey step": _journey_step,
    "live dashboard": _live_dashboard,
    "duplicates": _duplicates,
    "health report": _health,
    "bulk tags": _bulk_tags,
    "mix path": _mix_path,
    "playlist compare": _playlist_compare,
    "relink": _relink,
    "cheat sheet export": _cheat_sheet,
    "controller submission": _submission,
    "macro manager": _macro_manager,
    "mapping diff": _mapping_diff,
    "report a problem": _report_problem,
    "safe update": _safe_update,
    "sync set editor": _sync_set_editor,
    "move to trash confirmation": _trash_confirm,
    "long list report": _list_report,
}


def _pages(window):
    """Each page of a wizard (one 'page' otherwise)."""
    from PySide6.QtWidgets import QWizard

    if not isinstance(window, QWizard):
        yield
        return
    for _page_id in window.pageIds():
        yield
        window.next()


@pytest.mark.parametrize("name", list(WINDOWS))
def test_window_is_usable_at_default_and_minimum_size(name):
    apply_theme(QApplication.instance())
    window = WINDOWS[name]()
    window.show()
    try:
        QApplication.processEvents()
        available = window.screen().availableGeometry()
        assert window.width() <= available.width() and window.height() <= available.height()
        for _page in _pages(window):
            for size in (window.size().toTuple(), (1, 1)):
                window.resize(*size)
                QApplication.processEvents()
                QApplication.processEvents()
                assert _layout_problems(window) == [], (name, size)
                views = [
                    view
                    for view in window.findChildren(QAbstractItemView)
                    if view.isVisible() and not isinstance(view, QHeaderView)
                ]
                assert all(view.height() >= USABLE_VIEW_HEIGHT for view in views), (name, size)
            minimum = window.minimumSize()
            assert minimum.width() <= SMALL_SCREEN[0] and minimum.height() <= SMALL_SCREEN[1], (name, minimum)
    finally:
        window.close()


@pytest.mark.parametrize("size", [(1280, 820), (1000, 650), (900, 600), (1, 1)])
def test_stage_window_is_usable_at_small_sizes(size):
    from djmidi.gui.stage_window import StageWindow

    apply_theme(QApplication.instance())
    from djmidi.library.set_prep import SetTrack, analyze_set

    tracks = [
        SetTrack("/a.mp3", "A long track title, extended mix", "Some artist", 124.0, "8A", 5),
        SetTrack("/b.mp3", "Next one", "Other artist", 140.0, "3B"),
    ]
    window = StageWindow(config_provider=lambda: None, set_provider=lambda: (tracks, analyze_set(tracks)))
    window.show()
    try:
        window.resize(*size)
        QApplication.processEvents()
        QApplication.processEvents()
        assert _layout_problems(window) == [], size
        assert window.emulator_view.width() >= 400 and window.emulator_view.height() >= 300
        minimum = window.minimumSize()
        assert minimum.width() <= SMALL_SCREEN[0] and minimum.height() <= SMALL_SCREEN[1]
    finally:
        window.close()


# --- issue #290: the same windows in French, plus the tab bars ------------


@pytest.fixture
def french():
    """The French catalogue installed, as `gui.app.run` does at launch."""
    from PySide6.QtCore import QTranslator

    from djmidi import i18n

    app = QApplication.instance()
    translator = QTranslator()
    assert translator.load(str(i18n.translation_file("fr")))
    app.installTranslator(translator)
    try:
        yield
    finally:
        app.removeTranslator(translator)


@pytest.fixture
def german():
    """The German catalogue installed: the longest labels of the three."""
    from PySide6.QtCore import QTranslator

    from djmidi import i18n

    app = QApplication.instance()
    translator = QTranslator()
    assert translator.load(str(i18n.translation_file("de")))
    app.installTranslator(translator)
    try:
        yield
    finally:
        app.removeTranslator(translator)


@pytest.mark.parametrize("name", list(WINDOWS))
def test_window_is_usable_in_german(name, german):
    test_window_is_usable_at_default_and_minimum_size(name)


@pytest.mark.parametrize("name", list(WINDOWS))
def test_window_is_usable_in_french(name, french):
    # Longer French labels clipped the wizard's checkbox and pushed Layer
    # Map's minimum past a 900 px screen; only checked on macOS before.
    test_window_is_usable_at_default_and_minimum_size(name)


@pytest.mark.parametrize("language", ["en", "fr", "de"])
def test_preferences_minimum_ignores_the_workspace_path_length(language, monkeypatch, request):
    from djmidi import user_paths
    from djmidi.gui.preferences_dialog import PreferencesDialog
    from djmidi.plugins.preferences import PluginPreferences

    if language == "fr":
        request.getfixturevalue("french")
    elif language == "de":
        request.getfixturevalue("german")
    # A real path can be long (a network home, a nested Documents folder):
    # it once set the dialog's minimum to 1118 px (1243 in French).
    long_path = Path("/Users/someone-with-a-long-name/Library/Mobile Documents/" + "nested-folder/" * 8)
    monkeypatch.setattr(user_paths, "workspace_dir", lambda: long_path)
    apply_theme(QApplication.instance())
    dialog = PreferencesDialog(PluginPreferences())
    dialog.show()
    try:
        dialog.resize(1, 1)
        QApplication.processEvents()
        minimum = dialog.minimumSizeHint().expandedTo(dialog.minimumSize())
        assert minimum.width() <= SMALL_SCREEN[0], minimum
        assert _layout_problems(dialog) == []
    finally:
        dialog.close()


def test_tab_titles_are_never_elided(french):
    """macOS cut the main tabs to "Pa…" / "Pa…" in French and the dashboard's
    controller tabs to "DD…": every crowded tab bar keeps whole titles."""
    from PySide6.QtCore import Qt

    from djmidi.gui.main_window import MainWindow

    window = MainWindow()
    try:
        tab_widgets = [
            window.left_tabs,
            window.introduction_view._controller_tabs,
            window.music_library_view.side_tabs,
        ]
        for tabs in tab_widgets:
            assert (tabs.top if hasattr(tabs, "top") else tabs).elideMode() == Qt.TextElideMode.ElideNone
        assert window.left_tabs.usesScrollButtons()
        assert window.introduction_view._controller_tabs.usesScrollButtons()
        # The side tabs grow instead (their panel is in a scroll area).
        assert not window.music_library_view.side_tabs.usesScrollButtons()
        top = window.left_tabs.top
        assert "Musique" in [top.tabText(i) for i in range(top.count())]
    finally:
        window.close()


def test_main_window_tabs_are_usable_in_german(german):
    """German labels are the longest: every tab of the main window at
    1100x700 still has no squeezed control or clipped text."""
    from djmidi.gui.main_window import MainWindow

    apply_theme(QApplication.instance())
    window = MainWindow()
    window.resize(1100, 700)
    window.show()
    try:
        problems = {}
        for index in range(window.left_tabs.count()):
            window.left_tabs.setCurrentIndex(index)
            QApplication.processEvents()
            found = _layout_problems(window.left_tabs.currentWidget())
            if found:
                problems[window.left_tabs.tabText(index)] = found[:6]
        assert problems == {}
        top = window.left_tabs.top
        assert "Musik" in [top.tabText(i) for i in range(top.count())]
    finally:
        window.close()


def test_action_sections_wrap_their_buttons_to_the_width():
    """UX review: grouped compact buttons flow onto several lines instead of
    widening the panel, and all share the chip look and an icon."""
    from PySide6.QtWidgets import QPushButton

    from djmidi.gui.action_groups import action_section

    buttons = [QPushButton(f"Action number {index}…") for index in range(6)]
    section = action_section("Tools", [(button, "edit") for button in buttons])
    flow = section.layout().itemAt(1).layout()
    assert flow.heightForWidth(200) > flow.heightForWidth(2000)
    assert all(button.property("chip") and not button.icon().isNull() for button in buttons)
