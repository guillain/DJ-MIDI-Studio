---
name: deliver
description: Ship a DJ MIDI Studio change the maintainer's way — branch, feat commit with tests and translations, docs commit, release bump, PR. Use when a feature or fix is ready to go out.
---

# Deliver a change

1. Work in your own worktree, never in the maintainer's main checkout (their IDE and other sessions use it):
   `git worktree add ../djmidi-<slug> -b feat/<slug> origin/main` (or `fix/<slug>`), then
   `uv sync --group dev` there. Never commit on `main`.
2. `feat:` (or `fix:`) commit = code + tests + translations:
   - `uv run ruff check src/ tests/` and `uv run pytest -n auto -q` (output kept short).
   - New user-visible strings: `bash scripts/update_translations.sh`, fill every `type="unfinished"` in
     `src/djmidi/translations/djmidi_{fr,de}.ts` (same placeholders, tags, `&`), re-run, commit `.ts` + `.qm`.
   - Visual change: render the real window offscreen to a PNG and look at it.
3. `docs:` commit: `docs/enduser/features/<feature>.md` (template enforced by `tests/test_docs.py`), feature
   tables, a short line in `CLAUDE.md` (or the folder's `CLAUDE.md`), the story in `TODO.md`.
4. `release: prepare vX.Y.Z`: `uv version --bump patch` then `uv lock`. Skip for docs/tooling-only changes.
5. Before merging, merge `origin/main` (keep main's `pyproject.toml`, `uv.lock`, `.qm`, bump above main's version,
   re-run `update_translations.sh`). Push, `gh pr create` (body ends with the attribution line). The merge tags and releases by itself
   (`tag-release-on-merge.yml`); never tag by hand.
6. Wait for CI with one `gh pr checks <n> --watch` rather than repeated polling.
