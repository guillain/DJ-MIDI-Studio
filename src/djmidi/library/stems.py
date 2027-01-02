"""Split a track into stems on this computer: vocals, drums, bass and the melody (synths and the rest).

The DJ picks tracks in the Music Library; each one is split by Demucs (Meta's open-source model, MIT,
the optional ``stems`` extra) into four WAV files in the workspace's ``Stems/<track>/`` folder, with a
``stems.json`` beside them naming the source track (its size and date, so a changed file is split again).
The track itself is only read. Nothing leaves the computer; the model is downloaded once, on the
DJ's click, from Demucs's own host (the Hugging Face hub, Meta's server as fallback).

On a standalone player (the XDJ-XZ reads a USB stick, not the computer), the four files are played on
four decks, started together: each channel fader brings a part in or out. The Stems player in the app
plays them itself, with one mute per part.

Qt-free: the separation runs on the caller's thread; the window runs it on a worker thread.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from djmidi import user_paths
from djmidi.i18n import QT_TRANSLATE_NOOP

MODEL = "htdemucs"
MODEL_SIZE_MB = 80
"""htdemucs's weights, downloaded once (about 80 MB)."""
MANIFEST = "stems.json"

STEMS: tuple[str, ...] = ("vocals", "drums", "bass", "other")
"""Demucs's four stems, in deck order (vocals on deck 1 … melody on deck 4)."""
LABELS: Mapping[str, str] = {
    "vocals": QT_TRANSLATE_NOOP("Stems", "Vocals"),
    "drums": QT_TRANSLATE_NOOP("Stems", "Drums"),
    "bass": QT_TRANSLATE_NOOP("Stems", "Bass"),
    "other": QT_TRANSLATE_NOOP("Stems", "Melody"),
}
"""English names; "other" is everything else: synths, keys, guitars, strings."""

Progress = Callable[[float], None]
"""Called with 0.0 … 1.0 while a track is split."""
Separate = Callable[[Path, Progress], tuple[int, dict[str, object]]]
"""Splits one audio file: returns the sample rate and one array (channels × samples) per stem name."""
Save = Callable[[object, Path, int], None]
"""Writes one stem array to a WAV file."""


def stems_dir() -> Path:
    return user_paths.subfolder(user_paths.STEMS)


def engine_installed() -> bool:
    """Demucs (and PyTorch) are installed: the ``stems`` extra, Apple Silicon Macs for now."""
    return importlib.util.find_spec("demucs") is not None


def model_ready() -> bool:
    """htdemucs's weights are already on this computer: splitting needs no download."""
    if not engine_installed():
        return False
    try:
        from demucs.hf import hf_repo_name  # type: ignore[import-not-found]
        from huggingface_hub import try_to_load_from_cache

        repo = f"adefossez/{hf_repo_name(MODEL)}"
        return isinstance(try_to_load_from_cache(repo, f"{MODEL}.yaml"), str)
    except (ImportError, OSError, ValueError):  # an older demucs without the hub: its own torch cache
        hub = Path(os.environ.get("TORCH_HOME", Path.home() / ".cache" / "torch")) / "hub" / "checkpoints"
        return any(hub.glob("955717e8-*.th"))


def _track_name(source: Path) -> str:
    name = "".join(char if char.isalnum() or char in " -_()&'.,!" else " " for char in source.stem)
    return " ".join(name.split())[:80].strip(" .") or "track"


def folder_for(source: str | os.PathLike[str], root: Path | None = None) -> Path:
    """``Stems/<track name> <8 hex>``: the same track always gets the same folder; two tracks of one
    name in different folders don't share it."""
    path = Path(source)
    digest = hashlib.sha1(str(path.resolve()).encode(), usedforsecurity=False).hexdigest()[:8]
    return (root or stems_dir()) / f"{_track_name(path)} {digest}"


def file_name(source: str | os.PathLike[str], stem: str) -> str:
    """``<track> (Vocals).wav``: a deck's browser shows which part it is."""
    return f"{_track_name(Path(source))} ({LABELS[stem]}).wav"


@dataclass(frozen=True)
class StemSet:
    """A track's stems on disk."""

    source: str
    folder: Path
    files: dict[str, Path] = field(default_factory=dict)  # stem name → WAV, in STEMS order

    @property
    def paths(self) -> list[str]:
        return [str(self.files[stem]) for stem in STEMS if stem in self.files]


def _signature(source: Path) -> dict[str, object]:
    stat = source.stat()
    return {"source": str(source), "size": stat.st_size, "mtime": int(stat.st_mtime)}


def existing(source: str | os.PathLike[str], root: Path | None = None) -> StemSet | None:
    """The stems already made for this track, unless the track changed since or a file is gone."""
    path = Path(source)
    folder = folder_for(path, root)
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        if not path.is_file() or {key: manifest.get(key) for key in ("source", "size", "mtime")} != _signature(path):
            return None
        files = {stem: folder / name for stem, name in manifest["files"].items() if stem in STEMS}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if set(files) != set(STEMS) or not all(file.is_file() for file in files.values()):
        return None
    return StemSet(str(path), folder, {stem: files[stem] for stem in STEMS})


