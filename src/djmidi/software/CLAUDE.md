# Software plugins — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

Registry of DJ programs (`SoftwareDefinition`: parser, exporter, extensions, optional `signature` sniffer and
`change_summary`); `software.discover_plugins` imports every non-underscore module.

- `serato.py` — the XML above.
- `traktor.py` + `_tsi.py` + `binary_chunks.py` — real Traktor `.tsi` (`<NIXML>` holding a Base64 blob of nested
  "4-char tag + u32 BE size" chunks; `binary_chunks` is a generic codec for that framing). Export only re-labels
  changed bindings on a deep copy; adding/removing bindings raises `TsiError`. `_tsi.add_commands` adds a command
  as Controller Manager does (edit counter, CMAI + captured default CMAD, DCBM on learn; byte-exact on real exports, #233),
  only for commands in `NEW_COMMAND_SETTINGS`. Unedited export is byte-identical.
  Format notes and verification: `software/traktor/README.md`. Serato ↔ Traktor conversion is research-only until
  Serato's tag names exist.
- `rekordbox.py` — rekordbox `.midi.csv` mappings, read-only (`software/rekordbox/README.md`). The DJ's own files: `file_locations.software_mapping_dirs("rekordbox")` (`…/Pioneer/rekordbox6/MidiMappings`, one `<port>.midi.csv` per port; `has_bindings` skips ports never mapped; `startup_check._port_file_of` matches them by port name).
  `_rekordbox_commands.py` reads rekordbox's embedded `<MIDI_COMMAND_DATA>` table from the DJ's install at runtime
  (`load()` when a rekordbox mapping opens, real app only) → `function_names.function_name` shows rekordbox's labels;
  never shipped or copied.
- `mixxx.py` — Mixxx `.midi.xml`, read + in-place patch export (unedited export byte-identical on all 142 Mixxx
  2.5 mappings, read in place, never copied — GPL). `mixxx_export.py` builds a new Mixxx mapping from a profile.
- `_contract.py` / `check_software_plugin` + `scripts/check_software_plugin.py` + `examples/software-plugin/`:
  the plugin contract for contributors adding another DJ program.
- Saving any mapping goes through `safe_update.prepare_update` (diff preview, `.bak` next to the file).
