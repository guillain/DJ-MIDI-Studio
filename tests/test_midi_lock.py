"""Every MIDI output goes through `midi_io.open_output` (one lock for open, send, close: the 2026-12-27 crash)."""

import re
from pathlib import Path

import djmidi
from djmidi import midi_io

SRC = Path(djmidi.__file__).parent


def test_no_module_opens_a_midi_output_without_the_lock():
    offenders = [
        f"{path.relative_to(SRC)}:{number}"
        for path in SRC.rglob("*.py")
        if path.name != "midi_io.py"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"mido\.open_output\(|__import__\(\"mido\"\)\.open_output", line)
    ]
    assert offenders == []


def test_a_locked_output_holds_the_lock_while_it_sends(monkeypatch):
    held = []

    class _Port:
        name = "Fake"
        closed = False

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            self.close()

        def send(self, _message):
            held.append(midi_io.MIDI_LOCK._is_owned())

        def close(self):
            held.append(midi_io.MIDI_LOCK._is_owned())

    monkeypatch.setattr(midi_io.mido, "open_output", lambda *_a, **_k: _Port())
    with midi_io.open_output("Fake") as port:
        port.send(midi_io.mido.Message("note_on"))
    assert held == [True, True]
