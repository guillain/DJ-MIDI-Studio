from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget

from djmidi import startup_timing
from djmidi.gui.click_trail import install_click_trail
from djmidi.gui.freeze_watchdog import FreezeWatchdog
from djmidi.gui.main_window import MainWindow
from djmidi.gui.theme import apply_theme
from djmidi.gui.translation import install_translators
from djmidi.logging_config import configure_logging, enable_crash_log
from djmidi.plugins.preferences import PluginPreferences, default_preferences_path


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="djmidi")
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"),
        default="INFO",
        help="execution log verbosity (default: INFO)",
    )
    parser.add_argument(
        "--log-file",
        default=None,
        help="write the execution log to this file instead of the platform default",
    )
    parser.add_argument(
        "--startup-screenshot",
        default=None,
        metavar="PATH",
        help="save a PNG of the main window shortly after startup (CI smoke test)",
    )
    parser.add_argument(
        "--self-check-analysis",
        action="store_true",
        help=argparse.SUPPRESS,  # CI: exit 0 when BPM/key analysis works in this build, else 3
    )
    parser.add_argument(
        "--self-check-rekordbox",
        action="store_true",
        help=argparse.SUPPRESS,  # CI: exit 0 when rekordbox master.db reading works in this build, else 3
    )
    parser.add_argument(
        "--self-check-stems",
        action="store_true",
        help=argparse.SUPPRESS,  # CI: exit 0 when splitting into stems (PyTorch, Demucs) works in this build, else 3
    )
    parser.add_argument(
        "--self-check-opus",
        action="store_true",
        help=argparse.SUPPRESS,  # CI: exit 0 when Mix Together's Opus and EQ work in this build, else 3
    )
    parser.add_argument(
        "--record-live-set",
        action="store_true",
        help="start recording the live set (every MIDI message, the tracks played) as soon as the window opens",
    )
    parser.add_argument(
        "--startup-screenshot-delay-ms",
        type=int,
        default=STARTUP_SCREENSHOT_DELAY_MS,
        help=argparse.SUPPRESS,
    )
    return parser


# Long enough for the first event-loop turns (deferred layout, lazy tab
# content) to paint, short enough to land well inside the smoke test's window.
STARTUP_SCREENSHOT_DELAY_MS = 2000


def save_window_screenshot(window: QWidget, path: str | os.PathLike[str]) -> bool:
    """Grab ``window`` into a PNG at ``path``; return whether it was written.

    Writes to a temporary sibling first and renames it, so a watcher polling for
    ``path`` (scripts/smoke_test_executable.py) never sees a half-written file.
    ``QWidget.grab()`` renders the widget itself rather than reading the screen,
    so it works on the offscreen platform and needs no screen-capture permission.
    """
    logger = logging.getLogger("djmidi.gui.app")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    if not window.grab().save(str(temporary), "PNG"):
        logger.error("Could not write startup screenshot to %s", target)
        return False
    os.replace(temporary, target)
    logger.info("Startup screenshot saved to %s", target)
    return True


def log_startup_timing(timer: startup_timing.StartupTimer) -> None:
    """Log how long startup took, once the window is on screen (issue #264)."""
    elapsed = timer.mark(startup_timing.FIRST_WINDOW_MILESTONE)
    logging.getLogger("djmidi.gui.app").info(
        "Startup: time to first window %.0f ms -- %s", elapsed * 1000, timer.summary()
    )


