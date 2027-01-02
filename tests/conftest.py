import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Never let the suite read (or write) the developer's real preferences file:
# MainWindow() loads it on construction and, via _apply_plugin_preferences,
# pins catalog's enabled-controller filter to whatever the developer has
# toggled — which then hides throwaway controllers registered by later tests.
# One file per test process: with `pytest -n auto` (pytest-xdist) a shared
# path let one worker's saved sync sets show up in another's new window.
os.environ.setdefault(
    "DJMIDI_PREFERENCES_FILE",
    os.path.join(tempfile.mkdtemp(prefix="djmidi-test-"), "preferences.json"),
)

# Same for the music library index (issue #132): a window built by a test
# must never open the developer's real library.sqlite3.
os.environ.setdefault("DJMIDI_LIBRARY_DB", ":memory:")
# The user's DJ MIDI Studio folder (installed controller profiles, ...) is a
# throwaway one for the whole test session, never ~/Documents.
os.environ.setdefault("DJMIDI_WORKSPACE", tempfile.mkdtemp(prefix="djmidi-workspace-"))

import mido
import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from djmidi import catalog, software, taxonomy
from djmidi.taxonomy import _registry as taxonomy_registry

# The suite is hardware-free.  CoreMIDI enumeration can abort the interpreter
# on a headless or permission-restricted macOS runner before Python can catch
# the native RtMidi error, so expose an empty deterministic port inventory.
mido.get_input_names = list
mido.get_output_names = list


@pytest.fixture(scope="session", autouse=True)
def _qapp():
    """Widgets (as opposed to QStandardItemModel/QObject) need a QApplication
    to exist before construction; tests run headless via QT_QPA_PLATFORM."""
    app = QApplication.instance() or QApplication([])
    yield app


class _NoRealLink:
    """Stands in for `aalink.Link` during tests: opening it fails like a missing backend."""

    def __init__(self, *args, **kwargs):
        raise RuntimeError("tests never join the real Ableton Link session")


@pytest.fixture(autouse=True)
def _never_join_the_real_link_session(monkeypatch):
    """A test must never become a peer of the DJ's real Link session: a pytest left hanging for six days
    stayed in it while Serato played (2026-12-18). Tests that need a Link fake `aalink` themselves
    (`patch.dict("sys.modules", {"aalink": ...})`), which overrides this one."""
    import types

    from djmidi import ableton_link

    monkeypatch.setitem(sys.modules, "aalink", types.SimpleNamespace(Link=_NoRealLink))
    ableton_link.reset_app_session()
    yield
    ableton_link.reset_app_session()


@pytest.fixture(autouse=True)
def _never_read_the_real_dj_recordings(monkeypatch, tmp_path):
    """A set analysis looks for the DJ software's audio recording; tests never scan the DJ's real Serato folder."""
    from djmidi import set_audio

    monkeypatch.setattr(set_audio, "SERATO_PREFERENCES", tmp_path / "no-serato.plist")
    monkeypatch.setattr(set_audio, "SERATO_DEFAULT", tmp_path / "no-recordings")


@pytest.fixture(autouse=True)
def _components_shown_as_hardware_by_default():
    """Each test starts with every component shown as hardware or not as by default (the look in use stays
    as the test leaves it: tests that switch it put it back)."""
    from djmidi.gui import machine

    machine._hardware.clear()
    yield
    machine._hardware.clear()


@pytest.fixture(autouse=True)
def _simple_mode_back_to_default():
    """Every test starts in simple mode with nothing registered (a test
    that turns Expert mode on must not leak it)."""
    from djmidi.gui import simple_mode

    simple_mode.reset()
    yield
    simple_mode.reset()


@pytest.fixture(autouse=True)
def _delete_leftover_windows():
    """Destroy every top-level widget a test leaves behind. A closed window
    is only hidden, not deleted: with hundreds of tests building a
    MainWindow, the survivors pile up until every later stylesheet change
    (a theme switch restyles every live widget) takes minutes, enough to
    time out the CI quality gate. deleteLater() without close() so no
    closeEvent prompt (unsaved changes) can block."""
    yield
    for widget in QApplication.topLevelWidgets():
        widget.hide()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def _no_crash_log(monkeypatch):
    """gui.app.run() turns faulthandler's crash log on for the real app; in
    tests it would replace pytest's own faulthandler for the whole session
    (and run() often gets a mocked log path). Its own tests call
    logging_config.enable_crash_log directly."""
    monkeypatch.setattr("djmidi.gui.app.enable_crash_log", lambda *_args, **_kwargs: None)


