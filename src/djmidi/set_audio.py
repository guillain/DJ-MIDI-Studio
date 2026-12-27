"""The DJ software's own audio recording of a set, crossed with the MIDI recording (Qt-free, read-only).

Serato DJ Pro records its master into ``record_location`` (its preferences) and keeps a recording not yet
named in the sibling folder ``Recording temp``. A file whose span (its last change minus its length) overlaps
the set is found by itself; its level is measured per :data:`SLICE_S` and a slice far below the rest is a
drop worth a listen (a gap in a transition, or a wanted cut). Nothing is written.
"""

from __future__ import annotations

import plistlib
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SLICE_S = 30.0
DROP_DB = 6.0  # a slice this far below the set's usual level is a drop
CLIP = 0.999  # full scale: a sample at least this loud clipped
SERATO_PREFERENCES = Path.home() / "Library" / "Preferences" / "com.serato.seratodj.plist"
SERATO_DEFAULT = Path.home() / "Music" / "_Serato_" / "Recording"
EXTENSIONS = (".wav", ".aif", ".aiff")


@dataclass(frozen=True)
class AudioFormat:
    channels: int
    rate: int
    width: int  # bytes per sample
    frames: int
    offset: int  # where the samples start in the file
    big_endian: bool
    floating: bool = False

    @property
    def duration_s(self) -> float:
        return self.frames / self.rate if self.rate else 0.0


@dataclass(frozen=True)
class AudioSlice:
    start: float  # seconds from the first MIDI event of the set
    rms_db: float
    peak_db: float
    clipped: int


@dataclass
class AudioCrossing:
    path: Path
    start: float  # seconds from the first MIDI event (negative: the audio began before the MIDI)
    duration_s: float
    slices: list[AudioSlice] = field(default_factory=list)

    @property
    def level_db(self) -> float:
        return float(np.median([s.rms_db for s in self.slices])) if self.slices else -120.0

    @property
    def peak_db(self) -> float:
        return max((s.peak_db for s in self.slices), default=-120.0)

    @property
    def clipped(self) -> int:
        return sum(s.clipped for s in self.slices)

    def drops(self) -> list[AudioSlice]:
        """Slices well below the usual level, the first and last (fade in and out) left out."""
        inner = self.slices[1:-1]
        return [s for s in inner if s.rms_db <= self.level_db - DROP_DB]


def _ieee_extended(data: bytes) -> float:
    exponent, mantissa = struct.unpack(">HQ", data)
    sign = -1 if exponent & 0x8000 else 1
    exponent &= 0x7FFF
    return 0.0 if exponent == 0 and mantissa == 0 else sign * mantissa * 2.0 ** (exponent - 16383 - 63)


def read_format(path: Path) -> AudioFormat | None:
    """The PCM layout of a WAV or AIFF file, None when it is neither (or compressed)."""
    try:
        with path.open("rb") as file:
            head = file.read(12)
            if len(head) < 12:
                return None
            if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
                return _wav(file)
            if head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
                return _aiff(file, head[8:12] == b"AIFC")
    except OSError:
        return None
    return None


