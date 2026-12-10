# Controller catalog — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

- `_registry.py`: `ControllerDefinition`/`ControlInfo`, `register(definition, replace=False)`; one module per
  controller registers itself; `catalog/__init__.py` imports them. `CONTROLLER_NAMES`/`PAD_COUNTS` are computed
  live. `lookup()` checks every registered controller (and a definition's `alternate_channels`, a unit's
  channel setting — not decks, ignored by the Atelier) and can return several matches (the user's real setup mixes
  DDJ-XP2 and XDJ-XZ). `detect_controller(port)` matches port names (score 100 = exact `name`/`port_names`).
- Scope: discrete press/toggle controls (buttons, pad grids). Continuous controls (faders, knobs, jogs) are out of
  catalog scope; jogs are handled by `gui/jog.py` tables.
- **Adding a controller**: with official docs, write `catalog/<name>.py` (static entries + a pad lookup —
  `make_sequential_pad_lookup` or bespoke) and import it from `catalog/__init__.py`. Render PDFs at 300 DPI
  (`pdftoppm`) before trusting a reading; drop rows the document contradicts itself on. Without docs, use the
  Controller Setup tab (live learn or import an existing mapping) → it generates the module / installs a JSON
  profile.
- `codegen.py` (draft → `ControllerDefinition` / module source, `find_trigger_conflicts`, `definition_entries`),
  `profile.py` (JSON user profiles in the workspace's `Controllers/`, plugin id `user.<slug>`; built-in names are
  refused), `library.py` (optional profile library under `controllers/library/{rekordbox,mixxx,community}/`,
  installed on demand, never registered at startup), `community.py` / `community_ingest.py` (no-backend
  submission → GitHub issue → workflow → PR).
- Controller images: `controllers/hardware/<vendor>/<Model>/reference.png` (clean) and `reference-midi.png`
  (callouts); normalized by `scripts/process_controller_images.py` (process first, then measure). Pioneer images
  are copyrighted: personal/reference use only.
