# Contributing to DJ MIDI Studio

Thanks for helping! DJs, testers and developers all have a way in — most contributions need no code.

## Without writing code

- **Report a bug**: in the app, `Help → Report a Problem…` fills in your versions and recent log;
  you review it before anything is sent. Or open a [bug report](https://github.com/guillain/DJ-MIDI-Studio/issues/new?template=bug_report.yml).
- **Check a controller you own**: `Tests → All Tests and Tools → Check a Controller…`, then
  **Submit to the project…**.
  Real captures from real hardware are the most valuable contribution: the project never invents
  MIDI data. See [Verify a controller profile](docs/enduser/features/profile-check.md).
- **Suggest a feature**: open a [feature request](https://github.com/guillain/DJ-MIDI-Studio/issues/new?template=feature_request.yml).
  Say what you were trying to do at the decks, not only the button you want.
- **Translations**: French and German live in `src/djmidi/translations/`; corrections are welcome
  (see [the i18n rules](CLAUDE.md#conventions-every-change-follows)).
- **Documentation**: every page is in [`docs/`](docs/README.md); fixes and screenshots welcome.

## With code

Running from source takes [`uv`](https://docs.astral.sh/uv/) and Python 3.14:

```bash
uv sync --group dev
uv run djmidi                 # the app
uv run pytest -n auto -q      # the test suite (~40 s)
uv run ruff check src/ tests/ # lint
```

Then read the full guide: **[docs/developer/contributing.md](docs/developer/contributing.md)** —
branches, the pull request checklist, accessibility, controller data rules, AI-assisted work.

The short version:

1. Branch from `main` (`feat/…`, `fix/…`, `docs/…`).
2. Add or update tests; keep `bash scripts/test.sh quick` green.
3. Every user-visible string goes through `tr()` and gets its French and German translation.
4. Visual changes: look at the real window (small sizes too), not only the tests.
5. Open a pull request using the template.

## Ground rules

- **Never fabricate controller MIDI data or DJ-software names**: only official documents, real
  captures or real exported files, with the source cited.
- **Never write a DJ's real Serato / Traktor / rekordbox files or audio collection** outside a
  feature made for it and triggered by the DJ.
- Features must be obvious to a DJ without reading the docs: one clear next step, plain words.
- Be kind: see the [Code of Conduct](CODE_OF_CONDUCT.md).

By contributing you agree that your contribution is licensed under the project's
[GPL-3.0-or-later](LICENSE) license.
