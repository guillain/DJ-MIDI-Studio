"""Regenerate ``controllers/library/continuous.json``: the knobs, faders and
encoders of every library profile and built-in controller without a list
of its own in ``djmidi.continuous_controls``.

    uv run python scripts/generate_continuous_controls.py \\
        "/Applications/rekordbox 7/rekordbox.app/Contents/Resources/MidiMappings" \\
        <mixxx checkout>/res/controllers

Both folders are read in place (rekordbox's files are AlphaTheta's, Mixxx's
are GPL; neither is copied here). See ``djmidi.catalog.library_continuous``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from djmidi import catalog, continuous_controls
from djmidi.catalog.library import LIBRARY_DIR, list_library_profiles
from djmidi.catalog.library_continuous import CONTINUOUS_FILE, build


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    rekordbox = sorted(Path(argv[1]).glob("*.midi.csv"))
    mixxx = sorted(Path(argv[2]).glob("*.midi.xml"))
    if not rekordbox or not mixxx:
        print("No *.midi.csv or *.midi.xml found")
        return 1
    names = [profile.name for profile in list_library_profiles(LIBRARY_DIR) if not continuous_controls._TABLES.get(profile.name)]
    names += [name for name in catalog.CONTROLLER_NAMES if not continuous_controls._TABLES.get(name)]
    document = build(
        names,
        (path.read_text(encoding="utf-8", errors="replace") for path in rekordbox),
        (path.read_text(encoding="utf-8", errors="replace") for path in mixxx),
    )
    CONTINUOUS_FILE.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, entry in document["controllers"].items():
        print(f"{name:45} {entry['source']:10} {len(entry['rows']):3} controls")
    print(f"{len(document['controllers'])} of {len(set(names))} controllers")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
