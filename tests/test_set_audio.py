"""The DJ software's audio recording of a set, found by its time and measured (set_audio)."""

import math
import os
import struct
import wave

import numpy as np

from djmidi import set_audio

RATE = 8000


def _tone(seconds: float, amplitude: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return amplitude * np.sin(2 * math.pi * 440 * t)


def _write_wav(path, signal, width=3):
    data = np.round(signal * (2 ** (8 * width - 1) - 1)).astype(np.int32)
    stereo = np.repeat(data, 2)
    raw = b"".join(int(v).to_bytes(width, "little", signed=True) for v in stereo) if width == 3 else stereo.astype(
        "<i2"
    ).tobytes()
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(width)
        file.setframerate(RATE)
        file.writeframes(raw)


def _write_aiff(path, signal):
    frames = np.round(signal * 32767).astype(">i2")
    data = frames.tobytes()
    # 80-bit extended for 8000 Hz
    exponent = 16383 + 12
    mantissa = 8000 << (63 - 12)
    comm = struct.pack(">hIh", 1, len(frames), 16) + struct.pack(">HQ", exponent, mantissa)
    ssnd = struct.pack(">II", 0, 0) + data
    body = b"AIFF" + b"COMM" + struct.pack(">I", len(comm)) + comm + b"SSND" + struct.pack(">I", len(ssnd)) + ssnd
    path.write_bytes(b"FORM" + struct.pack(">I", len(body)) + body)


def test_a_set_finds_the_recording_it_overlaps_and_hears_the_drop(tmp_path, monkeypatch):
    monkeypatch.setattr(set_audio, "SLICE_S", 1.0)
    loud, quiet = _tone(1, 0.5), _tone(1, 0.05)
    signal = np.concatenate([loud, loud, loud, quiet, loud, loud, loud])  # a drop in the 4th second
    folder = tmp_path / "Recording temp"
    folder.mkdir()
    path = folder / "Serato Recording 19.wav"
    _write_wav(path, signal)
    os.utime(path, (1000.0, 1000.0))  # ends at 1000 s: began at 993 s
    _write_wav(folder / "older.wav", loud)
    os.utime(folder / "older.wav", (500.0, 500.0))

    fmt = set_audio.read_format(path)
    assert (fmt.channels, fmt.rate, fmt.width, fmt.frames) == (2, RATE, 3, 7 * RATE)
    audio = set_audio.cross(990.0, 1100.0, [tmp_path / "missing", folder])
    assert audio.path == path and audio.start == 3.0 and audio.duration_s == 7.0
    assert len(audio.slices) == 7 and audio.slices[0].start == 3.0
    assert audio.peak_db == -6.0 and audio.clipped == 0
    assert [part.start for part in audio.drops()] == [6.0]
    assert set_audio.cross(2000.0, 3000.0, [folder]) is None  # nothing overlaps


def test_aiff_and_16_bit_wav_read_the_same_level(tmp_path):
    signal = _tone(2, 0.25)
    _write_wav(tmp_path / "a.wav", signal, width=2)
    _write_aiff(tmp_path / "a.aiff", signal)
    wav = set_audio.read_format(tmp_path / "a.wav")
    aiff = set_audio.read_format(tmp_path / "a.aiff")
    assert aiff.rate == RATE and aiff.big_endian and aiff.frames == 2 * RATE
    assert set_audio.levels(tmp_path / "a.wav", wav)[0].rms_db == set_audio.levels(tmp_path / "a.aiff", aiff)[0].rms_db
    assert set_audio.read_format(tmp_path / "missing.wav") is None


def test_serato_recording_folders_come_from_its_preferences(tmp_path):
    import plistlib

    plist = tmp_path / "serato.plist"
    plist.write_bytes(plistlib.dumps({"record_location": str(tmp_path / "Rec")}))
    assert set_audio.recording_folders(plist) == [tmp_path / "Rec", tmp_path / "Rec temp"]
    assert set_audio.recording_folders(tmp_path / "none.plist")[0] == set_audio.SERATO_DEFAULT


def test_the_set_analysis_shows_the_audio(tmp_path, monkeypatch):
    from djmidi.gui.set_analysis_dialog import SetAnalysisDialog
    from djmidi.set_analysis import SetAnalysis, TrackPlay

    monkeypatch.setattr(set_audio, "SLICE_S", 1.0)
    signal = np.concatenate([_tone(1, 0.5)] * 3 + [_tone(1, 0.05)] + [_tone(1, 0.5)] * 3)
    _write_wav(tmp_path / "Serato Recording 19.wav", signal)
    os.utime(tmp_path / "Serato Recording 19.wav", (1000.0, 1000.0))
    audio = set_audio.cross(990.0, 1100.0, [tmp_path])
    analysis = SetAnalysis(duration_s=110, events=5, start_t=0.0)
    analysis.tracks = [(TrackPlay(t=0.0, title="Delete", artist="Chase & Status", deck=1), 3)]
    dialog = SetAnalysisDialog(analysis, audio=audio)
    text = dialog.summary_label.text()
    assert "Audio: Serato Recording 19.wav" in text and "no clipping" in text and "drop(s) at 0 min" in text
    table = dialog.audio_table
    assert dialog.tabs.tabText(dialog.tabs.indexOf(table)) == "Audio" and table.rowCount() == 7
    assert table.item(3, 3).text() == "Chase & Status – Delete" and "drop" in table.item(3, 4).text()
