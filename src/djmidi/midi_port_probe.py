"""Lists the MIDI ports in a child process and prints them as JSON (Qt-free).

CoreMIDI can take seconds to list the ports while devices vanish (a USB hub switched off), and python-rtmidi holds
Python's GIL meanwhile: listing on a thread of the app still froze its window (8.6 s, 2026-12-29). A child process
has a GIL of its own, so the window only waits for a pipe. Run as ``python -m djmidi.midi_port_probe input|output``
(from source; a built app still lists in process).
"""

from __future__ import annotations

import json
import sys


def main(argv: list[str]) -> int:
    kind = argv[0] if argv else ""
    if kind not in ("input", "output"):
        print("usage: input|output", file=sys.stderr)
        return 2
    import mido

    names = mido.get_input_names() if kind == "input" else mido.get_output_names()
    print(json.dumps([name for name in names if isinstance(name, str)]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
