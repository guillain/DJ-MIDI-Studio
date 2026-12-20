"""SamplerOutput: opens the device on the first press, mixes into it, closes when idle."""
from __future__ import annotations

import json

import numpy as np

from djmidi.gui.sampler_output import SamplerOutput
from djmidi.plugins import PluginPreferences
from djmidi.sampler import PadSound


class FakeOutput:
    def __init__(self):
        self.written = []
        self.closed = False

    def free_frames(self):
        return 480

    def queued_frames(self):
        return 0

    def write(self, samples):
        self.written.append(samples)

    def close(self):
        self.closed = True


class FakeBackend:
    def __init__(self, fail=False):
        self.opened = []
        self.fail = fail
        self.unavailable = None

    def outputs(self):
        return ["Headphones", "Booth"]

    def open_output(self, name):
        if self.fail:
            raise RuntimeError(f"{name}: not found")
        self.opened.append(name)
        self.output = FakeOutput()
        return self.output


def _service(backend):
    service = SamplerOutput(lambda: backend)
    service.sampler._loader = lambda _path: np.full((2000, 2), 0.5, dtype=np.float32)
    return service


def test_no_device_is_opened_until_the_first_press():
    backend = FakeBackend()
    service = _service(backend)
    assert backend.opened == [] and not service.is_open()
    assert service.press("p", PadSound("a.wav")) is None
    assert backend.opened == [""] and service.is_open()
    service._pump()
    assert backend.output.written and backend.output.written[0].shape == (480, 2)
    service.close()
    assert backend.output.closed


def test_a_device_that_cannot_open_gives_a_sentence_not_a_crash():
    service = _service(FakeBackend(fail=True))
    assert "not found" in service.press("p", PadSound("a.wav"))


def test_an_unreadable_file_gives_a_sentence():
    service = SamplerOutput(lambda: FakeBackend())
    assert "not found" in service.press("p", PadSound("/nowhere/x.wav"))


def test_the_output_closes_after_a_silence(monkeypatch):
    backend = FakeBackend()
    service = _service(backend)
    service.press("p", PadSound("a.wav"))
    now = [100.0]
    monkeypatch.setattr("djmidi.gui.sampler_output.time.monotonic", lambda: now[0])
    for _ in range(10):
        service._pump()  # plays out, then idles
    assert service.is_open()
    now[0] += 60
    service._pump()
    assert not service.is_open() and backend.output.closed


def test_changing_the_device_reopens_on_the_next_press():
    backend = FakeBackend()
    service = _service(backend)
    service.press("p", PadSound("a.wav"))
    service.set_device("Booth")
    assert backend.output.closed and not service.is_open()
    service.press("p", PadSound("a.wav"))
    assert backend.opened == ["", "Booth"]


def test_preferences_keep_the_sampler_output():
    prefs = PluginPreferences(sampler_output="Booth")
    assert PluginPreferences.from_json(prefs.to_json()).sampler_output == "Booth"
    assert PluginPreferences.from_json(PluginPreferences().to_json()).sampler_output == ""


def test_the_preferences_dialog_lists_outputs_and_tests_the_sound():
    from djmidi.gui.preferences_dialog import PreferencesDialog

    backend = FakeBackend()
    PreferencesDialog.sampler_backend_factory = lambda self=None: backend
    try:
        dialog = PreferencesDialog(PluginPreferences(sampler_output="Gone"))
        combo = dialog._sampler_output
        assert [combo.itemData(i) for i in range(combo.count())] == ["", "Headphones", "Booth", "Gone"]
        assert "not found" in combo.itemText(3) and combo.currentData() == "Gone"
        combo.setCurrentIndex(2)
        dialog._test_sampler_output()
        assert backend.opened == ["Booth"] and dialog._sampler_test_result.text().startswith("♪")
        dialog._sampler_service().close()
    finally:
        PreferencesDialog.sampler_backend_factory = None


class MixerBackend(FakeBackend):
    """A DJ mixer's sound card: 12 outputs, a stereo pair per channel."""

    def outputs(self):
        return ["Headphones", "XDJ-XZ"]

    def output_channels(self, name):
        return 12 if name == "XDJ-XZ" else 2

    def open_output(self, name, first_channel=0):
        self.opened.append((name, first_channel))
        self.output = FakeOutput()
        return self.output


def test_the_sound_tab_chooses_the_outputs_of_a_mixer_channel():
    """2026-12-20: the XZ played the pads on its channel 1 (outputs 1-2); another pair is another channel."""
    from djmidi.gui.preferences_dialog import PreferencesDialog

    backend = MixerBackend()
    PreferencesDialog.sampler_backend_factory = lambda self=None: backend
    try:
        prefs = PluginPreferences(sampler_output="XDJ-XZ", sampler_first_channel=2)
        dialog = PreferencesDialog(prefs)
        tabs = [dialog.tabs.tabBar().tabData(i) for i in range(dialog.tabs.count())]
        assert "Sound" in tabs and dialog._sampler_output.window() is dialog
        pairs = dialog._sampler_pair
        assert [pairs.itemText(i) for i in range(pairs.count())] == ["1-2", "3-4", "5-6", "7-8", "9-10", "11-12"]
        assert pairs.currentData() == 2
        pairs.setCurrentIndex(pairs.findData(4))
        dialog._test_sampler_output()
        assert backend.opened == [("XDJ-XZ", 4)]
        dialog._save()
        assert (prefs.sampler_output, prefs.sampler_first_channel) == ("XDJ-XZ", 4)
        dialog._sampler_output.setCurrentIndex(dialog._sampler_output.findData("Headphones"))
        assert pairs.count() == 1 and not pairs.isEnabled()  # a plain stereo output
        dialog._sampler_service().close()
    finally:
        PreferencesDialog.sampler_backend_factory = None
    saved = PluginPreferences.from_json(PluginPreferences(sampler_first_channel=6).to_json())
    assert saved.sampler_first_channel == 6
    odd = json.loads(PluginPreferences().to_json()) | {"sampler_first_channel": 3}
    assert PluginPreferences.from_json(json.dumps(odd)).sampler_first_channel == 0


def test_the_first_pair_opens_like_before_and_another_pair_is_asked_by_its_first_output():
    backend = MixerBackend()
    service = _service(backend)
    service.set_device("XDJ-XZ")
    assert service.play_test() is None and backend.opened == [("XDJ-XZ", 0)]
    service.set_device("XDJ-XZ", 2)
    assert not service.is_open()  # another pair: reopened on the next sound
    service.play_test()
    assert backend.opened[-1] == ("XDJ-XZ", 2) and service.output_channels("XDJ-XZ") == 12
    service.close()


def test_the_qt_output_puts_the_stereo_sound_on_its_pair_and_silence_elsewhere():
    from djmidi.gui.remote_mix_audio import _QtOutput

    class Io:
        data = b""

        def write(self, data):
            Io.data += data

    output = _QtOutput(object(), Io(), channels=6, first_channel=2)
    output.write(np.array([[0.5, -0.5]], dtype=np.float32))
    frame = np.frombuffer(Io.data, dtype="<i2")
    assert list(frame) == [0, 0, 16383, -16383, 0, 0]