def _device() -> str:
    import torch  # type: ignore[import-not-found]

    if torch.backends.mps.is_available():
        return "mps"  # the Apple GPU: several times faster than the CPU
    return "cuda" if torch.cuda.is_available() else "cpu"


def demucs_separate(source: Path, progress: Progress) -> tuple[int, dict[str, object]]:
    """The real separation (downloads the model on first use)."""
    from demucs.api import Separator  # type: ignore[import-not-found]

    def on_step(info: dict) -> None:
        length = max(1, int(info.get("audio_length") or 1))
        models = max(1, int(info.get("models") or 1))
        done = int(info.get("model_idx_in_bag") or 0) + min(1.0, int(info.get("segment_offset") or 0) / length)
        progress(min(0.99, done / models))

    separator = Separator(MODEL, device=_device(), callback=on_step)
    _origin, separated = separator.separate_audio_file(source)
    return separator.samplerate, {name: wav.cpu() for name, wav in separated.items()}


def demucs_save(wav: object, path: Path, samplerate: int) -> None:
    from demucs.api import save_audio  # type: ignore[import-not-found]

    save_audio(wav, path, samplerate, bits_per_sample=16)  # WAV 16-bit: every player reads it


def self_check() -> str | None:
    """Run the separation path once with an untrained htdemucs (no download): ``None`` when PyTorch and
    Demucs work in this build, else what failed. ``--self-check-stems`` (scripts/smoke_test_executable.py)."""
    if not engine_installed():
        return "demucs is not installed"
    import tempfile

    try:
        import sphn  # type: ignore[import-not-found]
        import torch  # type: ignore[import-not-found]
        from demucs.apply import apply_model  # type: ignore[import-not-found]
        from demucs.htdemucs import HTDemucs  # type: ignore[import-not-found]

        model = HTDemucs(sources=list(STEMS)).eval()
        mix = torch.zeros(1, 2, model.samplerate * 2)
        separated = apply_model(model, mix, device="cpu", progress=False)[0]
        if tuple(separated.shape[:2]) != (len(STEMS), 2):
            return f"unexpected output shape {tuple(separated.shape)}"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "self-check.wav"
            demucs_save(separated[0], path, model.samplerate)
            data, rate = sphn.read(str(path))
            if rate != model.samplerate or data.shape[0] != 2:
                return f"read back {data.shape} at {rate} Hz"
    except Exception as error:  # noqa: BLE001 - reported, not hidden
        return f"{type(error).__name__}: {error}"
    return None


def split(
    source: str | os.PathLike[str],
    progress: Progress | None = None,
    *,
    separate: Separate = demucs_separate,
    save: Save = demucs_save,
    root: Path | None = None,
) -> StemSet:
    """Splits one track (reused when already split). The files are written into a temporary
    folder first, so a stopped or failed split never leaves half a set behind."""
    path = Path(source)
    done = existing(path, root)
    if done is not None:
        return done
    if not path.is_file():
        raise FileNotFoundError(str(path))
    report = progress or (lambda _fraction: None)
    report(0.0)
    samplerate, separated = separate(path, report)
    missing = [stem for stem in STEMS if stem not in separated]
    if missing:
        raise ValueError("the model gave no " + ", ".join(missing))
    folder = folder_for(path, root)
    draft = folder.with_name(folder.name + ".part")
    shutil.rmtree(draft, ignore_errors=True)
    draft.mkdir(parents=True)
    try:
        names = {stem: file_name(path, stem) for stem in STEMS}
        for stem in STEMS:
            save(separated[stem], draft / names[stem], samplerate)
        manifest = {**_signature(path), "model": MODEL, "samplerate": samplerate, "files": names}
        (draft / MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        shutil.rmtree(folder, ignore_errors=True)
        draft.rename(folder)
    except BaseException:
        shutil.rmtree(draft, ignore_errors=True)
        raise
    report(1.0)
    result = existing(path, root)
    assert result is not None
    return result


def all_sets(root: Path | None = None) -> list[StemSet]:
    """Every complete set in the Stems folder, newest first (for the Stems player)."""
    folder = root or stems_dir()
    sets: list[tuple[float, StemSet]] = []
    for manifest in folder.glob(f"*/{MANIFEST}"):
        try:
            source = json.loads(manifest.read_text(encoding="utf-8"))["source"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        found = existing(source, folder)
        if found is not None and found.folder == manifest.parent:
            sets.append((manifest.stat().st_mtime, found))
    return [found for _time, found in sorted(sets, key=lambda pair: pair[0], reverse=True)]


__all__ = [
    "LABELS",
    "MANIFEST",
    "MODEL",
    "MODEL_SIZE_MB",
    "STEMS",
    "StemSet",
    "all_sets",
    "demucs_save",
    "demucs_separate",
    "engine_installed",
    "existing",
    "file_name",
    "folder_for",
    "model_ready",
    "self_check",
    "split",
    "stems_dir",
]
