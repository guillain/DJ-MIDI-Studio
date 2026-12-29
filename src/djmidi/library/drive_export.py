"""Copy a playlist and its music to a drive, with a playlist file that points
at the copies (issue #454).

The DJ takes a USB stick or a removable disk to another computer: the music
files are **copied** (never moved, the collection is untouched) into one
folder per playlist on the drive, and a Traktor playlist (``.nml``, the shape
this app already writes for Traktor's Import Playlist) is written next to them,
pointing at the copies on that drive. A rekordbox XML playlist (``.xml``, Pioneer's documented
"XML file format for playlists sharing", the file this app already writes for rekordbox's
Bridge / Imported Library) sits next to it: its locations are absolute (the format has no relative
path), so rekordbox finds the copies when the drive is mounted where it is now (on a Mac,
``/Volumes/<drive name>``).

On an external drive a Serato crate is written too, where Serato keeps the
crates of a drive's music: ``<drive>/_Serato_/Subcrates/<playlist>.crate``
(Serato support, "What is in the _Serato_ folder?" and "Recovering Deleted
Crates"), each track stored relative to the drive's root as Serato does (the
DJ's own crates read that way). Never on the system drive, whose ``_Serato_``
is the DJ's real library, and never over another crate: a crate of that name
listing other tracks leaves room for ``<playlist> (2).crate``. rekordbox's
drive layout (a database) isn't written.

A plain ``.m3u`` playlist sits next to them too (#454, the maintainer's choice on 2026-12-29): the
``#EXTM3U`` header and one line per copy, relative to the playlist's folder, in UTF-8, so any
player or DJ software that opens M3U finds the music wherever the drive is mounted.

Real-world drive rules: names safe on FAT32/exFAT (no ``<>:"/\\|?*``, no
trailing dot or space, at most 255 characters), two tracks with the same name
get ``name (2).mp3``, a file already copied (same size) is skipped so an
interrupted copy resumes, every copy goes through a ``.part`` file, and the
space needed is checked before anything is written. FAT32 can't hold a file of
4 GiB or more: such a file is reported, not copied.

Qt-free; `copy` is a generator a GUI advances one file at a time.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable, Generator, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .serato_library import parse_crate, write_crate_file
from .workspace import volume_root

FOLDER = "DJ MIDI Studio"  # everything this app writes on the drive lives here
FAT32_MAX = 4 * 1024**3 - 1
_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MAX_NAME = 255


def safe_name(name: str, fallback: str = "untitled") -> str:
    """A file or folder name every removable drive accepts."""
    cleaned = _UNSAFE.sub("_", name).rstrip(" .")
    if not cleaned.strip(" ._"):
        cleaned = fallback
    stem, dot, suffix = cleaned.rpartition(".") if "." in cleaned else (cleaned, "", "")
    if len(cleaned) > _MAX_NAME:
        keep = _MAX_NAME - len(dot + suffix)
        cleaned = stem[:keep].rstrip(" .") + dot + suffix
    return cleaned


@dataclass(frozen=True)
class CopyItem:
    source: str
    target: Path
    size: int
    present: bool = False  # already on the drive with the same size: skipped


@dataclass
class DrivePlan:
    folder: Path  # the playlist's folder on the drive
    playlist_file: Path  # the .nml written there
    items: list[CopyItem] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # sources not on disk
    too_big: list[str] = field(default_factory=list)  # >= 4 GiB (FAT32)
    free: int | None = None  # bytes free on the drive
    drive_root: Path | None = None  # the drive's root: Serato stores crate tracks relative to it
    crate_file: Path | None = None  # the Serato crate, None on the system drive

    def crate_track(self, target: Path) -> str:
        """A copy as a Serato crate stores it: relative to the drive's root."""
        assert self.drive_root is not None, "no drive root on the system drive"
        return Path(target).relative_to(self.drive_root).as_posix()

    @property
    def rekordbox_file(self) -> Path:
        """The rekordbox XML playlist, next to the Traktor one."""
        return self.playlist_file.with_suffix(".xml")

    @property
    def m3u_file(self) -> Path:
        """The plain M3U playlist, next to the Traktor one."""
        return self.playlist_file.with_suffix(".m3u")

    @property
    def to_copy(self) -> list[CopyItem]:
        return [item for item in self.items if not item.present]

    @property
    def needed(self) -> int:
        return sum(item.size for item in self.to_copy)

    @property
    def fits(self) -> bool:
        return self.free is None or self.needed <= self.free