def run(argv: list[str] | None = None) -> int:
    timer = startup_timing.take()
    timer.mark("imports")
    parser = build_argument_parser()
    arguments, _unknown = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    
    # An explicit --log-file always wins over the persisted preference; the
    # preference is only a fallback default for launches with no CLI override.
    preferences = PluginPreferences.load(default_preferences_path())
    preferred_log_path = arguments.log_file or preferences.log_path or None

    log_path = configure_logging(arguments.log_level, preferred_log_path)
    logger = logging.getLogger("djmidi.gui.app")
    logger.info("Starting DJ MIDI Studio")
    if arguments.self_check_opus:
        from djmidi.remote_mix.eq import self_check as eq_self_check
        from djmidi.remote_mix.opus import self_check as opus_self_check
        from djmidi.remote_mix.recording import self_check as flac_self_check

        problem = opus_self_check() or eq_self_check() or flac_self_check()
        if problem is None:
            logger.info("Opus self-check passed")
            return 0
        logger.error("Opus self-check failed: %s", problem)
        return 3
    if arguments.self_check_rekordbox:
        from djmidi.library.rekordbox_master import self_check as rekordbox_self_check

        problem = rekordbox_self_check()
        if problem is None:
            logger.info("rekordbox self-check passed")
            return 0
        logger.error("rekordbox self-check failed: %s", problem)
        return 3
    if arguments.self_check_stems:
        from djmidi.library.stems import self_check as stems_self_check

        problem = stems_self_check()
        if problem is None:
            logger.info("Stems self-check passed")
            return 0
        logger.error("Stems self-check failed: %s", problem)
        return 3
    if arguments.self_check_analysis:
        from djmidi.library.analysis import self_check

        problem = self_check()
        if problem is None:
            logger.info("Analysis self-check passed")
            return 0
        logger.error("Analysis self-check failed: %s", problem)
        return 3
    # A native crash (Qt segfault) kills the process with no Python trace;
    # this keeps one beside the log, reported into it at the next start.
    crash_log = enable_crash_log(log_path)
    if crash_log is not None:
        logger.info("Native crash traces go to %s", crash_log)
    timer.mark("preferences and logging")
    # Qt Multimedia's harmless "unrecognized channel" lines stay out of the terminal.
    from djmidi.gui import qt_messages

    qt_messages.install()
    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    # Before any port is listed on a worker thread: machines plugged in later are seen (midi_io.watch_port_changes).
    from djmidi.midi_io import watch_port_changes

    watch_port_changes()
    app.setOrganizationName("DJ MIDI Studio")
    app.setApplicationName("DJ MIDI Studio")
    apply_theme(app, preferences.theme)
    timer.mark("Qt application")
    # Before any widget exists: tr() is resolved when a widget sets its text.
    language = install_translators(app, preferences.language)
    # An icon on every text button, from its English text (UX review).
    from djmidi.gui import button_icons

    button_icons.install(app, language)
    # Long message boxes scroll instead of pushing their buttons off screen.
    from djmidi.gui import message_box_fit

    message_box_fit.install(app)
    window = MainWindow()
    timer.mark("main window built")
    if arguments.startup_screenshot:
        window.first_run_wizard_enabled = False
    window.show()
    timer.mark("window shown")
    if arguments.record_live_set or getattr(window.preferences, "record_live_sets", False) is True:
        QTimer.singleShot(1500, window.start_auto_recording)
    # The first event-loop turn is when the shown window actually paints.
    QTimer.singleShot(0, lambda: log_startup_timing(timer))
    if arguments.startup_screenshot:
        QTimer.singleShot(
            max(0, arguments.startup_screenshot_delay_ms),
            lambda: save_window_screenshot(window, arguments.startup_screenshot),
        )
    # Logs where the GUI thread is stuck if the window stops responding.
    watchdog = FreezeWatchdog()
    watchdog.start()
    # At DEBUG, names the list/tree a click lands on: the last such line
    # before a native crash says which widget it happened in.
    click_trail = install_click_trail(app)
    filters = [*button_icons._INSTALLED, *message_box_fit._INSTALLED, click_trail]
    app.aboutToQuit.connect(lambda: logger.info("Qt is quitting: the last window closed or a quit was asked"))
    app.aboutToQuit.connect(lambda: (remove_app_filters(app, filters), quiet_socket_notifiers(app)))
    signal_wake = install_quit_on_signals(  # noqa: F841
        window, before_close=lambda: (remove_app_filters(app, filters), quiet_socket_notifiers(app))
    )
    result = app.exec()
    watchdog.stop()
    logger.info("DJ MIDI Studio stopped with exit code %s; log file: %s", result, log_path)
    return result


def remove_app_filters(app, filters: list) -> None:
    """Take the app-wide Python event filters off before windows are torn down: a filter called on a widget
    half destroyed crashed PySide (segfault in getWrapperForQObject when the app was stopped, 2026-12-29)."""
    for event_filter in filters:
        try:
            app.removeEventFilter(event_filter)
        except RuntimeError:  # already deleted
            pass
    filters.clear()


def quiet_socket_notifiers(app) -> list[str]:
    """Turn off every socket notifier left before the windows are torn down, and name them in the log.

    The crashes on stop of 2026-12-29 were Qt delivering a socket event (CFSocket) to a notifier already destroyed:
    a QProcess makes such notifiers (the recording's ``log stream``, a plain process since #833). Off, a notifier
    gets no event any more, so one added later can't bring the crash back; the log line says which it was."""
    from PySide6.QtCore import QSocketNotifier

    found: list[str] = []
    roots = [app, *QApplication.topLevelWidgets()]
    for root in roots:
        for notifier in root.findChildren(QSocketNotifier):
            parent = notifier.parent()
            found.append(f"{type(parent).__name__ if parent is not None else '-'} fd {notifier.socket()}")
            notifier.setEnabled(False)
    if found:
        logging.getLogger("djmidi.gui.app").warning("Socket notifiers left at quit, turned off: %s", ", ".join(found))
    return found


def install_quit_on_signals(window, before_close: Callable[[], None] = lambda: None) -> QTimer:
    """SIGTERM / SIGINT (``kill``, Ctrl+C in a terminal) close the window as
    a click would, so a live set recording ends cleanly with its counts
    (a plain kill left the manifest unfinished, 2026-11-30). Qt runs no
    Python while idle: a timer wakes the interpreter to handle the signal."""
    import signal

    def close(signum: int, _frame: object) -> None:
        logger = logging.getLogger("djmidi.gui.app")
        logger.info("Signal %s received: closing the window", signum)
        before_close()
        window.close()  # as a click would: the recording, the ports and the preferences are closed and saved here
        if window.isVisible():
            return  # the close was refused: nothing else happens
        # Then out at once: Qt's own teardown after a kill crashed (a queued repaint in QBackingStore::endPaint, a
        # socket event for a notifier already gone, 2027-01-02) and everything worth keeping is already saved.
        logger.info("DJ MIDI Studio stopped by signal %s", signum)
        logging.shutdown()
        os._exit(0)

    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, close)
    wake = QTimer()
    wake.timeout.connect(lambda: None)
    wake.start(250)
    return wake


if __name__ == "__main__":
    sys.exit(run())
