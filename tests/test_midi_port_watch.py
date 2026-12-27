"""macOS sees machines plugged in after launch only if the first MIDI client is on the GUI thread."""

from djmidi import midi_io


def test_the_port_watch_makes_one_client_on_the_calling_thread(monkeypatch):
    import sys
    import types

    made = []

    class _MidiIn:
        def __init__(self):
            made.append(self)

        def get_port_count(self):
            return 0

    monkeypatch.setitem(sys.modules, "rtmidi", types.SimpleNamespace(MidiIn=_MidiIn))
    monkeypatch.setattr(midi_io, "_midi_disabled", lambda: False)
    monkeypatch.setattr(midi_io, "_PORT_WATCH", [])
    assert midi_io.watch_port_changes() is True
    assert midi_io.watch_port_changes() is False  # once per process
    assert len(made) == 1 and midi_io._PORT_WATCH == made