def plan(
    drive: str | os.PathLike[str],
    playlist_name: str,
    sources: Iterable[str],
    *,
    disk_usage: Callable[[str], object] = shutil.disk_usage,
    fat32: bool = True,
    drive_root: str | os.PathLike[str] | None = None,
    system_root: str | os.PathLike[str] | None = None,
) -> DrivePlan:
    """What copying ``sources`` (playlist order, duplicates once) to
    ``drive/DJ MIDI Studio/<playlist>/`` means: names, sizes, what's there."""
    folder = Path(drive) / FOLDER / safe_name(playlist_name, "playlist")
    result = DrivePlan(folder, folder / (safe_name(playlist_name, "playlist") + ".nml"))
    taken: set[str] = set()
    for source in dict.fromkeys(str(path) for path in sources):
        path = Path(source)
        if not path.is_file():
            result.missing.append(source)
            continue
        size = path.stat().st_size
        if fat32 and size > FAT32_MAX:
            result.too_big.append(source)
            continue
        name = safe_name(path.name)
        stem, suffix = os.path.splitext(name)
        number = 2
        while name.casefold() in taken:  # drives often ignore case
            name = f"{stem} ({number}){suffix}"
            number += 1
        taken.add(name.casefold())
        target = folder / name
        present = target.is_file() and target.stat().st_size == size
        result.items.append(CopyItem(source, target, size, present))
    try:
        result.free = int(disk_usage(str(Path(drive))).free)
    except OSError:
        result.free = None
    root = Path(drive_root) if drive_root is not None else volume_root(Path(drive).resolve())
    system = Path(system_root) if system_root is not None else Path(Path.home().anchor)
    if root != system:
        result.drive_root = root
        result.crate_file = _free_crate(result, root, playlist_name)
    return result


def _free_crate(drive_plan: DrivePlan, root: Path, playlist_name: str) -> Path:
    """The crate to write: ours again when re-run (it lists only our copies), else a name nobody uses."""
    subcrates = root / "_Serato_" / "Subcrates"
    # "%%" separates a subcrate from its parent in Serato's crate file names.
    stem = safe_name(playlist_name, "playlist").replace("%%", "%")
    ours = {drive_plan.crate_track(item.target) for item in drive_plan.items}
    number = 1
    while True:
        name = stem if number == 1 else f"{stem} ({number})"
        crate = subcrates / (name + ".crate")
        if not crate.exists():
            return crate
        try:
            if set(parse_crate(crate)) <= ours:
                return crate
        except OSError:
            pass
        number += 1


def write_serato_crate(drive_plan: DrivePlan) -> Path | None:
    """Writes the playlist's Serato crate of the copies on the drive (None: no crate here)."""
    if drive_plan.crate_file is None:
        return None
    tracks = [drive_plan.crate_track(item.target) for item in drive_plan.items if item.target.is_file()]
    if not tracks:
        return None
    drive_plan.crate_file.parent.mkdir(parents=True, exist_ok=True)
    write_crate_file(drive_plan.crate_file, tracks)
    return drive_plan.crate_file


def copy(drive_plan: DrivePlan) -> Generator[CopyItem, None, list[tuple[str, str]]]:
    """Copies each file not already there (through ``.part``), yielding it
    when done; returns ``(source, error)`` for the files that failed."""
    drive_plan.folder.mkdir(parents=True, exist_ok=True)
    failed: list[tuple[str, str]] = []
    for item in drive_plan.to_copy:
        part = item.target.with_name(item.target.name + ".part")
        try:
            shutil.copy2(item.source, part)
            os.replace(part, item.target)
        except OSError as exc:
            failed.append((item.source, str(exc)))
            part.unlink(missing_ok=True)
            continue
        yield item
    return failed


def write_m3u(drive_plan: DrivePlan, paths: Iterable[str]) -> Path:
    """The ``.m3u`` playlist of ``paths`` (copies in the playlist folder), each line relative to it."""
    lines = ["#EXTM3U"]
    for path in paths:
        target = Path(path)
        try:
            lines.append(target.relative_to(drive_plan.folder).as_posix())
        except ValueError:
            lines.append(str(target))
    drive_plan.m3u_file.parent.mkdir(parents=True, exist_ok=True)
    drive_plan.m3u_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return drive_plan.m3u_file


def copied_paths(drive_plan: DrivePlan) -> list[str]:
    """The copies on the drive, in playlist order (what the playlist lists)."""
    return [str(item.target) for item in drive_plan.items if item.target.is_file()]


__all__ = [
    "FAT32_MAX",
    "FOLDER",
    "CopyItem",
    "DrivePlan",
    "copied_paths",
    "copy",
    "plan",
    "safe_name",
    "write_m3u",
    "write_serato_crate",
]