@pytest.fixture(autouse=True)
def _fresh_workspace(tmp_path, monkeypatch):
    """Each test gets its own empty DJ MIDI Studio folder, so a profile one
    test installs is never loaded by the next test's MainWindow."""
    monkeypatch.setenv("DJMIDI_WORKSPACE", str(tmp_path / "workspace"))
    # Same for preferences (sync sets, the active scene, ...): a window saving
    # them must not change what the next test's window loads (issue #429).
    monkeypatch.setenv("DJMIDI_PREFERENCES_FILE", str(tmp_path / "preferences.json"))
    # Where Serato's crates and Traktor's collection.nml are looked for: never
    # the real home folder in a test.
    monkeypatch.setenv("DJMIDI_DJ_HOME", str(tmp_path / "dj-home"))


@pytest.fixture(autouse=True)
def _reset_plugin_enablement():
    """Keep the global controller/software enablement filter from leaking
    between tests. MainWindow() and _apply_plugin_preferences() set it as a
    side effect; without this a test that disables a controller (or just
    constructs a window) makes later throwaway-controller tests flaky
    depending on run order.

    Also drop a real ``catalog.CONTROLLER_NAMES`` attribute if one was left
    behind: ``monkeypatch.setattr(catalog, "CONTROLLER_NAMES", ...)`` restores
    a *static* list on teardown (the name is normally served by the module
    ``__getattr__``), permanently shadowing the live registry view.
    """
    yield
    catalog.set_enabled_plugin_ids(None)
    software.set_enabled_plugin_ids(None)
    for frozen in ("CONTROLLER_NAMES", "PAD_COUNTS"):
        if frozen in vars(catalog):
            delattr(catalog, frozen)


@pytest.fixture(autouse=True)
def _restore_tunables():
    """Expert settings are module constants: a test that changes one never leaks it into the next."""
    yield
    from djmidi import tunables

    tunables.apply({})


@pytest.fixture(autouse=True)
def _restore_taxonomy_registry():
    """The taxonomy registry is process-global; category edits made by a
    test (directly or through the Music Library tab) must not leak."""
    taxonomy.discover_plugins()
    snapshot = dict(taxonomy_registry._REGISTRY)
    yield
    taxonomy_registry._REGISTRY.clear()
    taxonomy_registry._REGISTRY.update(snapshot)


@pytest.fixture(autouse=True)
def _restore_controller_registry():
    """The controller registry is process-global too: a profile a test
    installs (Controller Setup, the profile library) must not leak."""
    from djmidi.catalog._registry import _REGISTRY
    from djmidi.gui import geometry

    snapshot = dict(_REGISTRY)
    geometry_snapshot = dict(geometry.CONTROL_GEOMETRY)
    profile_names = set(geometry._PROFILE_GEOMETRY_NAMES)
    yield
    _REGISTRY.clear()
    _REGISTRY.update(snapshot)
    geometry.CONTROL_GEOMETRY.clear()
    geometry.CONTROL_GEOMETRY.update(geometry_snapshot)
    geometry._PROFILE_GEOMETRY_NAMES.clear()
    geometry._PROFILE_GEOMETRY_NAMES.update(profile_names)
    geometry._REVERSE_INDEX_CACHE.clear()


GEOMETRY_FREE_CONTROLLER = "Geometry-free DDJ-800 copy"


@pytest.fixture
def geometry_free_controller(monkeypatch):
    """A registered controller with no gui/geometry entry that resolves the
    DDJ-800's triggers under its own name -- the stand-in for "a controller
    without a real layout" now that every built-in one has geometry (#338)."""
    import dataclasses

    from djmidi.catalog._registry import _REGISTRY

    source = catalog.get_definition("DDJ-800")
    name = GEOMETRY_FREE_CONTROLLER

    def rename(entry):
        return None if entry is None else dataclasses.replace(entry, controller=name)

    definition = dataclasses.replace(
        source,
        name=name,
        plugin_id="test.geometry-free",
        reference_image=None,
        static_entries=[rename(entry) for entry in source.static_entries],
        pad_lookup=lambda channel, kind, data1: rename(source.pad_lookup(channel, kind, data1)),
    )
    monkeypatch.setitem(_REGISTRY, name, definition)
    return name