def _wav(file) -> AudioFormat | None:
    fmt = None
    while chunk := file.read(8):
        if len(chunk) < 8:
            return None
        name, size = chunk[:4], struct.unpack("<I", chunk[4:])[0]
        if name == b"fmt ":
            body = file.read(size + (size & 1))
            tag, channels, rate = struct.unpack("<HHI", body[:8])
            bits = struct.unpack("<H", body[14:16])[0]
            if tag == 0xFFFE and len(body) >= 26:  # WAVE_FORMAT_EXTENSIBLE: the real tag in the sub-format
                tag = struct.unpack("<H", body[24:26])[0]
            if tag not in (1, 3):
                return None
            fmt = (channels, rate, bits // 8, tag == 3)
        elif name == b"data":
            if fmt is None:
                return None
            channels, rate, width, floating = fmt
            return AudioFormat(channels, rate, width, size // (channels * width), file.tell(), False, floating)
        else:
            file.seek(size + (size & 1), 1)
    return None


def _aiff(file, compressed: bool) -> AudioFormat | None:
    common = None
    while chunk := file.read(8):
        if len(chunk) < 8:
            return None
        name, size = chunk[:4], struct.unpack(">I", chunk[4:])[0]
        if name == b"COMM":
            body = file.read(size + (size & 1))
            channels, frames, bits = struct.unpack(">hIh", body[:8])
            rate = int(_ieee_extended(body[8:18]))
            little = False
            if compressed and body[18:22] not in (b"NONE", b"twos"):
                if body[18:22] != b"sowt":
                    return None
                little = True
            common = (channels, rate, bits // 8, frames, little)
        elif name == b"SSND":
            if common is None:
                return None
            data_offset = struct.unpack(">I", file.read(4))[0]
            file.read(4)
            channels, rate, width, frames, little = common
            return AudioFormat(channels, rate, width, frames, file.tell() + data_offset, not little)
        else:
            file.seek(size + (size & 1), 1)
    return None


def _samples(raw: bytes, fmt: AudioFormat) -> np.ndarray:
    """Mono samples in [-1, 1]."""
    order = ">" if fmt.big_endian else "<"
    if fmt.floating:
        data = np.frombuffer(raw, dtype=f"{order}f{fmt.width}").astype(np.float32)
    elif fmt.width == 3:
        b = np.frombuffer(raw[: len(raw) // 3 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        hi, lo = (b[:, 0], b[:, 2]) if fmt.big_endian else (b[:, 2], b[:, 0])
        value = lo | (b[:, 1] << 8) | (hi << 16)
        data = (np.where(value & 0x800000, value - 0x1000000, value) / 8388608.0).astype(np.float32)
    elif fmt.width in (1, 2, 4):
        kind = "u1" if fmt.width == 1 and not fmt.big_endian else f"{order}i{fmt.width}"
        data = np.frombuffer(raw, dtype=kind).astype(np.float32)
        data = (data - 128) / 128 if kind == "u1" else data / float(2 ** (8 * fmt.width - 1))
    else:
        return np.zeros(0, dtype=np.float32)
    usable = len(data) // fmt.channels * fmt.channels
    return data[:usable].reshape(-1, fmt.channels).mean(axis=1)


def _db(value: float) -> float:
    return round(20 * float(np.log10(max(value, 1e-6))), 1)


def levels(path: Path, fmt: AudioFormat, start: float = 0.0) -> list[AudioSlice]:
    """Level, peak and clipped samples per slice; ``start`` is where the file begins on the set's clock."""
    frames_per_slice = int(fmt.rate * SLICE_S)
    size = frames_per_slice * fmt.channels * fmt.width
    slices = []
    with path.open("rb") as file:
        file.seek(fmt.offset)
        left = fmt.frames * fmt.channels * fmt.width
        index = 0
        while left > 0:
            raw = file.read(min(size, left))
            if not raw:
                break
            left -= len(raw)
            mono = _samples(raw, fmt)
            if len(mono):
                rms = float(np.sqrt(np.mean(mono.astype(np.float64) ** 2)))
                peak = float(np.abs(mono).max())
                clipped = int((np.abs(mono) >= CLIP).sum())
                slices.append(AudioSlice(start + index * SLICE_S, _db(rms), _db(peak), clipped))
            index += 1
    return slices


def recording_folders(preferences: Path | None = None) -> list[Path]:
    """Where the DJ software keeps its recordings: Serato's folder and its not-yet-named ``Recording temp``."""
    folder = SERATO_DEFAULT
    try:
        with (SERATO_PREFERENCES if preferences is None else preferences).open("rb") as file:
            location = plistlib.load(file).get("record_location")
        if location:
            folder = Path(str(location))
    except (OSError, plistlib.InvalidFileException, ValueError):
        pass
    return [folder, folder.parent / f"{folder.name} temp"]


def find_recording(set_start: float, set_end: float, folders: list[Path]) -> tuple[Path, AudioFormat, float] | None:
    """The audio file (Unix times) overlapping the set the most: its path, format and Unix start time."""
    best = None
    for folder in folders:
        try:
            files = [p for p in folder.iterdir() if p.suffix.lower() in EXTENSIONS]
        except OSError:
            continue
        for path in files:
            fmt = read_format(path)
            if fmt is None or not fmt.duration_s:
                continue
            end = path.stat().st_mtime
            start = end - fmt.duration_s
            overlap = min(end, set_end) - max(start, set_start)
            if overlap > 0 and (best is None or overlap > best[0]):
                best = (overlap, path, fmt, start)
    return None if best is None else best[1:]


def cross(set_start: float, set_end: float, folders: list[Path] | None = None) -> AudioCrossing | None:
    """The DJ software's recording of the set (Unix times of its first and last MIDI event), measured."""
    found = find_recording(set_start, set_end, recording_folders() if folders is None else folders)
    if found is None:
        return None
    path, fmt, start = found
    offset = start - set_start
    try:
        slices = levels(path, fmt, offset)
    except OSError:
        return None
    return AudioCrossing(path, offset, fmt.duration_s, slices)
